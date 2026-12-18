# Phase 1 — Architecture & Code Changes

This document explains the changes implemented in **Phase 1** of the **BR Financial News API** (`news_api`), covering the project structure, design decisions, database schema, code walkthrough by layer, API endpoints, and how to run and test locally.

---

## 1. High-Level Overview

Phase 1 transforms the initial FastAPI prototype into a layered, database-backed financial news API designed for the Brazilian market (B3 / CVM):

1. **Infrastructure & Config:** Containerized **PostgreSQL 16** and **Redis 7** via Docker Compose, wired to centralized environment settings (`pydantic-settings`).
2. **Persistence & Indexing:** Async **SQLAlchemy 2.0** (`asyncpg`) + **Alembic** migrations with:
   * SHA-256 URL hash deduplication (`ON CONFLICT DO NOTHING`).
   * **Keyset (cursor) pagination** backed by a composite `(published_at DESC, id DESC)` index.
   * **Portuguese full-text search** backed by a PostgreSQL generated `TSVECTOR` column and GIN index.
   * Forward-compatible enrichment columns (`tickers`, `sector`, `theme`, `sentiment`, `sentiment_score`, `urgent`, `enrichment_status`) ready for Phase 2 (local Ollama worker).
3. **Async RSS Ingestion & Normalization:** Non-blocking `httpx.AsyncClient` fetching, HTML stripping, URL canonicalization (removing tracking query parameters), and UTC timestamp parsing.
4. **Versioned REST API (`/v1`):** Endpoints for ingesting RSS feeds, listing news with filters & cursor pagination, fetching single articles, and checking PostgreSQL + Redis health.

### Architecture Flow

```mermaid
flowchart LR
    RSS["Brazilian Financial RSS<br/>(NeoFeed, InfoMoney, Money Times)"]
    Handler["Handler.fetch_xml<br/>(async httpx + feedparser)"]
    Norm["rss_normalizer.normalize_feed<br/>(HTML strip, URL canonicalize, SHA-256)"]
    Repo["NewsRepository<br/>(ON CONFLICT DO NOTHING,<br/>Keyset Cursor, PT-BR FTS)"]
    PG[("PostgreSQL 16<br/>sources, assets, articles,<br/>article_tickers")]
    Redis[("Redis 7<br/>Health + Phase 2/3 Queue & PubSub")]
    API["FastAPI /v1 Router<br/>GET /v1/news, POST /v1/feeds/ingest"]

    RSS --> Handler --> Norm --> Repo --> PG
    API --> Repo
    API --> Redis
```

---

## 2. Project Directory Structure

```text
news_api/
├── alembic/
│   ├── env.py                          # Async Alembic runner wired to src.config & Base.metadata
│   ├── script.py.mako                  # Migration template
│   └── versions/
│       └── 001_initial_schema.py       # Creates sources, assets, articles, article_tickers + indexes
├── alembic.ini                         # Alembic configuration
├── docker-compose.yml                  # PostgreSQL 16 + Redis 7 with healthchecks & volumes
├── .env.example                        # Local environment variable defaults
├── pyproject.toml                      # Dependencies + pytest/asyncio configuration
├── requirements.txt                    # Frozen virtual environment dependencies
├── test.http                           # Ready-to-run REST Client requests
├── docs/
│   └── phase-1-architecture-and-changes.md
├── src/
│   ├── __init__.py                     # Package marker (enables relative imports under fastapi dev)
│   ├── config.py                       # pydantic-settings configuration
│   ├── main.py                         # FastAPI app, lifespan, /, /health, mounts /v1 router
│   ├── db/
│   │   ├── __init__.py
│   │   ├── models.py                   # SQLAlchemy 2.0 ORM models + GIN & cursor indexes
│   │   ├── session.py                  # Async engine, AsyncSessionLocal, get_db, get_redis
│   │   └── seed.py                     # Idempotent seed for 3 BR RSS sources & 25 B3 tickers
│   ├── domains/
│   │   ├── RSS.py                      # Normalized RSS channel domain object
│   │   ├── URL.py                      # Regex-validated URL value object
│   │   └── UUID.py                     # Validated UUID value object
│   ├── DTOs/
│   │   └── RSSItem.py                  # Frozen dataclass for normalized RSS entries
│   ├── models/
│   │   └── News.py                     # News domain model
│   ├── repositories/
│   │   ├── __init__.py
│   │   └── news_repository.py          # DB queries, upsert dedup, cursor encode/decode, FTS
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── news.py                     # Pydantic v2 request/response DTOs
│   ├── routers/
│   │   ├── __init__.py
│   │   └── v1/
│   │       ├── __init__.py
│   │       └── news.py                 # /v1/news, /v1/news/{id}, /v1/feeds/ingest, /ingest-all
│   └── services/
│       ├── Handler.py                  # Async HTTP/XML fetcher using httpx.AsyncClient
│       ├── rss_normalizer.py           # Feed normalization, HTML cleaning & URL hashing
│       └── ingestion_service.py        # Fetch -> normalize -> persist orchestration
└── tests/
    ├── test_rss_normalizer.py          # Unit tests for normalization & URL hashing
    ├── test_cursor.py                  # Unit tests for cursor encode/decode & error handling
    └── test_api_news.py                # Integration tests against live PostgreSQL & Redis
```

