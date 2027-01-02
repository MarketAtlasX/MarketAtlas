import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi.responses import StreamingResponse

from app.core.enums import LiveEventStatus
from app.database import AsyncSessionLocal, get_db
from app.models.entity import Entity
from app.models.event import Event
from app.models.event_entity import EventEntity
from app.models.user import User
from app.repositories.event import EventRepository
from app.schemas.live_event import (
    EventImpactCreate,
    EventNewsArticleCreate,
    LiveEventCreate,
    LiveEventFullRead,
    LiveEventRead,
    LiveEventStats,
    LiveEventTimelineItem,
    LiveEventUpdate,
    UserEventFilterCreate,
)
from app.schemas.observation import EvidenceObservation, ObservationProvenance, ObservationSource
from app.schemas.pagination import PaginatedResponse
from app.services.headline_evidence import country_for, analyze, reported_link
from app.services.auth_service import get_current_user
from app.services.financial_data_service import quote_freshness, get_stock_quote
from app.services.live_event_service import LiveEventService, get_live_event_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/live-events", tags=["live-events"])


@router.get("/alerts")
async def list_alerts(
    current_user: User = Depends(get_current_user),
    service: LiveEventService = Depends(get_live_event_service),
):
    alerts = await service.get_all_alerts(current_user.id)
    return {"items": alerts, "total": len(alerts)}


@router.get("/alerts/unread-count")
async def alert_unread_count(
    current_user: User = Depends(get_current_user),
    service: LiveEventService = Depends(get_live_event_service),
):
    count = await service.alert_unread_count(current_user.id)
    return {"count": count}


@router.post("/alerts/{alert_id}/read", status_code=204)
async def mark_alert_read(
    alert_id: str = Path(...),
    current_user: User = Depends(get_current_user),
    service: LiveEventService = Depends(get_live_event_service),
):
    await service.mark_alert_read(alert_id, current_user.id)


@router.post("/alerts/read-all", status_code=204)
async def mark_all_alerts_read(
    current_user: User = Depends(get_current_user),
    service: LiveEventService = Depends(get_live_event_service),
):
    await service.mark_all_alerts_read(current_user.id)


@router.get("/filters")
async def list_filters(
    current_user: User = Depends(get_current_user),
    service: LiveEventService = Depends(get_live_event_service),
):
    filters = await service.get_filters(current_user.id)
    return {"items": filters, "total": len(filters)}


@router.post("/filters", status_code=201)
async def create_filter(
    filter_in: UserEventFilterCreate,
    current_user: User = Depends(get_current_user),
    service: LiveEventService = Depends(get_live_event_service),
):
    return await service.create_filter(
        user_id=current_user.id,
        name=filter_in.name,
        filter_config=filter_in.filter_config,
        is_default=filter_in.is_default,
    )


@router.post("", response_model=LiveEventRead, status_code=201)
async def create_live_event(
    event_in: LiveEventCreate,
    current_user: User = Depends(get_current_user),
    service: LiveEventService = Depends(get_live_event_service),
):
    return await service.create(event_in)


@router.get("", response_model=PaginatedResponse)
async def list_live_events(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    event_type: Optional[str] = Query(None, alias="type"),
    sub_type: Optional[str] = Query(None, alias="subType"),
    status: Optional[str] = Query(None),
    severity_min: Optional[float] = Query(None, alias="severityMin", ge=0, le=10),
    severity_max: Optional[float] = Query(None, alias="severityMax", ge=0, le=10),
    country_code: Optional[str] = Query(None, alias="countryCode", max_length=2),
    region: Optional[str] = Query(None),
    source: Optional[str] = Query(None),
    keyword: Optional[str] = Query(None),
    sector: Optional[str] = Query(None),
    sort_by: str = Query("event_date", alias="sortBy"),
    sort_desc: bool = Query(True, alias="sortDesc"),
    service: LiveEventService = Depends(get_live_event_service),
):
    page = await service.search(
        skip=skip, limit=limit,
        event_type=event_type, sub_type=sub_type,
        status=status, severity_min=severity_min,
        severity_max=severity_max, country_code=country_code,
        region=region, source=source, keyword=keyword,
        sector=sector, sort_by=sort_by, sort_desc=sort_desc,
    )
    return page.to_dict(LiveEventRead)


