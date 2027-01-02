"""Real-time geopolitical news streaming via GDELT DOC 2.0 API.

Polls the GDELT DOC API every 120 seconds for the latest articles, creates
Event records for new articles, and broadcasts them to WebSocket clients.
"""

import asyncio
import logging
from datetime import datetime
from typing import Any

import httpx

from app.config import settings
from app.services.headline_evidence import POINTS, analyze, related_reports
from app.core.enums import LiveEventStatus
from app.services.event_broadcaster import EventBroadcaster
from app.services.official_feeds import FEEDS, fetch_headlines
from app.services.event_ingestion_service import (
    _classify_event,
    _live_event_subtype,
    _live_event_type,
    _parse_date,
)

logger = logging.getLogger(__name__)

GDELT_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
GDELT_QUERY = "geopolitics"
POLL_INTERVAL = 120


class GDELTStreamService:
    """Polls GDELT every 120s, creates Event records, and broadcasts them."""

    def __init__(self, broadcaster: EventBroadcaster) -> None:
        self._broadcaster = broadcaster
        self._seen_urls: set[str] = set()
        # GDELT DOC responses are frequently slow (10-20s); a 15s cap caused
        # whole poll cycles to fail as ConnectTimeout. Allow headroom so a slow
        # response is not treated as an outage.
        self._http = httpx.AsyncClient(timeout=30)

    async def run(self) -> None:
        logger.info("Starting GDELT stream (poll every %ds)", POLL_INTERVAL)
        await self._load_existing_urls()

        async with self._http:
            next_rss = 0.0
            while True:
                now = asyncio.get_running_loop().time()
                if now >= next_rss:
                    await self._poll_official_feeds()
                    next_rss = now + 900
                try:
                    await self.poll_once()
                except httpx.HTTPError as exc:
                    logger.warning("GDELT is unavailable (%s)", type(exc).__name__)
                except Exception:
                    logger.exception("GDELT poll cycle failed")
                await asyncio.sleep(POLL_INTERVAL)

    async def _poll_official_feeds(self) -> dict:
        stats = {}
        sources = await asyncio.gather(
            *(fetch_headlines(self._http, name) for name in FEEDS), return_exceptions=True,
        )
        articles = []
        for name, result in zip(FEEDS, sources):
            if isinstance(result, BaseException):
                stats[name] = {"status": "failed"}
                logger.warning("%s feed unavailable (%s)", name, type(result).__name__)
            else:
                stats[name] = {"status": "ok" if result else "empty", "received": len(result),
                               "latest": max((a["seendate"] for a in result), default=None),
                               "inserted": 0, "errors": 0}
                articles.extend(result)
        for article in sorted(articles, key=lambda row: row["seendate"], reverse=True):
            try:
                article["related"] = related_reports(article, articles)
                if await self._process_article(article):
                    stats[article["domain"]]["inserted"] += 1
            except Exception:
                stats[article["domain"]]["errors"] += 1
                logger.exception("Failed to process headline from %s", article["domain"])
        return stats

    async def poll_once(self) -> int:
        """Run a single fetch-and-ingest cycle.

        Returns the number of new Event records created. Rate-limited
        internally (GDELT enforces ~1 request/5s), so callers should not
        run this concurrently.
        """
        created = 0
        articles = await self._fetch_recent()
        for article in articles:
            try:
                if await self._process_article(article) is not None:
                    created += 1
            except Exception:
                logger.exception("Failed to ingest a GDELT article")
        if created:
            logger.info("GDELT batch created %d new events", created)
        return created

    async def _load_existing_urls(self) -> None:
        from app.database import AsyncSessionLocal
        from app.models.event import Event
        from sqlalchemy import select

        try:
            async with AsyncSessionLocal() as db:
                urls = await db.scalars(select(Event.source_url).order_by(Event.id.desc()).limit(5000))
                self._seen_urls.update(url for url in urls if url)
            logger.info("Loaded %d existing event URLs for dedup", len(self._seen_urls))
        except Exception:
            logger.exception("Failed to load existing URLs")

    async def _fetch_recent(self) -> list[dict[str, Any]]:
        params = {
            "query": GDELT_QUERY,
            "mode": "artlist",
            "format": "json",
            "maxrecords": 15,
            "sort": "datedesc",
            "timespan": "1h",
        }
        for attempt in range(3):
            resp = await self._http.get(GDELT_URL, params=params)
            if resp.status_code == 429:
                wait = 2 ** (attempt + 3)
                logger.warning("GDELT rate limited, retrying in %ds", wait)
                await asyncio.sleep(wait)
                continue
            resp.raise_for_status()
            data = resp.json()
            return data.get("articles", [])
        return []

    async def _process_article(self, article: dict[str, Any]) -> dict[str, Any] | None:
        url = article.get("url", "")
        title = article.get("title", "")
        if not isinstance(url, str) or not url.startswith(("https://", "http://")) or not title:
            return None

        if url in self._seen_urls:
            return None
        event = await self._create_event(article)
        if len(self._seen_urls) >= 10000:
            self._seen_urls.clear()
        self._seen_urls.add(url)
        if event is None:
            return None

        await self._broadcaster.broadcast_event(event)
        return event

    async def _create_event(self, article: dict[str, Any]) -> dict[str, Any] | None:
        from app.database import AsyncSessionLocal
        from app.repositories.entity import EntityRepository
        from app.repositories.event import EventRepository
        from app.repositories.event_entity import EventEntityRepository
        from app.repositories.raw_event import RawEventRepository
        from app.schemas.live_event import LiveEventCreate
        from app.services.live_event_service import LiveEventService

        title = article.get("title", "")[:255]
        content = article.get("content") or article.get("title", "")
        source = (article.get("domain") or "gdelt")[:100] or "gdelt"
        source_url = article.get("url", "")

        seendate = article.get("seendate", "")
        event_date = _parse_date(seendate)
        if not event_date or event_date > datetime.utcnow():
            return None
        event_type = _classify_event(title, str(content))
        feed = article.get("feed") if article.get("feed") in FEEDS else "gdelt"
        if feed == "Federal Reserve":
            event_type = "economic_data" if "/monetary" in source_url else "regulatory"
            content = f"United States Federal Reserve. {title}"

        async with AsyncSessionLocal() as db:
            event_repo = EventRepository(db)
            entity_repo = EntityRepository(db)
            ee_repo = EventEntityRepository(db)
            raw_repo = RawEventRepository(db)

            existing = await event_repo.get_by_source_url(source_url)
            if existing is not None:
                return None

            raw_event = await raw_repo.create({
                "source": feed,
                "source_url": source_url,
                "title": title,
                "description": str(content)[:5000],
                "content": str(content),
                "raw_json": article,
            })
            await db.flush()

            event = await event_repo.create({
                "title": title,
                "description": str(content)[:5000],
                "event_type": event_type,
                "severity": "medium",
                "status": "reported",
                "event_date": event_date,
                "source": source,
                "source_url": source_url,
            })

            matched = await self._match_entities(title, str(content), entity_repo)
            for entity_id in matched:
                await ee_repo.create_link(event.id, entity_id)

            await db.flush()

            analysis = analyze(title, source, source_url, event_date if feed != "gdelt" else None,
                               ["US"] if feed == "Federal Reserve" else article.get("places", []),
                               article.get("related", []))
            codes = analysis["country_codes"]
            # A centroid is a country reference, never a precise incident location.
            geo = {"lat": None, "lng": None, "country_code": None, "region": None}
            if len(codes) == 1:
                _, lat, lng = POINTS[codes[0]]
                geo.update(lat=lat, lng=lng, country_code=codes[0])

            live_service = LiveEventService(db)
            await live_service.create(LiveEventCreate(
                title=title,
                description=str(content)[:5000],
                event_type=_live_event_type(event_type),
                sub_type=_live_event_subtype(event_type),
                severity=5.0,
                status=LiveEventStatus.BREAKING if feed == "gdelt" else LiveEventStatus.CONFIRMED,
                confidence=analysis["coverage"],
                source=source,
                source_urls=[{"url": source_url}],
                lat=geo["lat"],
                lng=geo["lng"],
                country_code=geo["country_code"],
                region=geo["region"],
                event_date=event_date,
                extra_meta={"analysis": analysis, "raw_event_id": raw_event.id, "provenance_status": "provider-backed"},
            ))

            if settings.enable_workers:
                for entity_id in matched:
                    self._dispatch_analysis(event.id, entity_id)

            raw_event.processed = True
            raw_event.processed_at = datetime.utcnow()
            await db.commit()

            return {
                "id": event.id,
                "title": event.title,
                "event_type": event.event_type,
                "severity": event.severity,
                "source": event.source,
                "source_url": event.source_url,
                "event_date": event.event_date.isoformat(),
            }

        return None

    async def _resolve_geo(
        self, db: Any, matched_ids: list[int]
    ) -> dict[str, Any]:
        """Only locate matched entities. A publication country is not an event location."""
        from sqlalchemy import select

        from app.models.entity import Entity as EntityModel

        if matched_ids:
            result = await db.execute(
                select(EntityModel).where(EntityModel.id.in_(matched_ids)).order_by(EntityModel.id)
            )
            entities = result.scalars().all()
            if len({entity.country_code for entity in entities}) == 1:
                for entity in entities:
                    if entity.latitude is not None and entity.longitude is not None:
                        return {
                            "lat": entity.latitude,
                            "lng": entity.longitude,
                            "country_code": entity.country_code,
                            "region": None,
                        }
        return {"lat": None, "lng": None, "country_code": None, "region": None}

    async def _match_entities(
        self, title: str, content: str, repo: "EntityRepository",  # noqa: F821
    ) -> list[int]:
        text = (title + " " + content).lower()
        return await repo.match_mentions(text)

    def _dispatch_analysis(self, event_id: int, entity_id: int) -> None:
        from app.workers.analysis_tasks import analyze_event_task
        analyze_event_task.delay(event_id=event_id, entity_ids=[entity_id])
