"""Real-time market data streaming via Yahoo Finance WebSocket.

Streams live prices for our tracked tickers and broadcasts them to
WebSocket clients. No DB storage — the Celery beat continues to persist
daily OHLCV candles for the analysis pipeline.
"""

import logging

import yfinance as yf

from app.services.event_broadcaster import EventBroadcaster

logger = logging.getLogger(__name__)

class MarketStreamService:
    """Maintains a persistent Yahoo Finance WebSocket and broadcasts ticks."""

    def __init__(self, broadcaster: EventBroadcaster) -> None:
        self._broadcaster = broadcaster
        self._ws: yf.AsyncWebSocket | None = None
        self._entities: dict[str, int] = {}

    async def run(self) -> None:
        from sqlalchemy import select

        from app.database import AsyncSessionLocal
        from app.models.entity import Entity

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Entity.id, Entity.ticker_symbols)
                .where(Entity.ticker_symbols.is_not(None))
                .order_by(Entity.id).limit(100)
            )
            for entity_id, tickers in result:
                for ticker in tickers.split(","):
                    if ticker.strip():
                        self._entities[ticker.strip().upper()] = entity_id
        if not self._entities:
            logger.warning("No tracked tickers for streaming")
            return
        async with yf.AsyncWebSocket(verbose=False) as stream:
            self._ws = stream
            await stream.subscribe(list(self._entities))
            await stream.listen(self._handle_tick)

    async def _handle_tick(self, tick: dict) -> None:
        try:
            symbol = tick.get("id", "")
            price = tick.get("price")
            if not symbol or price is None:
                return
            entity_id = self._entities.get(symbol)
            if entity_id is None:
                return

            await self._broadcaster.broadcast_market_price({
                "entity_id": entity_id,
                "ticker": symbol,
                "price": round(float(price), 2),
                "time": tick.get("time", ""),
                "volume": tick.get("volume", 0),
            })
        except Exception:
            logger.exception("Error handling market tick for %s", tick.get("id"))