@router.get("/stats", response_model=LiveEventStats)
async def live_event_stats(
    service: LiveEventService = Depends(get_live_event_service),
):
    return await service.get_stats()


@router.get("/timeline", response_model=list[LiveEventTimelineItem])
async def live_event_timeline(
    hours: int = Query(24, ge=1, le=168),
    service: LiveEventService = Depends(get_live_event_service),
):
    return await service.get_timeline(hours=hours)


@router.get("/observation", response_model=EvidenceObservation)
async def live_event_observation(
    event_id: Optional[UUID] = Query(None, alias="eventId"),
    query: Optional[str] = Query(None, min_length=1, max_length=200),
    country_code: Optional[str] = Query(None, alias="countryCode", max_length=2),
    ticker: Optional[str] = Query(None, max_length=20),
    db: AsyncSession = Depends(get_db),
    service: LiveEventService = Depends(get_live_event_service),
):
    """Return an evidence bundle for Atlas intelligence tools.

    This endpoint composes persisted provider-backed event, impact, and source
    article records. It intentionally returns an unavailable envelope when the
    database has no matching evidence instead of inventing an observation.
    """
    place = country_for(query) if query and not ticker and not country_code else None
    page = None if event_id else await service.search(
        skip=0,
        limit=10,
        country_code=country_code or place,
        keyword=None if place else query or ticker,
        sort_by="event_date",
        sort_desc=True,
    )
    observation_query = query or ticker or country_code
    if page is not None and not page.items:
        raw_events = await EventRepository(db).search_by_keyword(observation_query, limit=1) if observation_query and not country_code and not place else []
        if raw_events:
            raw_event = raw_events[0]
            source = ObservationSource(
                reference=f"event:{raw_event.id}",
                url=raw_event.source_url,
                title=raw_event.title,
                provider=raw_event.source,
                published_at=raw_event.event_date.isoformat(),
                fetched_at=raw_event.updated_at.isoformat(),
            )
            market_observations = []
            if ticker:
                quote = await get_stock_quote(ticker.upper())
                market_observations.append({
                    "status": "provider-backed" if quote else "unavailable",
                    "symbol": ticker.upper(),
                    "price": quote.get("price") if quote else None,
                    "change": quote.get("change") if quote else None,
                    "change_percent": quote.get("change_percent") if quote else None,
                    "currency": quote.get("currency") if quote else None,
                    "timestamp": quote.get("observed_at") if quote else None,
                    "provider": quote.get("source") if quote else None,
                    "freshness": quote_freshness(quote.get("observed_at") if quote else None),
                })
            return EvidenceObservation(
                status="stale",
                query=observation_query,
                freshness="stale",
                event={
                    "id": raw_event.id,
                    "title": raw_event.title,
                    "description": raw_event.description,
                    "event_type": raw_event.event_type,
                    "severity": raw_event.severity,
                    "status": raw_event.status,
                    "event_date": raw_event.event_date.isoformat(),
                },
                entities=[entity.name for entity in raw_event.entities],
                assets=[ticker.upper()] if ticker else [],
                sources=[source],
                market_observations=market_observations,
                provenance=ObservationProvenance(
                    provider=raw_event.source,
                    observed_at=raw_event.event_date.isoformat(),
                    references=[source.reference or f"event:{raw_event.id}"],
                ),
                uncertainty=["This observation came from the normalized event store and may be stale."],
                provider_status={
                    "events": "stale",
                    "sources": "live" if raw_event.source_url else "unavailable",
                    "market_data": "live" if market_observations and market_observations[0]["status"] == "provider-backed" else "unavailable",
                    "causal_graph": "unavailable",
                },
                limitations=["No live-event impact or causal records matched this request."],
            )
        return EvidenceObservation(
            status="unavailable",
            query=observation_query,
            provider_status={"events": "unavailable", "market_data": "unavailable", "causal_graph": "unavailable"},
            uncertainty=["No persisted provider-backed event matched the request."],
            limitations=["No persisted provider-backed event matched the request."],
        )

    event = await service.get(str(event_id) if event_id else page.items[0].id)
    impacts = await service.get_impacts(event.id)
    articles = await service.get_news(event.id)
    causal_edges = []
    geography = event.region or event.country_code
    for impact in impacts:
        if geography:
            causal_edges.append({
                "source": event.title,
                "source_type": "event",
                "target": geography,
                "target_type": "geography",
                "confidence": impact.confidence,
                "evidence_ref": str(impact.id),
            })
        causal_edges.append({
            "source": geography or event.title,
            "source_type": "geography" if geography else "event",
            "target": impact.entity_name,
            "target_type": impact.entity_type,
            "confidence": impact.confidence,
            "evidence_ref": str(impact.id),
        })
        for asset in impact.affected_assets:
            causal_edges.append({
                "source": impact.entity_name,
                "source_type": impact.entity_type,
                "target": asset.ticker or asset.name,
                "target_type": asset.asset_type,
                "confidence": impact.confidence,
                "evidence_ref": str(impact.id),
            })
    reported_at = event.event_date or event.first_seen_at
    recent = reported_at >= datetime.utcnow() - timedelta(minutes=30)
    status = "live" if recent and event.status in {"breaking", "confirmed", "developing"} else "stale"
    event_payload = LiveEventFullRead.model_validate(event).model_dump(mode="json")
    if (event.extra_meta or {}).get("raw_event_id") and event.severity == 5:
        event_payload["severity"] = None
    analysis = (event.extra_meta or {}).get("analysis")
    first_link = (event.source_urls or [{}])[0]
    primary = (first_link.get("url") if isinstance(first_link, dict) else first_link) or ""
    if not analysis and (event.extra_meta or {}).get("raw_event_id"):
        analysis = analyze(event.title, event.source, primary or "", event.event_date,
                           [event.country_code] if event.country_code else [])
    confidence = analysis["coverage"] if analysis else event.confidence
    if analysis:
        event_payload["confidence"] = confidence
        event_payload["analysis"] = analysis
        claim = reported_link(event.title, event.source, primary)
        if claim:
            causal_edges.append(claim)
        for channel in analysis["channels"]:
            causal_edges.append({
                "source": channel["subject"], "source_type": "entity",
                "target": channel["mechanism"], "target_type": "entity",
                "kind": "hypothesis", "evidence_ref": f'{event.source} · “{channel["trigger"]}”',
                "source_url": primary,
            })
    impact_payloads = [
            {
                "entity_id": impact.entity_id,
                "entity_name": impact.entity_name,
                "entity_type": impact.entity_type,
                "impact_direction": impact.impact_direction,
                "impact_score": impact.impact_score,
                "confidence": impact.confidence,
                "impact_type": impact.impact_type,
                "analysis_summary": impact.analysis_summary,
                "reasoning_factors": impact.reasoning_factors,
                "generated_by": impact.generated_by,
                "id": impact.id,
                "event_id": impact.event_id,
                "created_at": impact.created_at.isoformat(),
                "affected_assets": [
                    {
                        "id": asset.id,
                        "impact_id": asset.impact_id,
                        "asset_type": asset.asset_type,
                        "ticker": asset.ticker,
                        "name": asset.name,
                        "estimated_move": asset.estimated_move,
                        "volatility_impact": asset.volatility_impact,
                        "time_horizon": asset.time_horizon,
                        "current_price": asset.current_price,
                        "price_direction": asset.price_direction,
                    }
                    for asset in impact.affected_assets
                ],
            }
            for impact in impacts
        ]
    sources = [
        ObservationSource(
            reference=str(article.id),
            url=article.url,
            title=article.title,
            provider=article.source,
            published_at=article.published_at.isoformat() if article.published_at else None,
            fetched_at=article.fetched_at.isoformat(),
            relevance=article.relevance_score,
        )
        for article in articles
    ]
    assets = sorted({
        asset.ticker or asset.name
        for impact in impacts
        for asset in impact.affected_assets
    })
    known_urls = {source.url for source in sources}
    for link in event.source_urls or []:
        url = link.get("url") if isinstance(link, dict) else link
        if not isinstance(url, str) or not url.startswith(("https://", "http://")) or url in known_urls:
            continue
        known_urls.add(url)
        sources.append(ObservationSource(
            reference=f"event:{event.id}:source:{len(sources)}",
            url=url, title=event.title, provider=event.source, published_at=reported_at.isoformat(),
            fetched_at=event.first_seen_at.isoformat(),
        ))
    for related in (analysis or {}).get("related", []):
        sources.append(ObservationSource(
            reference=f"related:{related['domain']}", url=related["url"], title=related["title"],
            provider=related["domain"], published_at=related["seendate"],
        ))
    assets.extend(symbol for symbol in (analysis or {}).get("companies", []) if symbol not in assets)
    mentions = []
    if known_urls:
        result = await db.execute(
            select(Entity.name, Entity.ticker_symbols)
            .join(EventEntity, EventEntity.entity_id == Entity.id)
            .join(Event, Event.id == EventEntity.event_id)
            .where(Event.source_url.in_(known_urls))
            .distinct().order_by(Entity.name).limit(12)
        )
        mentions = result.all()
    context_symbols = {
        token.strip().upper() for mention in mentions
        for token in (mention.ticker_symbols or "").split(",") if token.strip()
    }
    if ticker and ticker.upper() not in assets:
        assets.append(ticker.upper())
    market_observations = []
    symbols = [asset for asset in assets if asset.isupper() and len(asset) <= 20][:12]
    symbols.extend(sorted(context_symbols.difference(symbols))[:12 - len(symbols)])
    quotes = await asyncio.gather(*(get_stock_quote(symbol) for symbol in symbols), return_exceptions=True)
    for asset, quote in zip(symbols, quotes):
        if isinstance(quote, BaseException):
            quote = None
        if quote:
            market_observations.append({
                "status": "provider-backed",
                "symbol": quote.get("symbol", asset),
                "price": quote.get("price"),
                "change": quote.get("change"),
                "change_percent": quote.get("change_percent"),
                "currency": quote.get("currency"),
                "timestamp": quote.get("observed_at"),
                "provider": quote.get("source"),
                "freshness": quote_freshness(quote.get("observed_at")),
            })
        else:
            market_observations.append({
                "status": "unavailable",
                "symbol": asset,
                "freshness": "unknown",
            })
    countries = [value for value in (event.country_code, event.region) if value]
    entities = sorted({impact.entity_name for impact in impacts} | {mention.name for mention in mentions})
    uncertainty = ["Impact relationships are analytical interpretations and may be incomplete."]
    if mentions:
        uncertainty.append("Related symbols come from article mentions or country benchmarks. A mention alone does not establish a price impact.")
    if analysis:
        countries = list(dict.fromkeys(countries + analysis["country_codes"]))
        uncertainty.append("Confidence measures evidence coverage (six checks). Similar headlines are not independent verification. Market effects are hypotheses.")
    if confidence is None:
        uncertainty.append("Event confidence was not provided by the source.")
    return EvidenceObservation(
        status=status,
        query=observation_query,
        freshness="current" if status == "live" else "stale",
        event=event_payload,
        entities=entities,
        countries=countries,
        assets=assets,
        impacts=impact_payloads,
        sources=sources,
        market_observations=market_observations,
        causal_chain=causal_edges,
        provenance=ObservationProvenance(
            provider=event.source,
            observed_at=reported_at.isoformat(),
            confidence=confidence,
            references=[str(event.id), *(source.reference for source in sources if source.reference)],
        ),
        confidence=confidence,
        uncertainty=uncertainty,
        provider_status={
            "events": status,
            "sources": "live" if sources else "unavailable",
            "market_data": "live" if any(item["status"] == "provider-backed" for item in market_observations) else "unavailable",
            "causal_graph": "live" if impacts else "degraded",
        },
        limitations=uncertainty,
    )


