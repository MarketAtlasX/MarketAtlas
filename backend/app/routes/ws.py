"""WebSocket routes for real-time event streaming to the frontend."""

import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services.event_broadcaster import get_broadcaster

logger = logging.getLogger(__name__)

ws_router = APIRouter()


@ws_router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    broadcaster = get_broadcaster()
    subscriptions: dict[str, asyncio.Queue] = {}
    tasks: dict[str, asyncio.Task] = {}

    async def forward(channel: str, queue: asyncio.Queue) -> None:
        try:
            while True:
                message = await queue.get()
                try:
                    await websocket.send_json(message)
                except Exception:
                    break
        except asyncio.CancelledError:
            pass
        finally:
            broadcaster.unsubscribe(channel, queue)

    try:
        while True:
            raw = await websocket.receive_text()
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                continue

            if not isinstance(data, dict):
                continue
            msg_type = data.get("type")

            if msg_type == "subscribe":
                channel = data.get("channel", "")
                if not isinstance(channel, str) or channel not in (
                    "signals", "events", "risk", "forecasts", "live_events", "market_prices", "impacts"
                ):
                    await websocket.send_json({"type": "error", "message": "Unknown channel"})
                    continue
                if channel not in subscriptions:
                    queue = broadcaster.subscribe(channel)
                    subscriptions[channel] = queue
                    task = asyncio.create_task(forward(channel, queue))
                    tasks[channel] = task
                    await websocket.send_json({"type": "subscribed", "channel": channel})

            elif msg_type == "unsubscribe":
                channel = data.get("channel", "")
                if isinstance(channel, str) and channel in subscriptions:
                    tasks.pop(channel).cancel()
                    broadcaster.unsubscribe(channel, subscriptions[channel])
                    del subscriptions[channel]
                    await websocket.send_json({"type": "unsubscribed", "channel": channel})

            elif msg_type == "ping":
                await websocket.send_json({"type": "pong"})

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected")
    except Exception:
        logger.exception("WebSocket error")
    finally:
        for task in tasks.values():
            task.cancel()
        for channel, queue in subscriptions.items():
            broadcaster.unsubscribe(channel, queue)
