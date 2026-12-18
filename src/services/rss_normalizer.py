from __future__ import annotations

import calendar
import hashlib
import html
import re
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import feedparser as fp

from ..domains.RSS import RSS
from ..domains.URL import URL
from ..DTOs.RSSItem import RSSItem

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_WHITESPACE_RE = re.compile(r"\s+")
_TRACKING_PARAM_PREFIXES = ("utm_",)
_TRACKING_PARAM_NAMES = frozenset({"fbclid", "gclid", "mc_cid", "mc_eid"})


def strip_html(raw_text: str | None) -> str:
    if not raw_text:
        return ""
    unescaped = html.unescape(raw_text)
    without_tags = _HTML_TAG_RE.sub(" ", unescaped)
    return _WHITESPACE_RE.sub(" ", without_tags).strip()


def normalize_article_url(raw_url: str) -> str:
    parts = urlsplit(raw_url.strip())
    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    path = parts.path.rstrip("/") or "/"

    filtered_query = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=False)
        if not (
            k.lower().startswith(_TRACKING_PARAM_PREFIXES)
            or k.lower() in _TRACKING_PARAM_NAMES
        )
    ]
    query = urlencode(sorted(filtered_query))
    return urlunsplit((scheme, netloc, path, query, ""))


def compute_url_hash(raw_url: str) -> str:
    normalized = normalize_article_url(raw_url)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def parse_entry_datetime(entry: fp.FeedParserDict) -> datetime:
    parsed_struct = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed_struct is not None:
        try:
            timestamp = calendar.timegm(parsed_struct)
            return datetime.fromtimestamp(timestamp, tz=timezone.utc)
        except (TypeError, ValueError, OverflowError):
            pass
    return datetime.now(timezone.utc)


def _extract_content(entry: fp.FeedParserDict) -> str:
    content_list = entry.get("content")
    if isinstance(content_list, list) and content_list:
        first = content_list[0]
        if isinstance(first, dict) and first.get("value"):
            return strip_html(str(first["value"]))
    return strip_html(entry.get("summary") or entry.get("description") or "")


def normalize_feed(
    raw_feed: fp.FeedParserDict,
    fallback_source: str,
    fallback_url: str = "",
) -> RSS:
    feed_meta = raw_feed.get("feed") or {}

    title = strip_html(feed_meta.get("title")) or fallback_source
    channel_link_str = feed_meta.get("link") or fallback_url
    channel_link = URL(channel_link_str) if channel_link_str else URL("https://localhost")
    description = strip_html(feed_meta.get("subtitle") or feed_meta.get("description"))
    last_build_date = str(
        feed_meta.get("updated") or feed_meta.get("published") or ""
    )
    language = feed_meta.get("language")

    logo_url: URL | None = None
    image_meta = feed_meta.get("image")
    if isinstance(image_meta, dict) and image_meta.get("href"):
        candidate = URL(str(image_meta["href"]))
        if candidate.url:
            logo_url = candidate

    items: list[RSSItem] = []
    seen_hashes: set[str] = set()

    for entry in raw_feed.get("entries") or []:
        raw_link = str(entry.get("link") or "").strip()
        headline = strip_html(entry.get("title"))
        if not raw_link or not headline:
            continue

        validated_link = URL(raw_link)
        if not validated_link.url:
            continue

        url_hash = compute_url_hash(validated_link.url)
        if url_hash in seen_hashes:
            continue
        seen_hashes.add(url_hash)

        pub_date_str = str(entry.get("published") or entry.get("updated") or "")
        published_at = parse_entry_datetime(entry)
        guid = str(entry.get("id") or entry.get("guid") or "") or None
        summary = strip_html(entry.get("summary") or entry.get("description"))
        content = _extract_content(entry)

        items.append(
            RSSItem(
                title=headline,
                link=validated_link,
                guid=guid,
                pubDate=pub_date_str,
                published_at=published_at,
                description=summary,
                content=content,
                url_hash=url_hash,
            )
        )

    return RSS(
        title=title,
        link=channel_link,
        description=description,
        last_build_date=last_build_date,
        logo=logo_url,
        language=language,
        items=items,
    )
