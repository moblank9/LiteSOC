import json
import uuid
import logging
from datetime import datetime, timezone

import redis.asyncio as aioredis

from backend.config import settings

logger = logging.getLogger(__name__)


class CommandQueue:

    def __init__(self, redis_url: str | None = None):
        self.redis_url = redis_url or settings.REDIS_URL
        self._prefix = "litesoc:commands"
        self._pending_prefix = f"{self._prefix}:pending"
        self._result_prefix = f"{self._prefix}:results"
        self._status_prefix = f"{self._prefix}:status"

    async def _get_client(self) -> aioredis.Redis:
        return aioredis.from_url(
            self.redis_url,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )

    async def queue_command(self, agent_id: str, command: dict) -> str:
        command_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()

        entry = {
            "command_id": command_id,
            "agent_id": agent_id,
            "type": command.get("type", "unknown"),
            "parameters": command.get("parameters", {}),
            "issued_by": command.get("issued_by", "system"),
            "reason": command.get("reason", ""),
            "queued_at": now,
            "status": "pending",
        }

        client = await self._get_client()
        try:
            agent_queue_key = f"{self._pending_prefix}:{agent_id}"
            pipe = client.pipeline()
            pipe.rpush(agent_queue_key, json.dumps(entry))
            pipe.set(f"{self._status_prefix}:{command_id}", json.dumps({
                "command_id": command_id,
                "agent_id": agent_id,
                "status": "pending",
                "queued_at": now,
            }))
            pipe.execute()
            logger.info("Queued command %s for agent %s (type: %s)", command_id, agent_id, entry["type"])
        finally:
            await client.aclose()

        return command_id

    async def get_pending_commands(self, agent_id: str) -> list[dict]:
        client = await self._get_client()
        try:
            agent_queue_key = f"{self._pending_prefix}:{agent_id}"
            raw_commands = await client.lrange(agent_queue_key, 0, -1)
            commands: list[dict] = []
            for raw in raw_commands:
                try:
                    cmd = json.loads(raw)
                    commands.append(cmd)
                except (json.JSONDecodeError, TypeError):
                    logger.warning("Failed to deserialize command for agent %s", agent_id)
            return commands
        finally:
            await client.aclose()

    async def acknowledge_command(self, command_id: str, result: dict) -> None:
        client = await self._get_client()
        try:
            status_key = f"{self._status_prefix}:{command_id}"
            existing = await client.get(status_key)
            if not existing:
                logger.warning("Acknowledging unknown command: %s", command_id)
                return

            status_data = json.loads(existing)
            agent_id = status_data.get("agent_id", "")

            now = datetime.now(timezone.utc).isoformat()
            success = result.get("success", True)
            new_status = "completed" if success else "failed"

            result_entry = {
                "command_id": command_id,
                "agent_id": agent_id,
                "status": new_status,
                "result": result,
                "acknowledged_at": now,
            }

            pipe = client.pipeline()
            pipe.set(f"{self._result_prefix}:{command_id}", json.dumps(result_entry))
            pipe.set(status_key, json.dumps({
                "command_id": command_id,
                "agent_id": agent_id,
                "status": new_status,
                "queued_at": status_data.get("queued_at", ""),
                "acknowledged_at": now,
            }))

            if agent_id:
                agent_queue_key = f"{self._pending_prefix}:{agent_id}"
                raw_commands = await client.lrange(agent_queue_key, 0, -1)
                for idx, raw in enumerate(raw_commands):
                    try:
                        cmd = json.loads(raw)
                        if cmd.get("command_id") == command_id:
                            pipe.lrem(agent_queue_key, 1, raw)
                            break
                    except (json.JSONDecodeError, TypeError):
                        continue

            pipe.execute()
            logger.info("Command %s acknowledged with status: %s", command_id, new_status)
        finally:
            await client.aclose()

    async def get_command_status(self, command_id: str) -> dict:
        client = await self._get_client()
        try:
            status_key = f"{self._status_prefix}:{command_id}"
            raw_status = await client.get(status_key)
            if not raw_status:
                return {"command_id": command_id, "status": "not_found"}

            status_data = json.loads(raw_status)

            if status_data.get("status") in ("completed", "failed"):
                raw_result = await client.get(f"{self._result_prefix}:{command_id}")
                if raw_result:
                    result_data = json.loads(raw_result)
                    status_data["result"] = result_data.get("result")

            return status_data
        finally:
            await client.aclose()

    async def get_all_pending_commands(self) -> dict[str, list[dict]]:
        client = await self._get_client()
        try:
            all_commands: dict[str, list[dict]] = {}
            cursor = 0
            pattern = f"{self._pending_prefix}:*"
            async for key in client.scan_iter(match=pattern, count=100):
                agent_id = key.split(":")[-1]
                raw_commands = await client.lrange(key, 0, -1)
                commands: list[dict] = []
                for raw in raw_commands:
                    try:
                        cmd = json.loads(raw)
                        commands.append(cmd)
                    except (json.JSONDecodeError, TypeError):
                        continue
                if commands:
                    all_commands[agent_id] = commands
            return all_commands
        finally:
            await client.aclose()

    async def purge_completed(self, max_age_hours: int = 24) -> int:
        client = await self._get_client()
        try:
            purged = 0
            cursor = 0
            pattern = f"{self._status_prefix}:*"
            async for key in client.scan_iter(match=pattern, count=100):
                raw = await client.get(key)
                if not raw:
                    continue
                try:
                    data = json.loads(raw)
                    if data.get("status") not in ("completed", "failed"):
                        continue
                    ack_time = data.get("acknowledged_at")
                    if ack_time:
                        ack_dt = datetime.fromisoformat(ack_time)
                        if ack_dt.tzinfo is None:
                            ack_dt = ack_dt.replace(tzinfo=timezone.utc)
                        age = datetime.now(timezone.utc) - ack_dt
                        if age.total_seconds() > max_age_hours * 3600:
                            command_id = data.get("command_id", "")
                            pipe = client.pipeline()
                            pipe.delete(key)
                            pipe.delete(f"{self._result_prefix}:{command_id}")
                            pipe.execute()
                            purged += 1
                except (json.JSONDecodeError, TypeError, ValueError):
                    continue
            return purged
        finally:
            await client.aclose()
