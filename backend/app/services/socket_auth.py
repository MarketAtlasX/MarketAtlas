import asyncio

from fastapi import WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models.user import User
from app.services.auth_service import decode_access_token


async def authenticate_socket(websocket: WebSocket) -> int | None:
    """Keep credentials out of URLs and proxy access logs."""
    await websocket.accept()
    header = websocket.headers.get("authorization", "")
    token = header[7:] if header.lower().startswith("bearer ") else None
    if not token:
        try:
            message = await asyncio.wait_for(websocket.receive_json(), timeout=5)
            if isinstance(message, dict) and message.get("type") == "authenticate":
                token = message.get("token")
        except WebSocketDisconnect:
            return None
        except (TimeoutError, ValueError, KeyError):
            pass
    user_id = decode_access_token(token) if isinstance(token, str) and token else None
    if user_id is not None:
        async with AsyncSessionLocal() as session:
            if await session.scalar(select(User.id).where(User.id == user_id, User.is_active)):
                return user_id
    await websocket.close(code=4401, reason="Unauthorized")
    return None
