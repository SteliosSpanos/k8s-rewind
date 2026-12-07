# 0001: Async SQLAlchemy + asyncpg

**Status:** accepted, 2026-12-07

## Decision
All services use SQLAlchemy 2.0 async with the asyncpg driver. Shared DB code
lives in `alerts_core.db`.

## Alternatives
- **Sync SQLAlchemy + psycopg 3.** Simpler code for the scraper alone.
- **Async with psycopg 3** (`postgresql+psycopg://`). One driver for sync and
  async; libpq-based, so `sslmode` and `PG*` env vars work as in `psql`.

## Why
- `api` (FastAPI) and `notifier` will be async. One style in `alerts_core`
  beats keeping a sync and an async copy.
- asyncpg + SQLAlchemy async is the most common, best-documented pairing.
- Speed was **not** the reason: at ~10 posts every 5 minutes it doesn't matter.

## Cost
- More moving parts (`await` everywhere, async test fixtures).
- asyncpg is async-only: Alembic needs `connection.run_sync(...)`.
- Not libpq: TLS options differ from `sslmode`; prepared-statement cache breaks
  behind PgBouncer in transaction mode (`prepared_statement_cache_size=0`).
- Switching to psycopg 3 later: change the URL scheme and one dependency.
