from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from ...db.models import ArticleORM
from ...db.session import get_db
from ...repositories.news_repository import InvalidCursorError, NewsRepository
from ...schemas.news import (
    BatchIngestResponse,
    IngestFeedRequest,
    IngestFeedResponse,
    IngestSourceError,
    NewsItemResponse,
    PaginatedNewsResponse,
)
from ...services.ingestion_service import IngestionService

router = APIRouter(tags=["News"])


def _to_news_item(article: ArticleORM) -> NewsItemResponse:
    return NewsItemResponse(
        id=article.id,
        headline=article.headline,
        summary=article.summary,
        url=article.url,
        source=article.source_name,
        published_at=article.published_at,
        tickers=article.tickers,
        sector=article.sector,
        theme=article.theme,
        sentiment=article.sentiment,
        sentiment_score=article.sentiment_score,
        urgent=article.urgent,
        enrichment_status=article.enrichment_status,
    )


@router.get("/news", response_model=PaginatedNewsResponse)
async def list_news(
    ticker: str | None = Query(
        default=None, description="Filter by B3 ticker symbol (e.g. PETR4)"
    ),
    sector: str | None = Query(
        default=None, description="Filter by market sector (case-insensitive)"
    ),
    sentiment: str | None = Query(
        default=None, description="Filter by sentiment (positive, neutral, negative)"
    ),
    urgent: bool | None = Query(
        default=None, description="Filter urgent/breaking news only"
    ),
    source: str | None = Query(
        default=None, description="Filter by source name (partial match)"
    ),
    q: str | None = Query(
        default=None,
        description="Full-text search query (Portuguese stemmer on headline & summary)",
    ),
    from_date: datetime | None = Query(
        default=None,
        alias="from",
        description="Include articles published at or after this ISO-8601 timestamp",
    ),
    to_date: datetime | None = Query(
        default=None,
        alias="to",
        description="Include articles published at or before this ISO-8601 timestamp",
    ),
    cursor: str | None = Query(
        default=None, description="Opaque pagination cursor returned by previous page"
    ),
    limit: int = Query(default=20, ge=1, le=100, description="Page size (1-100)"),
    db: AsyncSession = Depends(get_db),
) -> PaginatedNewsResponse:
    try:
        articles, next_cursor, has_more = await NewsRepository.list_news(
            db,
            ticker=ticker,
            sector=sector,
            sentiment=sentiment,
            urgent=urgent,
            source=source,
            q=q,
            from_dt=from_date,
            to_dt=to_date,
            cursor=cursor,
            limit=limit,
        )
    except InvalidCursorError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return PaginatedNewsResponse(
        data=[_to_news_item(article) for article in articles],
        next_cursor=next_cursor,
        has_more=has_more,
    )


@router.get("/news/{news_id}", response_model=NewsItemResponse)
async def get_news_by_id(
    news_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
) -> NewsItemResponse:
    article = await NewsRepository.get_by_id(db, news_id)
    if article is None:
        raise HTTPException(status_code=404, detail="Article not found.")
    return _to_news_item(article)


@router.post("/feeds/ingest", response_model=IngestFeedResponse)
async def ingest_feed(
    payload: IngestFeedRequest,
    db: AsyncSession = Depends(get_db),
) -> IngestFeedResponse:
    try:
        result = await IngestionService.ingest_feed_url(
            db,
            url=payload.url,
            source_name=payload.source_name,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return IngestFeedResponse(
        source=result.source,
        url=result.url,
        fetched=result.fetched,
        inserted=result.inserted,
        duplicates_skipped=result.duplicates_skipped,
    )


@router.post("/feeds/ingest-all", response_model=BatchIngestResponse)
async def ingest_all_feeds(
    db: AsyncSession = Depends(get_db),
) -> BatchIngestResponse:
    sources = await NewsRepository.list_enabled_sources(db, kind="rss")
    results: list[IngestFeedResponse] = []
    errors: list[IngestSourceError] = []

    for src in sources:
        try:
            res = await IngestionService.ingest_feed_url(
                db, url=src.url, source_name=src.name
            )
            results.append(
                IngestFeedResponse(
                    source=res.source,
                    url=res.url,
                    fetched=res.fetched,
                    inserted=res.inserted,
                    duplicates_skipped=res.duplicates_skipped,
                )
            )
        except Exception as exc:
            await db.rollback()
            errors.append(
                IngestSourceError(source=src.name, url=src.url, error=str(exc))
            )

    return BatchIngestResponse(results=results, errors=errors)
