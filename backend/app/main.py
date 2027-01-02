import asyncio
import logging
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path

# Ensure repo root and backend dir are in sys.path so pipelines, simulator, etc. can be imported
_backend_dir = Path(__file__).resolve().parent.parent
_repo_root = _backend_dir.parent
for _p in [str(_repo_root), str(_backend_dir)]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

from fastapi import APIRouter, FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.cache import cache
from app.chatbot.api.routes import chat_router
from app.chatbot.api.websocket import handle_websocket as chat_ws_handler
from app.chatbot.llm.provider import MockLLM, get_llm
from app.chatbot.pipeline_adapter import run_daily_pipeline
from app.config import settings
from app.database import AsyncSessionLocal, close_db
from app.middleware import MetricsMiddleware, RequestLoggingMiddleware
from app.middleware.ratelimit import RateLimitMiddleware
from app.routes import (
    analysis_router,
    analyze_router,
    assistant_router,
    backtest_router,
    country_router,
    dashboard_router,
    entity_router,
    event_router,
    globe_router,
    graph_engine_router,
    kg_router,
    live_event_router,
    market_data_router,
    market_price_router,
    memory_router,
    portfolio_router,
    prediction_router,
    profile_router,
    signal_router,
    simulation_ws_router,
    simulations_router,
    watchlist_router,
    world_state_router,
    ws_router,
)
from app.routes.auth import router as auth_router
from app.services.event_broadcaster import EventBroadcaster
from app.services.gdelt_stream_service import GDELTStreamService
from app.services.market_stream_service import MarketStreamService

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI lifespan context manager.

    Startup:
      - Connect Redis cache.
      - Start real-time market streaming via Yahoo Finance WebSocket.
      - Geopolitical events are fetched by Celery Beat every 15 min via KG agent.
    Shutdown:
      - Stop streaming services.
      - Close Redis and DB connections.
    """
    await cache.connect()

    broadcaster = EventBroadcaster()
    app.state.broadcaster = broadcaster
    from app.services.event_broadcaster import set_broadcaster
    set_broadcaster(broadcaster)

    stream_tasks = []

    async def _run_market_stream():
        try:
            market_stream = MarketStreamService(broadcaster)
            await market_stream.run()
        except Exception as exc:
            logger.warning("Market stream failed to start (non-fatal): %s", exc)

    if settings.enable_yfinance:
        stream_tasks.append(asyncio.create_task(_run_market_stream(), name="market-stream"))

    async def _run_gdelt_stream():
        try:
            gdelt_stream = GDELTStreamService(broadcaster)
            await gdelt_stream.run()
        except Exception as exc:
            logger.warning("GDELT stream failed to start (non-fatal): %s", exc)

    stream_tasks.append(asyncio.create_task(_run_gdelt_stream(), name="gdelt-stream"))

    llm = get_llm()
    llm_provider = type(llm).__name__
    is_mock = isinstance(llm, MockLLM)
    if is_mock:
        logger.warning(
            "⚠ No real LLM available! Chatbot will use MockLLM (keyword templates). "
            "Set GEMINI_API_KEY, OPENAI_API_KEY, or CLAUDE_API_KEY in .env, "
            "or ensure Ollama is running with 'ollama pull qwen2.5:7b && ollama run qwen2.5:7b'"
        )
    else:
        logger.info("LLM provider: %s", llm_provider)

    async def _daily_pipeline_worker():
        logger.info("Starting daily GDELT -> signals pipeline...")
        try:
            result = await asyncio.wait_for(run_daily_pipeline(), timeout=30.0)
            status = result.get("status", "unknown")
            logger.info("Daily pipeline: status=%s", status)
        except asyncio.TimeoutError:
            logger.warning("Daily pipeline timed out after 30s (non-fatal)")
        except Exception as exc:
            logger.warning("Daily pipeline failed (non-fatal): %s", exc)

    stream_tasks.append(asyncio.create_task(_daily_pipeline_worker(), name="daily-pipeline"))

    logger.info(
        "MarketAtlas v%s started (workers=%s, streaming=%d, llm=%s)",
        settings.api_version,
        "enabled" if settings.enable_workers else "disabled",
        len(stream_tasks),
        llm_provider,
    )
    yield

    for task in stream_tasks:
        task.cancel()
    await asyncio.gather(*stream_tasks, return_exceptions=True)

    await cache.close()
    await close_db()


app = FastAPI(
    title=settings.api_title,
    version=settings.api_version,
    debug=settings.api_debug,
    docs_url=None if settings.app_env == "production" else "/docs",
    redoc_url=None if settings.app_env == "production" else "/redoc",
    lifespan=lifespan,
)

# Register middleware (order matters: outermost first)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware, max_requests=200, window_seconds=60)
app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(MetricsMiddleware)

# API v1 group — all data routes under /api/v1 to match frontend proxy
api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(auth_router)
api_v1_router.include_router(event_router)
api_v1_router.include_router(entity_router)
api_v1_router.include_router(market_price_router)
api_v1_router.include_router(signal_router)
api_v1_router.include_router(prediction_router)
api_v1_router.include_router(analysis_router)   # ai_routes with /events prefix
api_v1_router.include_router(kg_router)          # kg_routes with /events prefix
api_v1_router.include_router(analyze_router)     # /analyze, /analyze/v2
api_v1_router.include_router(country_router)
api_v1_router.include_router(dashboard_router)
api_v1_router.include_router(globe_router)       # /relations/trade, /relations/military, /ports
api_v1_router.include_router(world_state_router)
api_v1_router.include_router(memory_router)
api_v1_router.include_router(graph_engine_router)
api_v1_router.include_router(live_event_router)
api_v1_router.include_router(backtest_router)
api_v1_router.include_router(portfolio_router)
# The watchlist intelligence router shares the /profile/watchlist prefix and
# MUST be registered before profile_router so its static sub-paths
# (/quotes, /alerts, /atlas-context) win over /watchlist/{watchlist_id}.
api_v1_router.include_router(watchlist_router)
api_v1_router.include_router(profile_router)
api_v1_router.include_router(simulations_router)
api_v1_router.include_router(market_data_router)
api_v1_router.include_router(assistant_router)
app.include_router(api_v1_router)

# Chat router already has /api/v1/chat prefix — include at root
app.include_router(chat_router)

# WebSocket stays at root
app.include_router(ws_router)
app.include_router(simulation_ws_router)


@app.websocket("/ws/chat")
async def chat_websocket(websocket: WebSocket):
    from app.services.socket_auth import authenticate_socket

    user_id = await authenticate_socket(websocket)
    if user_id is not None:
        await chat_ws_handler(websocket, user_id)


@app.get("/health")
@app.get("/api/v1/health")
async def health_check() -> dict:
    """Deep health check — verifies DB connectivity and service status."""
    db_ok = False
    scheduled = bool(os.getenv("REFRESH_SECRET"))
    refresh = "unknown"
    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
            db_ok = True
            if scheduled:
                details = await session.scalar(text("""
                    SELECT details FROM refresh_state WHERE name='feeds'
                    AND (details->>'checked_at')::timestamptz > now()-interval '35 minutes'
                """))
                providers = (details or {}).get("providers", {})
                working = sum(bool(p.get("received", 0) > p.get("errors", 0) or p.get("inserted"))
                              for p in providers.values())
                refresh = f"{working}/{len(providers)} feeds returned articles" if working else "overdue or unavailable"
    except Exception:
        pass

    try:
        redis_ok = cache._redis is not None and await cache._redis.ping()
    except Exception:
        redis_ok = False

    llm = get_llm()
    llm_provider = type(llm).__name__
    is_mock = isinstance(llm, MockLLM)

    return {
        "status": "healthy" if db_ok and (not scheduled or refresh.endswith("articles")) else "degraded",
        "service": "MarketAtlas",
        "version": settings.api_version,
        "checks": {
            "database": "ok" if db_ok else "down",
            **({
                "feed_refresh": refresh,
                "browser_ai": "optional on-device model",
                "browser_markets": "TradingView charts and personal Finnhub quotes",
            } if scheduled else {}),
            "redis": "ok" if redis_ok else "unavailable",
            "quotes": "configured" if settings.alpha_vantage_api_key or settings.enable_yfinance else "disabled",
            "workers": "enabled" if settings.enable_workers else "disabled",
            "llm": "⚠ MOCK — no real LLM configured" if is_mock else f"configured ({llm_provider})",
        },
    }
