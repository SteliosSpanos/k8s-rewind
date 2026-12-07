import argparse
import asyncio
import contextlib
import signal
import sys

import httpx
import structlog

from alerts_core.db import make_engine, make_session_factory
from alerts_core.logs import configure_logging
from alerts_core.settings import CoreSettings
from scraper.fetch import Fetcher
from scraper.scrape import run_cycle
from scraper.settings import ScraperSettings
from scraper.sources.base import Source
from scraper.sources.ice import IceSource

log = structlog.get_logger()


async def run(once: bool) -> int:
    core = CoreSettings()
    settings = ScraperSettings()
    configure_logging(core.log_level)

    # SIGTERM (Kubernetes stop) sets the event and loop exits after current cycle
    # We add to the current event loop handlers for the signals SIGTERM/SIGINT
    # When one of them arrives, stop.is_set becomes True and stop.wait() gets unblocked
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, stop.set)

    engine = make_engine(core.database_url.get_secret_value())
    sessions = make_session_factory(engine)
    sources: list[Source] = [IceSource()]
    failures = 0

    try:
        async with httpx.AsyncClient(
            timeout=settings.timeout_seconds,
            follow_redirects=True,
            max_redirects=5,
            headers={"User-Agent": settings.user_agent},
        ) as client:
            fetcher = Fetcher(client, settings.max_bytes)
            log.info("scraper_started", sources=[s.id for s in sources], once=once)

            while not stop.is_set():
                failures = await run_cycle(sources, fetcher, sessions)
                if once:
                    break

                # Sleep, but wake at once on SIGTERM
                # We wait until settings.interval_seconds or until stop Event wakes up
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(stop.wait(), settings.interval_seconds)
    finally:
        await engine.dispose()
        log.info("scraper_stopped")
    return 1 if failures else 0


def main() -> None:
    parser = argparse.ArgumentParser(prog="scraper")
    parser.add_argument("--once", action="store_true", help="run one cycle and exit")
    args = parser.parse_args()
    sys.exit(asyncio.run(run(args.once)))
