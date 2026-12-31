"""Hosted API. The outer app owns lifespan so no daemon workers are launched."""
import asyncio
import logging
import sys
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import FastAPI
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT)]

from app.database import AsyncSessionLocal
from app.production import app as serve
from app.services.event_broadcaster import get_broadcaster
from app.services.gdelt_stream_service import GDELTStreamService
from app.services.watchlist_alert_scheduler import evaluate_all_users_alerts

app = FastAPI(openapi_url=None)


async def refresh():
    # Claim one refresh across all function instances, then release the pool slot.
    async with AsyncSessionLocal() as db:
        claimed = await db.scalar(text("""
            INSERT INTO refresh_state(name,last_run) VALUES ('feeds',now())
            ON CONFLICT(name) DO UPDATE SET last_run=now()
            WHERE refresh_state.last_run < now()-interval '10 minutes'
            RETURNING name
        """))
        await db.commit()
    if claimed:
        stream = GDELTStreamService(get_broadcaster())
        async with stream._http:
            await stream._load_existing_urls()
            await stream._poll_official_feeds()
            try:
                await asyncio.wait_for(stream.poll_once(), timeout=12)
            except Exception:
                logging.warning("GDELT refresh unavailable")
        async with AsyncSessionLocal() as db:
            await evaluate_all_users_alerts(db)


async def handle(scope, receive, send):
    path = scope["path"]
    if path in ("/api/index", "/api/index/"):
        route = parse_qs(scope["query_string"].decode()).get("_route", [""])[0]
        path = "/health" if route == "health" else "/api/" + route
    await serve({**scope, "path": path}, receive, send)
    if scope["method"] == "GET" and path.rstrip("/") in ("/api/live-events", "/api/v1/live-events"):
        try:
            await asyncio.wait_for(refresh(), timeout=40)
        except Exception:
            logging.exception("Scheduled feed refresh failed")


app.mount("/", handle)
