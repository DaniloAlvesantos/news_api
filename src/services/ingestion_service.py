from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlsplit

from sqlalchemy.ext.asyncio import AsyncSession

from ..domains.URL import URL
from ..repositories.news_repository import NewsRepository
from .Handler import Handler
from .rss_normalizer import normalize_feed


@dataclass(frozen=True)
class IngestResult:
    source: str
    url: str
    fetched: int
    inserted: int
    duplicates_skipped: int


class IngestionService:
    @staticmethod
    async def ingest_feed_url(
        session: AsyncSession,
        *,
        url: str,
        source_name: str | None = None,
    ) -> IngestResult:
        safe_url = URL(url)
        if not safe_url.url:
            raise ValueError("Invalid URL.")

        raw_feed = await Handler.fetch_xml(safe_url)
        fallback_name = source_name or urlsplit(safe_url.url).netloc
        normalized = normalize_feed(
            raw_feed,
            fallback_source=fallback_name,
            fallback_url=safe_url.url,
        )

        resolved_source_name = source_name or normalized.title or fallback_name
        source = await NewsRepository.get_or_create_source(
            session,
            name=resolved_source_name,
            url=safe_url.url,
            kind="rss",
        )

        stats = await NewsRepository.upsert_rss_items(
            session,
            items=normalized.items,
            source_name=source.name,
            source_id=source.id,
        )
        source.last_fetched_at = datetime.now(timezone.utc)
        await session.commit()

        return IngestResult(
            source=source.name,
            url=source.url,
            fetched=len(normalized.items),
            inserted=stats.inserted,
            duplicates_skipped=stats.duplicates_skipped,
        )

    @staticmethod
    async def ingest_all_enabled_sources(
        session: AsyncSession,
    ) -> list[IngestResult]:
        sources = await NewsRepository.list_enabled_sources(session, kind="rss")
        results: list[IngestResult] = []
        for source in sources:
            result = await IngestionService.ingest_feed_url(
                session,
                url=source.url,
                source_name=source.name,
            )
            results.append(result)
        return results
