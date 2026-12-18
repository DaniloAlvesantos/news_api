import feedparser as fp
import httpx

from ..config import get_settings
from ..domains.URL import URL


class Handler:
    @staticmethod
    async def get(
        safe_url: URL,
        params: dict | None = None,
        headers: dict | None = None,
    ) -> httpx.Response:
        if not safe_url.url:
            raise ValueError("Invalid URL.")

        settings = get_settings()
        merged_headers = {"User-Agent": settings.http_user_agent, **(headers or {})}

        try:
            async with httpx.AsyncClient(
                timeout=settings.http_timeout_seconds,
                follow_redirects=True,
            ) as client:
                return await client.get(
                    safe_url.url,
                    params=params,
                    headers=merged_headers,
                )
        except httpx.RequestError as e:
            raise RuntimeError(f"Error on GET method to url {safe_url.url}: {e}") from e

    @staticmethod
    async def post(
        safe_url: URL,
        headers: dict | None = None,
        payload: dict | None = None,
    ) -> httpx.Response:
        if not safe_url.url:
            raise ValueError("Invalid URL.")

        settings = get_settings()
        merged_headers = {"User-Agent": settings.http_user_agent, **(headers or {})}

        try:
            async with httpx.AsyncClient(
                timeout=settings.http_timeout_seconds,
                follow_redirects=True,
            ) as client:
                return await client.post(
                    safe_url.url,
                    headers=merged_headers,
                    json=payload,
                )
        except httpx.RequestError as e:
            raise RuntimeError(f"Error on POST method to url {safe_url.url}: {e}") from e

    @staticmethod
    async def fetch_xml(safe_url: URL) -> fp.FeedParserDict:
        try:
            response = await Handler.get(safe_url)
            response.raise_for_status()
            return fp.parse(response.content)
        except Exception as e:
            raise RuntimeError(f"Error on fetching xml: {e}") from e