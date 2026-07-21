import json
import logging
from typing import Optional
from uuid import UUID

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, list[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, user_id: str) -> None:
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        self.active_connections[user_id].append(websocket)
        logger.info(f"WebSocket connected: user_id={user_id}")

    def disconnect(self, websocket: WebSocket, user_id: str) -> None:
        if user_id in self.active_connections:
            if websocket in self.active_connections[user_id]:
                self.active_connections[user_id].remove(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
        logger.info(f"WebSocket disconnected: user_id={user_id}")

    async def broadcast(self, message: dict) -> None:
        disconnected = []
        for user_id, connections in self.active_connections.items():
            for connection in connections:
                try:
                    await connection.send_json(message)
                except Exception:
                    disconnected.append((user_id, connection))
        for user_id, connection in disconnected:
            self.disconnect(connection, user_id)

    async def send_to_user(self, user_id: str, message: dict) -> None:
        if user_id not in self.active_connections:
            return
        disconnected = []
        for connection in self.active_connections[user_id]:
            try:
                await connection.send_json(message)
            except Exception:
                disconnected.append(connection)
        for connection in disconnected:
            self.disconnect(connection, user_id)

    async def broadcast_alert(self, alert_data: dict) -> None:
        message = {
            "type": "alert",
            "data": {
                "id": str(alert_data.get("id", "")),
                "severity": alert_data.get("severity", "info"),
                "title": alert_data.get("title", ""),
                "description": alert_data.get("description", ""),
                "hostname": alert_data.get("hostname", ""),
                "source_ip": alert_data.get("source_ip", ""),
                "timestamp": str(alert_data.get("timestamp", "")),
            },
        }
        await self.broadcast(message)

    async def broadcast_event(self, event_data: dict) -> None:
        message = {
            "type": "event",
            "data": {
                "id": str(event_data.get("id", "")),
                "severity": event_data.get("severity", "info"),
                "source": event_data.get("source", ""),
                "hostname": event_data.get("hostname", ""),
                "event_type": event_data.get("event_type", ""),
                "description": event_data.get("description", ""),
                "timestamp": str(event_data.get("timestamp", "")),
            },
        }
        await self.broadcast(message)

    async def broadcast_agent_status(self, agent_data: dict) -> None:
        message = {
            "type": "agent_status",
            "data": {
                "id": str(agent_data.get("id", "")),
                "asset_id": str(agent_data.get("asset_id", "")),
                "status": agent_data.get("status", "unknown"),
                "cpu_usage": agent_data.get("cpu_usage"),
                "ram_usage": agent_data.get("ram_usage"),
                "disk_usage": agent_data.get("disk_usage"),
                "last_heartbeat": str(agent_data.get("last_heartbeat", "")),
            },
        }
        await self.broadcast(message)

    @property
    def total_connections(self) -> int:
        return sum(len(conns) for conns in self.active_connections.values())

    @property
    def connected_users(self) -> int:
        return len(self.active_connections)


manager = ConnectionManager()