---

## 3. Code Walkthrough (Layer by Layer)

### A. Initial Fixes to Existing Domain Models

Before building Phase 1, several bugs in the existing domain files were fixed:

* **`src/domains/URL.py`**
  * Replaced invalid `@property.getter` (which raised `TypeError` on import) with `@property`.
  * Extracted the matched URL string via `match.group(0) if match else None` instead of storing the raw `re.Match` object.
* **`src/domains/RSS.py`**
  * Replaced `@property.getter` with `@property` and guarded `logo.url if logo else None` to prevent `AttributeError` when a feed has no logo.
* **`src/models/News.py`**
  * Fixed the broken import (`from domains import UUID` -> `from ..domains.UUID import UUID`), fixed `id.uuid` -> `id.id`, replaced `@property.getter` with `@property`, exposed `.id`, `url`, `summary`, `published_at`, and made AI enrichment fields optional (`str | None` / `float | None`) so unenriched articles can be represented cleanly.
* **`src/DTOs/RSSItem.py`**
  * Added `published_at: datetime` (UTC-aware) and `url_hash: str` (64-char SHA-256 hex digest) so normalized feed entries carry everything needed for persistence and deduplication.
* **`src/__init__.py`**
  * Added package marker so `fastapi dev src/main.py` resolves `src.main:app` instead of importing `main` as a top-level module without a parent package.

---

### B. Infrastructure & Configuration

* **`docker-compose.yml`**
  * Spins up `postgres:16-alpine` (port `5432`) and `redis:7-alpine` (port `6379`) with `pg_isready` / `redis-cli ping` healthchecks and named Docker volumes (`pgdata`, `redisdata`) so data survives container restarts.
