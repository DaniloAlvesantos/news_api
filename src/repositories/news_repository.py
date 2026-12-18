from __future__ import annotations

import base64
import binascii
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

from sqlalchemy import func, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import ArticleORM, AssetORM, SourceORM
from ..DTOs.RSSItem import RSSItem


class InvalidCursorError(ValueError):
    """Raised when a pagination cursor cannot be decoded or parsed."""


@dataclass(frozen=True)
class UpsertStats:
    inserted_ids: list[uuid.UUID]
    inserted: int
    duplicates_skipped: int


def encode_cursor(published_at: datetime, article_id: uuid.UUID) -> str:
    payload = {
        "published_at": published_at.isoformat(),
        "id": str(article_id),
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii")


def decode_cursor(cursor: str) -> tuple[datetime, uuid.UUID]:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        decoded = base64.urlsafe_b64decode(padded.encode("ascii"))
        payload = json.loads(decoded.decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("Cursor payload must be a JSON object.")

        dt = datetime.fromisoformat(payload["published_at"])
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        article_id = uuid.UUID(payload["id"])
        return dt, article_id
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
        raise InvalidCursorError("Invalid pagination cursor.") from exc


class NewsRepository:
    @staticmethod
    async def get_or_create_source(
        session: AsyncSession,
        *,
        name: str,
        url: str,
        kind: str = "rss",
    ) -> SourceORM:
        stmt = select(SourceORM).where(SourceORM.url == url)
        existing = (await session.execute(stmt)).scalar_one_or_none()
        if existing is not None:
            return existing

        source = SourceORM(name=name, url=url, kind=kind, enabled=True)
        session.add(source)
        await session.flush()
        return source

    @staticmethod
    async def list_enabled_sources(
        session: AsyncSession, kind: str | None = None
    ) -> list[SourceORM]:
        stmt = select(SourceORM).where(SourceORM.enabled.is_(True))
        if kind:
            stmt = stmt.where(SourceORM.kind == kind)
        stmt = stmt.order_by(SourceORM.name.asc())
        return list((await session.execute(stmt)).scalars().all())

    @staticmethod
    async def upsert_rss_items(
        session: AsyncSession,
        *,
        items: list[RSSItem],
        source_name: str,
        source_id: uuid.UUID | None = None,
    ) -> UpsertStats:
        if not items:
            return UpsertStats(inserted_ids=[], inserted=0, duplicates_skipped=0)

        rows = [
            {
                "id": uuid.uuid4(),
                "url_hash": item.url_hash,
                "url": item.link.url,
                "guid": item.guid,
                "source_id": source_id,
                "source_name": source_name,
                "headline": item.title,
                "summary": item.description or None,
                "content": item.content or None,
                "published_at": item.published_at,
                "urgent": False,
                "enrichment_status": "pending",
            }
            for item in items
            if item.link.url
        ]

        if not rows:
            return UpsertStats(inserted_ids=[], inserted=0, duplicates_skipped=0)

        stmt = (
            insert(ArticleORM)
            .values(rows)
            .on_conflict_do_nothing(index_elements=["url_hash"])
            .returning(ArticleORM.id)
        )
        result = await session.execute(stmt)
        inserted_ids = list(result.scalars().all())
        inserted_count = len(inserted_ids)
        duplicates_skipped = len(rows) - inserted_count

        return UpsertStats(
            inserted_ids=inserted_ids,
            inserted=inserted_count,
            duplicates_skipped=duplicates_skipped,
        )

    @staticmethod
    async def get_by_id(
        session: AsyncSession, article_id: uuid.UUID
    ) -> ArticleORM | None:
        stmt = select(ArticleORM).where(ArticleORM.id == article_id)
        return (await session.execute(stmt)).scalar_one_or_none()

    @staticmethod
    async def list_news(
        session: AsyncSession,
        *,
        ticker: str | None = None,
        sector: str | None = None,
        sentiment: str | None = None,
        urgent: bool | None = None,
        source: str | None = None,
        q: str | None = None,
        from_dt: datetime | None = None,
        to_dt: datetime | None = None,
        cursor: str | None = None,
        limit: int = 20,
    ) -> tuple[list[ArticleORM], str | None, bool]:
        stmt = select(ArticleORM)

        if ticker:
            stmt = stmt.where(
                ArticleORM.assets.any(AssetORM.ticker == ticker.strip().upper())
            )
        if sector:
            stmt = stmt.where(ArticleORM.sector.ilike(sector.strip()))
        if sentiment:
            stmt = stmt.where(ArticleORM.sentiment.ilike(sentiment.strip()))
        if urgent is not None:
            stmt = stmt.where(ArticleORM.urgent.is_(urgent))
        if source:
            stmt = stmt.where(ArticleORM.source_name.ilike(f"%{source.strip()}%"))
        if q and q.strip():
            stmt = stmt.where(
                ArticleORM.search_vector.op("@@")(
                    func.websearch_to_tsquery("portuguese", q.strip())
                )
            )
        if from_dt is not None:
            stmt = stmt.where(ArticleORM.published_at >= from_dt)
        if to_dt is not None:
            stmt = stmt.where(ArticleORM.published_at <= to_dt)

        if cursor:
            cursor_dt, cursor_id = decode_cursor(cursor)
            stmt = stmt.where(
                tuple_(ArticleORM.published_at, ArticleORM.id)
                < tuple_(cursor_dt, cursor_id)
            )

        stmt = stmt.order_by(
            ArticleORM.published_at.desc(), ArticleORM.id.desc()
        ).limit(limit + 1)

        rows = list((await session.execute(stmt)).scalars().all())
        has_more = len(rows) > limit
        items = rows[:limit]

        next_cursor: str | None = None
        if has_more and items:
            last = items[-1]
            next_cursor = encode_cursor(last.published_at, last.id)

        return items, next_cursor, has_more