@router.get("/feed")
async def live_event_feed(request: Request):
    """Release the database connection between each batch of SSE messages."""
    async def event_generator():
        previous = set()
        while not await request.is_disconnected():
            try:
                async with AsyncSessionLocal() as session:
                    page = await LiveEventService(session).search(
                        skip=0, limit=20, sort_by="first_seen_at", sort_desc=True,
                    )
                    items = [LiveEventRead.model_validate(e) for e in page.items]
                for item in items:
                    if item.id not in previous:
                        yield f"data: {item.model_dump_json()}\n\n"
                previous = {item.id for item in items}
                yield ": keep-alive\n\n"
                await asyncio.sleep(10)
            except Exception:
                logger.exception("SSE poll failed")
                yield ": retrying\n\n"
                await asyncio.sleep(5)

    return StreamingResponse(
        event_generator(), media_type="text/event-stream",
        headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
    )


@router.get("/{event_id}", response_model=LiveEventFullRead)
async def get_live_event(
    event_id: str = Path(...),
    service: LiveEventService = Depends(get_live_event_service),
):
    return await service.get(event_id)


@router.put("/{event_id}", response_model=LiveEventRead)
async def update_live_event(
    event_id: str = Path(...),
    event_in: LiveEventUpdate = ...,
    current_user: User = Depends(get_current_user),
    service: LiveEventService = Depends(get_live_event_service),
):
    return await service.update(event_id, event_in)


