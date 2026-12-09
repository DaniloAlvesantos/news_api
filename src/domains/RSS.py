from .URL import URL
from typing import List
from ..DTOs.RSSItem import RSSItem

class RSS:
    def __init__(self, title: str, link: URL, description: str, last_build_date: str, logo: URL | None, language: str | None, items: List[RSSItem]):
        self._title = title
        self._link = link.url
        self._description = description
        self._last_build_date = last_build_date
        self._logo = logo.url
        self._language = language
        self._items = items

    @property.getter
    def title(self) -> str:
        return self._title
    
    @property.getter
    def link(self) -> str:
        return self._link

    @property.getter
    def description(self) -> str:
        return self._description

    @property.getter
    def last_build_date(self) -> str:
        return self._last_build_date

    @property.getter
    def logo(self) -> str:
        return self._logo

    @property.getter
    def language(self) -> str:
        return self._language

    @property.getter
    def items(self) -> List[RSSItem]:
        return self._items
    
    