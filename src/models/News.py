from datetime import datetime
from typing import List

from ..domains.UUID import UUID


class News:
    def __init__(
        self,
        id: UUID,
        headline: str,
        tickers: List[str],
        sector: str | None,
        theme: str | None,
        sentiment: str | None,
        sentimentScore: float | None,
        source: str,
        urgent: bool = False,
        url: str | None = None,
        summary: str | None = None,
        published_at: datetime | None = None,
    ):
        self._id = id.id
        self._headline = headline
        self._tickers = tickers
        self._sector = sector
        self._theme = theme
        self._sentiment = sentiment
        self._sentimentScore = sentimentScore
        self._source = source
        self._urgent = urgent
        self._url = url
        self._summary = summary
        self._published_at = published_at

    @property
    def id(self) -> str | None:
        return self._id

    @property
    def headline(self) -> str:
        return self._headline

    @property
    def tickers(self) -> List[str]:
        return self._tickers

    @property
    def sector(self) -> str | None:
        return self._sector

    @property
    def theme(self) -> str | None:
        return self._theme

    @property
    def sentiment(self) -> str | None:
        return self._sentiment

    @property
    def sentimentScore(self) -> float | None:
        return self._sentimentScore

    @property
    def source(self) -> str:
        return self._source

    @property
    def urgent(self) -> bool:
        return self._urgent

    @property
    def url(self) -> str | None:
        return self._url

    @property
    def summary(self) -> str | None:
        return self._summary

    @property
    def published_at(self) -> datetime | None:
        return self._published_at