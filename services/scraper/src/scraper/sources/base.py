from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


# frozen=True: an Item is immutable after created
@dataclass(frozen=True)
class Item:
    """One announcement, same shape from every source"""

    external_id: str
    title: str
    url: str
    summary: str
    categories: tuple[str, ...]
    published_at: datetime | None


# Protocol declares an interface
class Source(Protocol):
    id: str
    url: str

    def parse(self, content: bytes) -> list[Item]: ...
