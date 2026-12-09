import asyncio
from dataclasses import dataclass

import httpx


class ResponseTooLarge(Exception):
    """Exception for when the response exceeds the limit max_bytes"""


@dataclass(frozen=True)
class Page:
    content: bytes = b""
    etag: str | None = None
    last_modified: str | None = None
    not_modified: bool = False


class Fetcher:
    def __init__(self, client: httpx.AsyncClient, max_bytes: int, attempts: int = 3):
        self.client = client
        self.max_bytes = max_bytes
        self.attempts = attempts

    async def get(self, url: str, etag: str | None, last_modified: str | None) -> Page:
        # Conditional request: server answers with 304 with no body if unchanged
        headers = {}
        if etag:
            headers["If-None-Match"] = etag
        if last_modified:
            headers["If-Modified-Since"] = last_modified

        for attempt in range(1, self.attempts + 1):
            try:
                return await self._get_once(url, headers)
            except httpx.HTTPStatusError as e:
                status = e.response.status_code
                retryable = status >= 500 or status == 429
                if not retryable or attempt == self.attempts:
                    raise
            except httpx.TransportError:
                if attempt == self.attempts:
                    raise
            await asyncio.sleep(2**attempt)  # Exponential backoff
        raise ValueError("attempts must be at least 1")

    async def _get_once(self, url: str, headers: dict[str, str]) -> Page:
        # Stream: stop reading once the size cap is reached:
        async with self.client.stream("GET", url, headers=headers) as response:
            if response.status_code == 304:
                return Page(not_modified=True)

            # If status code is 4xx or 5xx it raises httpx.HTTPStatusError
            response.raise_for_status()
            content = bytearray()
            # Async iterator for chunks that might not have arrived yet
            async for chunk in response.aiter_bytes():
                content.extend(chunk)
                if len(content) > self.max_bytes:
                    raise ResponseTooLarge(url)

            return Page(
                content=bytes(content),
                etag=response.headers.get("etag"),
                last_modified=response.headers.get("last-modified"),
            )
