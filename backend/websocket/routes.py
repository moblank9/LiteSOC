import json
import logging
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from sqlalchemy import select

from backend.auth.utils import decode_access_token
from backend.database.connection import async_session_factory
from backend.models.user import User
from backend.websocket.manager import manager

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: Optional[str] = Query(None),
):
    if not token:
        await websocket.close(code=4001, reason="Token required")
        return

    payload = decode_access_token(token)
    if payload is None:
        await websocket.close(code=4003, reason="Invalid token")
        return

    user_id = payload.get("sub")
    if user_id is None:
        await websocket.close(code=4003, reason="Invalid token payload")
        return

    try:
        async with async_session_factory() as session:
            result = await session.execute(
                select(User).where(User.id == user_id)
            )
            user = result.scalar_one_or_none()
            if user is None or not user.is_active:
                await websocket.close(code=4003, reason="User not found or inactive")
                return
    except Exception as e:
        logger.error(f"WebSocket auth error: {e}")
        await websocket.close(code=4003, reason="Authentication failed")
        return

    await manager.connect(websocket, user_id)

    try:
        while True:
            data = await websocket.receive_text()
            try:
                message = json.loads(data)
                msg_type = message.get("type")

                if msg_type == "ping":
                    await websocket.send_json({"type": "pong", "data": {}})
                elif msg_type == "subscribe":
                    channels = message.get("channels", [])
                    await websocket.send_json({
                        "type": "subscribed",
                        "data": {"channels": channels},
                    })
                elif msg_type == "unsubscribe":
                    channels = message.get("channels", [])
                    await websocket.send_json({
                        "type": "unsubscribed",
                        "data": {"channels": channels},
                    })
                else:
                    await websocket.send_json({
                        "type": "error",
                        "data": {"message": f"Unknown message type: {msg_type}"},
                    })
            except json.JSONDecodeError:
                await websocket.send_json({
                    "type": "error",
                    "data": {"message": "Invalid JSON"},
                })
    except WebSocketDisconnect:
        manager.disconnect(websocket, user_id)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket, user_id)
