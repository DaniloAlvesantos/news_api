from .URL import URL
from typing import List
from ..DTOs.RSSItem import RSSItem

class RSS:
    def __init__(self, title: str, link: URL, description: str, last_build_date: str, logo: URL | None, language: str | None, items: List[RSSItem]):
        self._title = title
        self._link = link.url
        self._description = description
        self._last_build_date = last_build_date
        self._logo = logo.url if logo else None
        self._language = language
        self._items = items

    @property
    def title(self) -> str:
        return self._title
    
    @property
    def link(self) -> str | None:
        return self._link

    @property
    def description(self) -> str:
        return self._description

    @property
    def last_build_date(self) -> str:
        return self._last_build_date

    @property
    def logo(self) -> str | None:
        return self._logo

    @property
    def language(self) -> str | None:
        return self._language

    @property
    def items(self) -> List[RSSItem]:
        return self._items