@router.patch("/{event_id}/status", response_model=LiveEventRead)
async def change_live_event_status(
    event_id: str = Path(...),
    status: LiveEventStatus = ...,
    current_user: User = Depends(get_current_user),
    service: LiveEventService = Depends(get_live_event_service),
):
    return await service.change_status(event_id, status)


@router.delete("/{event_id}", status_code=204)
async def delete_live_event(
    event_id: str = Path(...),
    current_user: User = Depends(get_current_user),
    service: LiveEventService = Depends(get_live_event_service),
):
    await service.delete(event_id)


@router.post("/{event_id}/analyze", response_model=LiveEventFullRead)
async def analyze_live_event(
    event_id: str = Path(...),
    current_user: User = Depends(get_current_user),
    service: LiveEventService = Depends(get_live_event_service),
):
    event = await service.get(event_id)
    return event


@router.get("/{event_id}/impacts")
async def get_event_impacts(
    event_id: str = Path(...),
    service: LiveEventService = Depends(get_live_event_service),
):
    impacts = await service.get_impacts(event_id)
    return {"items": impacts, "total": len(impacts)}


@router.post("/{event_id}/impacts", status_code=201)
async def add_event_impact(
    event_id: str = Path(...),
    impact_in: EventImpactCreate = ...,
    current_user: User = Depends(get_current_user),
    service: LiveEventService = Depends(get_live_event_service),
):
    return await service.add_impact(event_id, impact_in)


@router.get("/{event_id}/news")
async def get_event_news(
    event_id: str = Path(...),
    service: LiveEventService = Depends(get_live_event_service),
):
    articles = await service.get_news(event_id)
    return {"items": articles, "total": len(articles)}


@router.post("/{event_id}/news", status_code=201)
async def add_event_news(
    event_id: str = Path(...),
    news_in: EventNewsArticleCreate = ...,
    current_user: User = Depends(get_current_user),
    service: LiveEventService = Depends(get_live_event_service),
):
    return await service.add_news_article(event_id, news_in)
