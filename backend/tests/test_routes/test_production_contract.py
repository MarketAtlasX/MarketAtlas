from datetime import datetime

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.models.chat import Conversation
from app.models.market_price import MarketPrice
from app.models.user import User
from app.production import app
from app.schemas.live_event import LiveEventCreate
from app.services.auth_service import create_access_token
from app.services.live_event_service import LiveEventService

pytestmark = pytest.mark.asyncio


async def test_chat_ownership(client, db_session, monkeypatch):
    monkeypatch.setattr(
        "app.services.chat_history.ExecutorSessionLocal",
        async_sessionmaker(db_session.bind, expire_on_commit=False),
    )
    owner, other = [
        User(email=f"{name}@example.org", hashed_password="unused", display_name=name)
        for name in ("owner", "other")
    ]
    db_session.add_all([owner, other])
    await db_session.flush()
    conversation = Conversation(user_id=owner.id, title="Private question")
    db_session.add(conversation)
    await db_session.commit()

    url = "/api/v1/chat"
    assert (await client.get(f"{url}/history")).status_code == 401
    client.headers["Authorization"] = f"Bearer {create_access_token(owner.id)}"
    assert (await client.get(f"{url}/history")).json()[0]["id"] == conversation.id
    client.headers["Authorization"] = f"Bearer {create_access_token(other.id)}"
    assert (await client.get(f"{url}/history?user_id={owner.id}")).json() == []
    for resource in ("history", "memory"):
        assert (await client.get(f"{url}/{resource}/{conversation.id}")).status_code == 404
    payload = {"user_id": owner.id, "conversation_id": conversation.id, "query": "Continue"}
    assert (await client.post(url, json=payload)).status_code == 404


async def test_exact_event_and_sources(client, db_session):
    service = LiveEventService(db_session)
    source = "https://example.org/article"
    reports = []
    for day in (1, 2):
        reports.append(await service.create(LiveEventCreate(
            title=f"Taiwan report {day}", country_code="TW",
            event_date=f"2026-05-0{day}T00:00:00Z",
            source_urls=[{"url": source}], source="Test agency",
        )))
    url = "/api/v1/live-events/observation"
    response = await client.get(url, params={"query": "Taiwan", "eventId": reports[0].id})
    assert response.status_code == 200
    result = response.json()
    assert result["event"]["title"] == "Taiwan report 1"
    assert result["sources"][0]["url"] == source
    assert (await client.get(url, params={"query": "Taiwan", "eventId": "bad"})).status_code == 422


async def test_production_api_and_latest_prices(client, db_session, sample_entity):
    for day in (3, 1):
        db_session.add(MarketPrice(
            entity_id=sample_entity["id"], price_date=datetime(2026, 1, day),
            open_price=90, high_price=110, low_price=80, close_price=90 + day, volume=20,
        ))
    await db_session.commit()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://local") as public:
        response = await public.get("/api/market-prices")
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        items = response.json()["items"]
        assert len(items) == 1 and items[0]["close"] == 93 and items[0]["ticker"] == "AAPL"
        assert (await public.get("/api/v1/market-prices")).json() == response.json()
        assert (await public.post("/api/live-events", json={})).status_code == 403
        assert (await public.post("/api/v1/world-state/seed")).status_code == 403
        assert (await public.get("/api/unknown")).status_code == 404
        assert (await client.post("/api/v1/assistant/realtime-token")).status_code == 404


async def test_stream_serializes_date_and_releases_connection(db_session, monkeypatch):
    import json
    from unittest.mock import AsyncMock

    from app.routes.live_events import live_event_feed

    monkeypatch.setattr(
        "app.routes.live_events.AsyncSessionLocal",
        async_sessionmaker(db_session.bind, expire_on_commit=False),
    )
    await LiveEventService(db_session).create(LiveEventCreate(
        title="Shipping report", event_date="2026-06-01T16:00:00Z",
    ))
    stream = await live_event_feed(AsyncMock(is_disconnected=AsyncMock(return_value=False)))
    try:
        event = await anext(stream.body_iterator)
        assert json.loads(event.removeprefix("data: "))["title"] == "Shipping report"
        assert await anext(stream.body_iterator) == ": keep-alive\n\n"
    finally:
        await stream.body_iterator.aclose()


async def test_market_brief_handles_partial_results(client, monkeypatch):
    from unittest.mock import AsyncMock

    from app.chatbot.api.routes import _financial_service
    from app.services.financial_data_service import quote_freshness

    for method, data in {
        "get_stock_quote": {"price": 11},
        "get_market_news": [],
        "get_price_history": [{"close": 11}, {"close": 12}],
    }.items():
        monkeypatch.setattr(_financial_service, method, AsyncMock(return_value=data))
    monkeypatch.setattr(_financial_service, "get_company_profile", AsyncMock(side_effect=TimeoutError))
    base = "/api/v1/chat/intelligence"
    response = await client.get(f"{base}/market?ticker=EWQ&days=1")
    assert response.json()["data"] == {"quote": {"price": 11}, "price_history": [{"close": 11}]}
    country = await client.get(f"{base}/country?country=France")
    assert country.json()["market_data"] == [{"ticker": "EWQ", "quote": {"price": 11}}]
    assert quote_freshness("2020-01-01T10:00:00Z") == "stale"
    assert quote_freshness(None) == "unknown"


async def test_article_mention_is_context_only(client, db_session, sample_entity, monkeypatch):
    from unittest.mock import AsyncMock

    from app.models.event import Event
    from app.models.event_entity import EventEntity

    url = "https://example.org/technology"
    report = Event(title="Apple Inc update", description="Apple Inc", event_type="other", source_url=url,
                   event_date=datetime(2026, 5, 1), severity="medium", status="reported")
    db_session.add(report)
    await db_session.flush()
    db_session.add(EventEntity(event_id=report.id, entity_id=sample_entity["id"]))
    event = await LiveEventService(db_session).create(LiveEventCreate(
        title=report.title, source_urls=[{"url": url}],
    ))
    monkeypatch.setattr("app.routes.live_events.get_stock_quote", AsyncMock(return_value=None))
    response = await client.get("/api/v1/live-events/observation", params={"eventId": event.id})
    data = response.json()
    assert data["entities"] == ["Apple Inc"]
    assert data["market_observations"][0]["symbol"] == "AAPL"
    assert data["market_observations"][0]["status"] == "unavailable"
    assert data["impacts"] == data["assets"] == data["causal_chain"] == []


async def test_publisher_headlines_validate_origin_and_date():
    from app.services.event_ingestion_service import _classify_event, _parse_date
    from app.services.official_feeds import parse_headlines

    feed = b"""<rss><channel>
    <item><link>https://news.un.org/en/story/1</link><title>New trade talks</title>
    <pubDate>Wed, 30 Dec 2026 07:00:00 -0500</pubDate></item>
    <item><link>https://example.org/story/2</link><title>Unrelated domain</title>
    <pubDate>Wed, 30 Dec 2026 07:00:00 -0500</pubDate></item>
    </channel></rss>"""
    headlines = parse_headlines("UN News", feed)
    assert len(headlines) == 1
    assert headlines[0]["seendate"] == "2026-12-30T12:00:00Z"
    assert _parse_date("20261230T120000Z") == datetime(2026, 12, 30, 12)
    assert _classify_event("Federal Reserve Board releases banking report", "") != "sanction"
