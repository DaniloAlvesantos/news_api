from datetime import timezone

import feedparser as fp

from src.services.rss_normalizer import (
    compute_url_hash,
    normalize_article_url,
    normalize_feed,
    strip_html,
)

SAMPLE_RSS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>NeoFeed Brasil</title>
    <link>https://neofeed.com.br</link>
    <description><![CDATA[<p>Notícias de &amp; negócios</p>]]></description>
    <language>pt-BR</language>
    <item>
      <title>Petrobras anuncia dividendos bilionários</title>
      <link>https://neofeed.com.br/negocios/petrobras-dividendos/?utm_source=rss&amp;utm_medium=feed</link>
      <guid>post-1</guid>
      <pubDate>Fri, 18 Dec 2026 14:00:00 +0000</pubDate>
      <description><![CDATA[<p>Conselho da <b>Petrobras</b> aprova proventos.</p>]]></description>
    </item>
    <item>
      <title>Petrobras anuncia dividendos bilionários (duplicado com utm diferente)</title>
      <link>https://NEOFEED.COM.BR/negocios/petrobras-dividendos?utm_campaign=twitter</link>
      <guid>post-1-dup</guid>
      <pubDate>Fri, 18 Dec 2026 14:05:00 +0000</pubDate>
      <description>Duplicado</description>
    </item>
    <item>
      <title>Item sem link válido</title>
      <link>not-a-valid-url</link>
      <description>Deve ser ignorado</description>
    </item>
    <item>
      <title>Vale expande produção de minério</title>
      <link>https://neofeed.com.br/negocios/vale-expande?id=42&amp;fbclid=abc</link>
      <guid>post-2</guid>
      <pubDate>Fri, 18 Dec 2026 13:00:00 +0000</pubDate>
      <description>Produção cresce no trimestre.</description>
    </item>
  </channel>
</rss>
"""


def test_strip_html():
    assert strip_html("<p>Olá <b>mercado</b> &amp; investidores!</p>") == (
        "Olá mercado & investidores!"
    )
    assert strip_html(None) == ""


def test_normalize_article_url_removes_tracking_and_normalizes_case():
    u1 = "https://NeoFeed.com.br/post/1/?utm_source=x&id=42&fbclid=123"
    u2 = "https://neofeed.com.br/post/1?id=42&utm_campaign=y"
    assert normalize_article_url(u1) == "https://neofeed.com.br/post/1?id=42"
    assert compute_url_hash(u1) == compute_url_hash(u2)


def test_normalize_feed_deduplicates_and_parses_utc_timestamps():
    raw = fp.parse(SAMPLE_RSS_XML)
    rss = normalize_feed(raw, fallback_source="Fallback")

    assert rss.title == "NeoFeed Brasil"
    assert rss.description == "Notícias de & negócios"
    assert rss.language == "pt-BR"
    # 4 entries in XML: 1 duplicate by canonical URL + 1 invalid URL => 2 valid unique items
    assert len(rss.items) == 2

    first, second = rss.items
    assert first.title == "Petrobras anuncia dividendos bilionários"
    assert first.description == "Conselho da Petrobras aprova proventos."
    assert first.published_at.tzinfo == timezone.utc
    assert first.published_at.hour == 14
    assert len(first.url_hash) == 64

    assert second.title == "Vale expande produção de minério"
    assert second.published_at.hour == 13
