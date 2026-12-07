import httpx
import pytest

from scraper.fetch import Fetcher, ResponseTooLarge

URL = "https://ice.uniwa.gr/feed/"


async def test_sends_conditional_headers_and_handles_304(respx_mock):
    route = respx_mock.get(URL).mock(return_value=httpx.Response(304))
    async with httpx.AsyncClient() as client:
        page = await Fetcher(client, max_bytes=1000).get(
            URL, '"abc"', "Mon, 07 Dec 2026"
        )
    assert page.not_modified
    assert route.calls.last.request.headers["If-None-Match"] == '"abc"'


async def test_returns_body_and_etag(respx_mock):
    respx_mock.get(URL).mock(
        return_value=httpx.Response(200, content=b"<rss/>", headers={"ETag": '"v2"'})
    )
    async with httpx.AsyncClient() as client:
        page = await Fetcher(client, max_bytes=1000).get(URL, None, None)
    assert (page.content, page.etag) == (b"<rss/>", '"v2"')


async def test_rejects_huge_response(respx_mock):
    respx_mock.get(URL).mock(return_value=httpx.Response(200, content=b"x" * 2000))
    async with httpx.AsyncClient() as client:
        with pytest.raises(ResponseTooLarge):
            await Fetcher(client, max_bytes=1000).get(URL, None, None)


async def test_no_retry_on_404(respx_mock):
    route = respx_mock.get(URL).mock(return_value=httpx.Response(404))
    async with httpx.AsyncClient() as client:
        with pytest.raises(httpx.HTTPStatusError):
            await Fetcher(client, max_bytes=1000).get(URL, None, None)
    assert route.call_count == 1


async def test_retries_server_error_then_succeeds(respx_mock, monkeypatch):
    async def no_sleep(_seconds):
        return None

    # skip the real backoff wait so the test stays fast
    monkeypatch.setattr("scraper.fetch.asyncio.sleep", no_sleep)
    route = respx_mock.get(URL).mock(
        side_effect=[httpx.Response(503), httpx.Response(200, content=b"ok")]
    )
    async with httpx.AsyncClient() as client:
        page = await Fetcher(client, max_bytes=1000).get(URL, None, None)
    assert page.content == b"ok"
    assert route.call_count == 2


async def test_gives_up_after_max_attempts(respx_mock, monkeypatch):
    async def no_sleep(_seconds):
        return None

    monkeypatch.setattr("scraper.fetch.asyncio.sleep", no_sleep)
    route = respx_mock.get(URL).mock(return_value=httpx.Response(500))
    async with httpx.AsyncClient() as client:
        with pytest.raises(httpx.HTTPStatusError):
            await Fetcher(client, max_bytes=1000, attempts=3).get(URL, None, None)
    assert route.call_count == 3
