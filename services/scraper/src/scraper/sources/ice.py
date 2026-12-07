import re
from calendar import timegm
from datetime import UTC, datetime
from urllib.parse import parse_qs, urlsplit

import feedparser
import structlog

from scraper.plaintext import html_to_text
from scraper.sources.base import Item

log = structlog.get_logger()

HOST = "ice.uniwa.gr"
WP_TRAILER = re.compile(r"\s*The post .* first appeared on .*$", re.DOTALL)


def _post_id(guid: str) -> str | None:
    """Wordpress guid "https://ice.uniwa.gr/?p=27279" -> "27279"."""
    values = parse_qs(urlsplit(guid).query).get("p", [])
    return values[0] if values and values[0].isdigit() else None


def _is_own_url(url: str) -> bool:
    """Checks that the link is using HTTPS and belongs to ice.uniwa.gr"""
    parts = urlsplit(url)
    return parts.scheme == "https" and parts.hostname == HOST


def _summary(entry) -> str:
    """Returns the WP summary or the first content value if the summary is missing/empty"""
    html = entry.get("summary") or next(
        (c.get("value") for c in entry.get("content", []) if c.get("value")), ""
    )
    return WP_TRAILER.sub("", html_to_text(html))


def _published(entry) -> datetime | None:
    """Returns published_parsed as a UTC struct_time, while timegm avoids local-timezone shift"""
    parsed = entry.get("published_parsed")
    return datetime.fromtimestamp(timegm(parsed), UTC) if parsed else None


class IceSource:
    id = "ice"
    url = f"https://{HOST}/feed/"

    def parse(self, content: bytes) -> list[Item]:
        feed = feedparser.parse(content)
        if feed.bozo and not feed.entries:
            raise ValueError(f"unreadable feed: {feed.bozo_exception}")

        items = []
        for entry in feed.entries:
            post_id = _post_id(entry.get("id", ""))
            title = " ".join(entry.get("title", "").split())
            link = entry.get("link", "")

            if not post_id or not title or not _is_own_url(link):
                log.warning("entry_skipped", source=self.id, guid=entry.get("id"))
                continue

            items.append(
                Item(
                    external_id=post_id,
                    title=title,
                    url=link,
                    summary=_summary(entry),
                    categories=tuple(
                        tag["term"] for tag in entry.get("tags", []) if tag.get("term")
                    ),
                    published_at=_published(entry),
                )
            )
        return items
