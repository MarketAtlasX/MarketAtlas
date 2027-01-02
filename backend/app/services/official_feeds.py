from datetime import datetime, timezone
from html import unescape
import re

from app.services.headline_evidence import countries
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import httpx
from defusedxml.ElementTree import fromstring

FEEDS = {
    "France 24": "https://www.france24.com/en/rss",
    "France 24 Africa": "https://www.france24.com/en/africa/rss",
    "BBC World": "https://feeds.bbci.co.uk/news/world/rss.xml",
    "BBC Business": "https://feeds.bbci.co.uk/news/business/rss.xml",
    "Al Jazeera": "https://www.aljazeera.com/xml/rss/all.xml",
    "UN News": "https://news.un.org/feed/subscribe/en/news/all/rss.xml",
    "Federal Reserve": "https://www.federalreserve.gov/feeds/press_all.xml",
}


def parse_headlines(source: str, document: bytes) -> list[dict]:
    """Keep only headline metadata and links to the originating publisher."""
    host = urlsplit(FEEDS[source]).hostname
    hosts = {"www.bbc.co.uk", "www.bbc.com"} if host == "feeds.bbci.co.uk" else {host}
    articles = []
    for item in fromstring(document).findall("./channel/item")[:10]:
        title = " ".join((item.findtext("title") or "").split())
        url = (item.findtext("link") or "").strip()
        try:
            link = urlsplit(url)
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (ValueError, TypeError, OverflowError):
            continue
        if not title or link.scheme != "https" or link.netloc not in hosts or not published.tzinfo:
            continue
        if len(url) > 512 or published > datetime.now(timezone.utc) or "/sports/" in link.path:
            continue
        # Extract place names, discarding the publisher's summary.
        summary = re.sub("<[^>]+>", " ", unescape(item.findtext("description") or ""))[:800]
        articles.append({
            "places": countries(summary),
            "title": title, "url": url, "domain": source, "feed": source,
            "seendate": published.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
    return articles


async def fetch_headlines(client: httpx.AsyncClient, source: str) -> list[dict]:
    async with client.stream("GET", FEEDS[source], timeout=8) as response:
        response.raise_for_status()
        body = bytearray()
        async for chunk in response.aiter_bytes():
            body.extend(chunk)
            if len(body) > 1_000_000:
                raise ValueError("Feed too large")
        return parse_headlines(source, bytes(body))
