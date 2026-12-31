from datetime import timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit

import httpx
from defusedxml.ElementTree import fromstring

FEEDS = {
    "UN News": "https://news.un.org/feed/subscribe/en/news/all/rss.xml",
    "Federal Reserve": "https://www.federalreserve.gov/feeds/press_all.xml",
}


def parse_headlines(source: str, document: bytes) -> list[dict[str, str]]:
    """Keep only headline metadata and links to the originating publisher."""
    host = urlsplit(FEEDS[source]).hostname
    articles = []
    for item in fromstring(document).findall("./channel/item")[:10]:
        title = " ".join((item.findtext("title") or "").split())
        url = (item.findtext("link") or "").strip()
        try:
            link = urlsplit(url)
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (ValueError, TypeError, OverflowError):
            continue
        if not title or link.scheme != "https" or link.netloc != host or not published.tzinfo:
            continue
        articles.append({
            "title": title, "url": url, "domain": source, "feed": source,
            "seendate": published.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        })
    return articles


async def fetch_headlines(client: httpx.AsyncClient, source: str) -> list[dict[str, str]]:
    async with client.stream("GET", FEEDS[source], timeout=8) as response:
        response.raise_for_status()
        body = bytearray()
        async for chunk in response.aiter_bytes():
            body.extend(chunk)
            if len(body) > 1_000_000:
                raise ValueError("Feed too large")
        return parse_headlines(source, bytes(body))
