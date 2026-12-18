from __future__ import annotations

import uuid

import feedparser as fp
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select

from src.db.models import ArticleORM, AssetORM, SourceORM
from src.db.session import AsyncSessionLocal, async_engine, close_resources
from src.main import app
from src.services.Handler import Handler

TEST_SOURCE_URL = "https://test-fixture.local/rss.xml"
TEST_SOURCE_NAME = "TestFixtureBR"

TEST_RSS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>TestFixtureBR</title>
    <link>https://test-fixture.local</link>
    <description>Feed de testes</description>
    <item>
      <title>Petrobras eleva produção no pré-sal em recorde histórico</title>
      <link>https://test-fixture.local/articles/petrobras-presal?utm_source=rss</link>
      <guid>test-1</guid>
      <pubDate>Fri, 18 Dec 2026 15:00:00 +0000</pubDate>
      <description>A estatal reportou avanço de produção de petróleo no trimestre.</description>
    </item>
    <item>
      <title>Itaú Unibanco divulga lucro líquido acima das expectativas</title>
      <link>https://test-fixture.local/articles/itau-lucro</link>
      <guid>test-2</guid>
      <pubDate>Fri, 18 Dec 2026 14:00:00 +0000</pubDate>
      <description>Banco supera consenso de analistas da B3 com forte ROE.</description>
    </item>
    <item>
      <title>Vale fecha acordo estratégico para minério verde</title>
      <link>https://test-fixture.local/articles/vale-minerio</link>
      <guid>test-3</guid>
      <pubDate>Fri, 18 Dec 2026 13:00:00 +0000</pubDate>
      <description>Mineradora aposta em descarbonização siderúrgica.</description>
    </item>
  </channel>
</rss>
"""


@pytest.fixture(autouse=True)
async def cleanup_test_records():
    # Ensure a clean slate before and after each test without touching real data
    async def _purge() -> None:
        async with AsyncSessionLocal() as session:
            await session.execute(
                delete(ArticleORM).where(ArticleORM.source_name == TEST_SOURCE_NAME)
            )
            await session.execute(
                delete(SourceORM).where(SourceORM.url == TEST_SOURCE_URL)
            )
            await session.commit()

    await async_engine.dispose()
    await _purge()
    yield
    await _purge()
    await close_resources()


@pytest.mark.asyncio
async def test_health_endpoint():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["postgres"] == "ok"
    assert body["redis"] == "ok"


@pytest.mark.asyncio
async def test_ingest_idempotent_dedup_cursor_pagination_and_filters(monkeypatch):
    async def fake_fetch_xml(safe_url):
        return fp.parse(TEST_RSS_XML)

    monkeypatch.setattr(Handler, "fetch_xml", staticmethod(fake_fetch_xml))

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        # 1. Invalid URL returns 400
        bad_url_resp = await client.post(
            "/v1/feeds/ingest", json={"url": "not-a-valid-url"}
        )
        assert bad_url_resp.status_code == 400

        # 2. First ingest inserts 3 articles
        r1 = await client.post(
            "/v1/feeds/ingest",
            json={"url": TEST_SOURCE_URL, "source_name": TEST_SOURCE_NAME},
        )
        assert r1.status_code == 200
        assert r1.json() == {
            "source": TEST_SOURCE_NAME,
            "url": TEST_SOURCE_URL,
            "fetched": 3,
            "inserted": 3,
            "duplicates_skipped": 0,
        }

        # 3. Second ingest deduplicates all 3 articles
        r2 = await client.post(
            "/v1/feeds/ingest",
            json={"url": TEST_SOURCE_URL, "source_name": TEST_SOURCE_NAME},
        )
        assert r2.status_code == 200
        assert r2.json()["inserted"] == 0
        assert r2.json()["duplicates_skipped"] == 3

        # 4. Cursor pagination traverses all 3 items without duplicates/skips
        page1 = await client.get(
            "/v1/news", params={"source": TEST_SOURCE_NAME, "limit": 2}
        )
        assert page1.status_code == 200
        p1 = page1.json()
        assert len(p1["data"]) == 2
        assert p1["has_more"] is True
        assert p1["next_cursor"] is not None

        page2 = await client.get(
            "/v1/news",
            params={
                "source": TEST_SOURCE_NAME,
                "limit": 2,
                "cursor": p1["next_cursor"],
            },
        )
        assert page2.status_code == 200
        p2 = page2.json()
        assert len(p2["data"]) == 1
        assert p2["has_more"] is False
        assert p2["next_cursor"] is None

        all_items = p1["data"] + p2["data"]
        assert len({item["id"] for item in all_items}) == 3
        # Ordered descending by published_at (15:00 -> 14:00 -> 13:00)
        assert "Petrobras" in all_items[0]["headline"]
        assert "Itaú" in all_items[1]["headline"]
        assert "Vale" in all_items[2]["headline"]

        # 5. Invalid cursor returns 400
        bad_cursor = await client.get("/v1/news", params={"cursor": "invalid!!!"})
        assert bad_cursor.status_code == 400

        # 6. Single article fetch + 404 on unknown UUID
        article_id = all_items[0]["id"]
        single = await client.get(f"/v1/news/{article_id}")
        assert single.status_code == 200
        assert single.json()["id"] == article_id

        missing = await client.get(f"/v1/news/{uuid.uuid4()}")
        assert missing.status_code == 404

        # 7. Portuguese full-text search (stemming: "petróleo" matches "petróleo", "minério" matches "minério")
        fts = await client.get(
            "/v1/news", params={"source": TEST_SOURCE_NAME, "q": "petróleo"}
        )
        assert fts.status_code == 200
        assert len(fts.json()["data"]) == 1
        assert "Petrobras" in fts.json()["data"][0]["headline"]

        # 8. Tag first article with PETR4 / Oil & Gas / positive / urgent to verify metadata filters
        async with AsyncSessionLocal() as session:
            petr4 = (
                await session.execute(select(AssetORM).where(AssetORM.ticker == "PETR4"))
            ).scalar_one_or_none()
            if petr4 is None:
                petr4 = AssetORM(
                    ticker="PETR4",
                    company_name="Petrobras PN",
                    aliases=["Petrobras"],
                    sector="Oil & Gas",
                )
                session.add(petr4)
                await session.flush()

            art = (
                await session.execute(
                    select(ArticleORM).where(ArticleORM.id == uuid.UUID(article_id))
                )
            ).scalar_one()
            art.assets.append(petr4)
            art.sector = "Oil & Gas"
            art.sentiment = "positive"
            art.sentiment_score = 0.88
            art.urgent = True
            art.enrichment_status = "enriched"
            await session.commit()

        filtered = await client.get(
            "/v1/news",
            params={
                "source": TEST_SOURCE_NAME,
                "ticker": "petr4",
                "sector": "oil & gas",
                "sentiment": "positive",
                "urgent": "true",
            },
        )
        assert filtered.status_code == 200
        data = filtered.json()["data"]
        assert len(data) == 1
        assert data[0]["id"] == article_id
        assert data[0]["tickers"] == ["PETR4"]
        assert data[0]["urgent"] is True
