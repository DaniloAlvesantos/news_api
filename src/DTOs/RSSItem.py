from dataclasses import dataclass
from ..domains.URL import URL


@dataclass(frozen=True)
class RSSItem():
    title: str
    link: URL
    guid: URL | str
    pubDate: str
    description: str
    content: str