from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from alerts_core.models import Announcement, SourceState
from scraper.sources.base import Item


async def get_state(session: AsyncSession, source_id: str) -> SourceState:
    state = await session.get(SourceState, source_id)
    if state is None:
        state = SourceState(source_id=source_id, initialized=False)
        session.add(state)
    return state


async def insert_new(
    session: AsyncSession, source_id: str, items: list[Item]
) -> list[int]:
    """Insert items, skip ones already stored. Return IDs of the new rows only"""
    if not items:
        return []

    rows = [
        {
            "source_id": source_id,
            "external_id": item.external_id,
            "title": item.title,
            "url": item.url,
            "summary": item.summary,
            "categories": list(item.categories),
            "published_at": item.published_at,
        }
        for item in items
    ]

    stmt = (
        insert(Announcement)
        .values(rows)
        .on_conflict_do_nothing(index_elements=["source_id", "external_id"])
        .returning(Announcement.id)
    )

    result = await session.execute(stmt)
    return list(result.scalars())
