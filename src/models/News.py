from domains import UUID
from typing import List

class News: 
    def __init__(self, id: UUID, headline: str, tickers: List[str], sector: str, theme: str, sentiment: str, sentimentScore: float, source: str):
        self._id = id.uuid
        self._headline = headline
        self._tickers = tickers
        self._sector = sector
        self._theme = theme
        self._sentiment = sentiment
        self._sentimentScore = sentimentScore
        self._source = source

    @property.getter
    def headline(self) -> str:
        return self._headline

    @property.getter
    def tickers(self) -> List[str]:
        return self._tickers

    @property.getter
    def sector(self) -> str:
        return self._sector

    @property.getter
    def theme(self) -> str:
        return self._theme

    @property.getter
    def sentiment(self) -> str:
        return self._sentiment

    @property.getter
    def sentimentScore(self) -> float:
        return self._sentimentScore

    @property.getter
    def source(self) -> str:
        return self._source