* **`src/config.py`**
  * Uses `pydantic_settings.BaseSettings` (`Settings`) cached with `@lru_cache` (`get_settings()`).
  * Automatically reads overrides from `.env` (see `.env.example`) while providing working local defaults for `DATABASE_URL`, `REDIS_URL`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`, `HTTP_TIMEOUT_SECONDS`, and `HTTP_USER_AGENT`.

---

### C. Database Layer (`src/db/` & `alembic/`)

#### Schema Overview (`src/db/models.py` & `alembic/versions/001_initial_schema.py`)

```mermaid
erDiagram
    sources ||--o{ articles : publishes
    articles ||--o{ article_tickers : mentions
    assets ||--o{ article_tickers : referenced_in

    sources {
        uuid id PK
        string name
        text url UK
        string kind
        bool enabled
        timestamptz last_fetched_at
    }

    articles {
        uuid id PK
        string url_hash UK
        text url
        text guid
        uuid source_id FK
        string source_name
        text headline
        text summary
        text content
        timestamptz published_at
        timestamptz created_at
        string sector
        string theme
        string sentiment
        float sentiment_score
        bool urgent
        string enrichment_status
        tsvector search_vector
    }

    assets {
        string ticker PK
        string company_name
        jsonb aliases
        string sector
    }

    article_tickers {
        uuid article_id PK,FK
        string ticker PK,FK
    }
```

Key design choices in `src/db/models.py`:

1. **Deduplication (`url_hash`):** `VARCHAR(64)` unique index storing the SHA-256 hash of each article's canonical URL. Re-ingesting the same feed never creates duplicates.
2. **Cursor Pagination Index (`ix_articles_published_id`):** Composite index on `(published_at DESC, id DESC)`. Allows fast `O(log N)` pagination without `OFFSET` drift when new articles arrive in real time.
3. **Portuguese Full-Text Search (`search_vector`):** PostgreSQL `GENERATED ALWAYS AS (to_tsvector('portuguese', coalesce(headline, '') || ' ' || coalesce(summary, ''))) STORED` column with a **GIN** index (`ix_articles_search_vector`). PostgreSQL maintains this automatically on every insert/update and supports Portuguese stemming (e.g., searching `"petróleo"` or `"dividendos"`).
4. **Many-to-Many Tickers (`assets` + `article_tickers`):** Normalizes B3 tickers (`PETR4`, `VALE3`, `ITUB4`, etc.) with JSONB `aliases` and `sector`, with an index on `(ticker, article_id)` for fast `?ticker=PETR4` filtering. `ArticleORM.assets` uses `lazy="selectin"` so tickers load cleanly in async SQLAlchemy without lazy-loading errors.

#### Session & Resource Management (`src/db/session.py`)
* Configures `async_engine` (`postgresql+asyncpg://...`, `pool_pre_ping=True`) and `AsyncSessionLocal` (`expire_on_commit=False`).
* Provides FastAPI dependency `get_db()`, lazy singleton `get_redis()`, and `close_resources()` called during FastAPI shutdown `lifespan`.

#### Database Seeding (`src/db/seed.py`)
* Runnable via `.venv/bin/python -m src.db.seed`.
* Uses PostgreSQL `INSERT ... ON CONFLICT DO NOTHING` so running it multiple times is safe and idempotent.
* Seeds 3 Brazilian financial RSS sources (`NeoFeed`, `InfoMoney`, `Money Times`) and 25 major B3 / Ibovespa tickers with company names, aliases, and sectors.

---

### D. Async Fetching & RSS Normalization (`src/services/`)

#### 1. `src/services/Handler.py`
* Migrated from synchronous `requests` to asynchronous `httpx.AsyncClient` so network I/O never blocks FastAPI's event loop.
* Sets a configurable timeout (`http_timeout_seconds`), `follow_redirects=True`, and a proper `User-Agent` header (several Brazilian financial news sites block Python's default `python-requests` user agent with `403 Forbidden`).
* `Handler.fetch_xml(safe_url)` fetches the remote XML bytes asynchronously and parses them with `feedparser.parse(...)`.

#### 2. `src/services/rss_normalizer.py`
Turns messy, inconsistent RSS/Atom XML into clean, deterministic domain objects:
* `strip_html(raw_text)`: Decodes HTML entities (`&amp;`, `&nbsp;`, etc.), strips HTML tags (`<p>`, `<b>`, `<img>`), and collapses whitespace.
* `normalize_article_url(raw_url)`: Lowercases scheme & host, strips trailing slashes, removes tracking query parameters (`utm_*`, `fbclid`, `gclid`, `mc_cid`, `mc_eid`), and sorts remaining query parameters so identical articles with different UTM tags normalize to the exact same URL.
* `compute_url_hash(raw_url)`: Computes `SHA-256` over the normalized URL.
* `parse_entry_datetime(entry)`: Converts `feedparser`'s `published_parsed` / `updated_parsed` `struct_time` into a timezone-aware UTC `datetime` (falling back to `datetime.now(timezone.utc)` if missing).
* `normalize_feed(raw_feed, fallback_source, fallback_url)`: Builds a typed `RSS` object containing deduplicated `RSSItem` entries while safely skipping malformed entries (missing title or invalid URL).

#### 3. `src/services/ingestion_service.py`
Orchestrates the ingestion pipeline:
1. Validates the input URL with `URL(url)`.
2. Fetches raw XML via `Handler.fetch_xml`.
3. Normalizes entries via `normalize_feed`.
4. Looks up or registers the feed in `sources` (`NewsRepository.get_or_create_source`).
5. Upserts articles via `NewsRepository.upsert_rss_items`, updates `source.last_fetched_at`, and commits.
6. Returns `IngestResult(source, url, fetched, inserted, duplicates_skipped)`.

---

### E. Repository & Cursor Pagination (`src/repositories/news_repository.py`)

#### Opaque Cursor Pagination (`encode_cursor` / `decode_cursor`)
Instead of fragile `OFFSET` pagination (which duplicates or skips articles whenever new news is ingested), pages use a URL-safe Base64 JSON cursor containing the last item's `(published_at, id)`:

```json
{"published_at": "2026-12-18T17:55:25+00:00", "id": "550e8400-e29b-41d4-a716-446655440000"}
```

When `cursor` is provided, `NewsRepository.list_news` applies PostgreSQL row-value comparison:
```sql
WHERE (published_at, id) < (:cursor_dt, :cursor_id)
ORDER BY published_at DESC, id DESC
LIMIT :limit + 1
```
Fetching `limit + 1` rows tells us whether `has_more` is `True` without running a slow `COUNT(*)` query. Malformed cursors raise `InvalidCursorError`, which the router translates into `400 Bad Request`.

#### Filtering & Search
`NewsRepository.list_news` dynamically composes SQLAlchemy predicates for:
* `ticker` — `EXISTS` check via `ArticleORM.assets.any(AssetORM.ticker == ticker.upper())` (avoids duplicate join rows).
* `sector`, `sentiment` — case-insensitive match (`ilike`).
* `urgent` — boolean filter.
* `source` — partial case-insensitive match on `source_name`.
* `q` — PostgreSQL full-text search via `search_vector @@ websearch_to_tsquery('portuguese', q)`.
* `from` / `to` — ISO-8601 datetime range filters on `published_at`.

#### Idempotent Upsert
`NewsRepository.upsert_rss_items` uses PostgreSQL's native:
```python
insert(ArticleORM)
    .values(rows)
    .on_conflict_do_nothing(index_elements=["url_hash"])
    .returning(ArticleORM.id)
```
This guarantees atomicity and lets us compute `inserted` vs `duplicates_skipped` in a single database round-trip.

---

### F. API Delivery Layer (`src/schemas/`, `src/routers/v1/`, `src/main.py`)

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/` | Service metadata & link to `/docs` |
| `GET` | `/health` | Live connectivity check for PostgreSQL (`SELECT 1`) and Redis (`PING`) |
| `POST` | `/v1/feeds/ingest` | Fetch, normalize, deduplicate & store a single RSS feed URL |
| `POST` | `/v1/feeds/ingest-all` | Ingest all enabled RSS sources in the `sources` table (captures per-source errors without aborting the batch) |
| `GET` | `/v1/news` | Cursor-paginated news feed with filters (`ticker`, `sector`, `sentiment`, `urgent`, `source`, `q`, `from`, `to`, `cursor`, `limit`) |
| `GET` | `/v1/news/{news_id}` | Retrieve a single article by UUID (`404` if not found) |

* **`src/schemas/news.py`**: Strict Pydantic v2 models (`NewsItemResponse`, `PaginatedNewsResponse`, `IngestFeedRequest`, `IngestFeedResponse`, `BatchIngestResponse`, `HealthResponse`) automatically generating OpenAPI 3.1 docs at `/docs`.
* **`src/main.py`**: Wires the FastAPI `lifespan` context manager (cleanly closing DB pools and Redis connections on shutdown), mounts `v1_router`, and exposes `/` and `/health`.

---

## 4. Tests & Verification (`tests/`)

| Test File | What It Verifies |
| :--- | :--- |
| `tests/test_rss_normalizer.py` | HTML stripping, tracking param removal (`utm_*`, `fbclid`), case/slash URL canonicalization, SHA-256 hash determinism, intra-feed deduplication, invalid URL skipping, and UTC timestamp parsing. |
| `tests/test_cursor.py` | Cursor encode/decode round-trip and `InvalidCursorError` on invalid Base64, empty JSON, non-object JSON, and invalid timestamp/UUID payloads. |
| `tests/test_api_news.py` | End-to-end integration tests against PostgreSQL & Redis: `/health`, `400` on invalid URL/cursor, `404` on missing UUID, idempotent `POST /v1/feeds/ingest` (first call inserts 3, second call skips 3), full cursor traversal with zero overlap, Portuguese FTS (`q=petróleo`), and `ticker`/`sector`/`sentiment`/`urgent` filtering. |

---

## 5. How to Run Locally

```bash
# 1. Start PostgreSQL 16 and Redis 7
docker compose up -d --wait

# 2. Apply database migrations
.venv/bin/alembic upgrade head

# 3. Seed Brazilian financial RSS sources & B3 assets (idempotent)
.venv/bin/python -m src.db.seed

# 4. Run automated test suite
.venv/bin/pytest -v

# 5. Start the FastAPI development server (from project root)
.venv/bin/fastapi dev src/main.py
```

Once running:
* Interactive OpenAPI docs: `http://127.0.0.1:8000/docs`
* Ready-to-run HTTP requests: `test.http`

---

## 6. Roadmap — Next Phases

* **Phase 2:** Scheduled ingestion worker (RSS + CVM `dados.cvm.gov.br` *Fatos Relevantes* / IPE filings) + Redis job queue + local **Ollama** structured-output enrichment (`tickers`, `sector`, `theme`, `sentiment`, `sentiment_score`, `urgent`).
* **Phase 3:** Redis Pub/Sub broadcast on article commit + `WS /v1/stream` WebSocket endpoint with per-client filters.
* **Phase 4:** Hashed `Bearer` API keys, Redis sliding-window rate limiting (`X-RateLimit-*` headers), and `/sandbox` mock mode.
