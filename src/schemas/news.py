from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class NewsItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    headline: str
    summary: str | None = None
    url: str
    source: str
    published_at: datetime
    tickers: list[str] = Field(default_factory=list)
    sector: str | None = None
    theme: str | None = None
    sentiment: str | None = None
    sentiment_score: float | None = None
    urgent: bool = False
    enrichment_status: str = "pending"


class PaginatedNewsResponse(BaseModel):
    data: list[NewsItemResponse]
    next_cursor: str | None = None
    has_more: bool


class IngestFeedRequest(BaseModel):
    url: str = Field(..., examples=["https://neofeed.com.br/feed/"])
    source_name: str | None = Field(default=None, examples=["NeoFeed"])


class IngestFeedResponse(BaseModel):
    source: str
    url: str
    fetched: int
    inserted: int
    duplicates_skipped: int


class IngestSourceError(BaseModel):
    source: str
    url: str
    error: str


class BatchIngestResponse(BaseModel):
    results: list[IngestFeedResponse]
    errors: list[IngestSourceError] = Field(default_factory=list)


class HealthResponse(BaseModel):
    status: str
    postgres: str
    redis: str
