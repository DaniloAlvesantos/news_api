from dataclasses import dataclass
from datetime import datetime

from ..domains.URL import URL


@dataclass(frozen=True)
class RSSItem:
    title: str
    link: URL
    guid: str | None
    pubDate: str
    published_at: datetime
    description: str
    content: str
    url_hash: str