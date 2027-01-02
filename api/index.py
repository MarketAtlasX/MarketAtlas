"""Hosted API. The outer app owns lifespan so no daemon workers are launched."""
import asyncio
import json
import logging
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import parse_qs

from fastapi import FastAPI
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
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
            feeds, gdelt = await asyncio.gather(
                stream._poll_official_feeds(), asyncio.wait_for(stream.poll_once(), timeout=12),
                return_exceptions=True,
            )
            if isinstance(feeds, BaseException):
                raise feeds
            feeds["GDELT"] = ({"status": "failed"} if isinstance(gdelt, BaseException)
                              else {"status": "checked", "inserted": gdelt})
        async with AsyncSessionLocal() as db:
            await db.execute(text("""
                UPDATE refresh_state SET details=jsonb_build_object(
                    'checked_at',now(),'providers',CAST(:providers AS jsonb)
                ) WHERE name='feeds'
            """), {"providers": json.dumps(feeds)})
            await db.commit()
            await evaluate_all_users_alerts(db)
        return feeds


async def handle(scope, receive, send):
    path = scope["path"]
    if path in ("/api/index", "/api/index/"):
        route = parse_qs(scope["query_string"].decode()).get("_route", [""])[0]
        path = "/health" if route == "health" else "/api/" + route
    if path == "/api/refresh/status" and scope["method"] == "GET":
        async with AsyncSessionLocal() as db:
            state = await db.scalar(text("""
                SELECT details || jsonb_build_object(
                    'last_attempt',last_run, 'overdue', last_run < now()-interval '35 minutes'
                    OR (details->>'checked_at')::timestamptz < now()-interval '35 minutes',
                    'latest_publication_utc',(SELECT max(event_date) FROM live_events)
                ) FROM refresh_state WHERE name='feeds'
            """))
        return await JSONResponse(state or {"providers": {}, "overdue": True},
                                  headers={"Cache-Control": "no-store"})(scope, receive, send)
    if path == "/api/refresh":
        secret = os.getenv("REFRESH_SECRET")
        auth = Headers(scope=scope).get("authorization", "")
        if scope["method"] != "POST" or not secret or not secrets.compare_digest(
            auth.encode(), f"Bearer {secret}".encode()
        ):
            return await JSONResponse({"detail": "Forbidden"}, 403)(scope, receive, send)
        feeds = await asyncio.wait_for(refresh(), timeout=45)
        if feeds is None:
            return await JSONResponse({"skipped": "recent refresh"})(scope, receive, send)
        ok = any((item.get("received", 0) > item.get("errors", 0)) or item.get("inserted")
                 for item in feeds.values())
        return await JSONResponse({"ok": ok, "providers": feeds}, 200 if ok else 503)(scope, receive, send)
    await serve({**scope, "path": path}, receive, send)
    if not os.getenv("REFRESH_SECRET") and scope["method"] == "GET" and path.rstrip("/") in ("/api/live-events", "/api/v1/live-events"):
        try:
            await asyncio.wait_for(refresh(), timeout=40)
        except Exception:
            logging.exception("Scheduled feed refresh failed")


app.mount("/", handle)
