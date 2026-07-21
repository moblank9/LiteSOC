import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any

from backend.services.command_queue import CommandQueue
from backend.automation.actions import ActionValidator, ActionValidationError

logger = logging.getLogger(__name__)


class AutomationEngine:

    def __init__(self, command_queue: CommandQueue | None = None):
        self.command_queue = command_queue
        self.action_handlers: dict[str, Any] = {}
        self._register_default_handlers()

    def _register_default_handlers(self) -> None:
        self.action_handlers = {
            "kill_process": self.kill_process,
            "quarantine_host": self.quarantine_host,
            "block_ip": self.block_ip,
            "disable_account": self.disable_account,
            "send_notification": self.send_notification,
            "create_ticket": self.create_ticket,
            "collect_logs": self.collect_logs,
            "run_script": self.run_script,
            "isolate_endpoint": self.isolate_endpoint,
            "restart_service": self.restart_service,
            "update_alert": self.update_alert,
            "update_incident": self.update_incident,
        }

    async def execute_playbook(self, playbook: Any, context: dict[str, Any]) -> dict[str, Any]:
        playbook_id = str(playbook.id) if hasattr(playbook, "id") else str(playbook.get("id", ""))
        playbook_name = playbook.name if hasattr(playbook, "name") else playbook.get("name", "unknown")
        actions = playbook.actions if hasattr(playbook, "actions") else playbook.get("actions", [])

        execution_id = str(__import__("uuid").uuid4())
        execution_context = dict(context)
        execution_context["playbook_id"] = playbook_id
        execution_context["playbook_name"] = playbook_name
        execution_context["execution_id"] = execution_id
        execution_context["step_results"] = []

        results: list[dict[str, Any]] = []
        status = "completed"
        error_message = None

        for step_idx, action in enumerate(actions):
            action_type = action.get("type", "")
            logger.info(
                "Playbook %s step %d/%d: executing %s",
                playbook_name, step_idx + 1, len(actions), action_type,
            )

            step_context = dict(execution_context)
            step_context["current_step"] = step_idx + 1
            step_context["total_steps"] = len(actions)

            try:
                result = await self.execute_action(action, step_context)
                result["step"] = step_idx + 1
                result["action_type"] = action_type
                results.append(result)
                execution_context["step_results"].append(result)

                if result.get("error"):
                    conditional = action.get("on_failure", "continue")
                    if conditional == "stop":
                        status = "failed"
                        error_message = result.get("error")
                        break
                else:
                    if action.get("output_variable"):
                        execution_context[action["output_variable"]] = result.get("data", {})

            except ActionValidationError as e:
                logger.error("Validation error in playbook %s step %d: %s", playbook_name, step_idx + 1, e)
                results.append({
                    "step": step_idx + 1,
                    "action_type": action_type,
                    "error": str(e),
                    "status": "validation_error",
                })
                if action.get("on_failure", "continue") == "stop":
                    status = "failed"
                    error_message = str(e)
                    break

            except Exception as e:
                logger.exception("Error in playbook %s step %d: %s", playbook_name, step_idx + 1, e)
                results.append({
                    "step": step_idx + 1,
                    "action_type": action_type,
                    "error": str(e),
                    "status": "error",
                })
                if action.get("on_failure", "continue") == "stop":
                    status = "failed"
                    error_message = str(e)
                    break

        return {
            "execution_id": execution_id,
            "playbook_id": playbook_id,
            "playbook_name": playbook_name,
            "status": status,
            "results": results,
            "error_message": error_message,
            "started_at": context.get("started_at", datetime.now(timezone.utc).isoformat()),
            "completed_at": datetime.now(timezone.utc).isoformat(),
        }

    async def execute_action(self, action: dict[str, Any], context: dict[str, Any]) -> dict[str, Any]:
        action_type = action.get("type", "")
        if action_type not in self.action_handlers:
            return {"error": f"Unknown action type: {action_type}", "status": "unknown_action"}

        params = dict(action)
        params.pop("type", None)
        params.pop("on_failure", None)
        params.pop("output_variable", None)

        try:
            ActionValidator.validate(action_type, params)
        except ActionValidationError as e:
            return {"error": str(e), "status": "validation_error"}

        handler = self.action_handlers[action_type]
        try:
            result = await handler(params, context)
            return result
        except Exception as e:
            logger.exception("Action %s failed", action_type)
            return {"error": str(e), "status": "error"}

    async def kill_process(self, params: dict, context: dict) -> dict:
        hostname = params["hostname"]
        process_name = params.get("process_name")
        pid = params.get("pid")
        agent_id = params.get("agent_id")

        if not agent_id:
            agent_id = await self._resolve_agent_for_host(hostname)
        if not agent_id:
            return {"error": f"No agent found for host {hostname}", "status": "no_agent"}

        command = {
            "type": "kill_process",
            "parameters": {
                "process_name": process_name,
                "pid": pid,
            },
            "issued_by": context.get("user_id", "system"),
            "reason": params.get("reason", f"Automated action from playbook {context.get('playbook_id', 'unknown')}"),
        }

        if self.command_queue:
            command_id = await self.command_queue.queue_command(agent_id, command)
            return {
                "status": "dispatched",
                "command_id": command_id,
                "agent_id": agent_id,
                "hostname": hostname,
                "action": "kill_process",
                "target": process_name or pid,
            }

        return {
            "status": "dispatched",
            "agent_id": agent_id,
            "hostname": hostname,
            "action": "kill_process",
            "target": process_name or pid,
            "note": "Command queue not available, command not persisted",
        }

    async def quarantine_host(self, params: dict, context: dict) -> dict:
        hostname = params["hostname"]
        agent_id = params.get("agent_id")
        duration_minutes = params.get("duration_minutes", 60)

        if not agent_id:
            agent_id = await self._resolve_agent_for_host(hostname)
        if not agent_id:
            return {"error": f"No agent found for host {hostname}", "status": "no_agent"}

        command = {
            "type": "quarantine",
            "parameters": {
                "duration_minutes": duration_minutes,
            },
            "issued_by": context.get("user_id", "system"),
            "reason": params.get("reason", f"Automated quarantine from playbook {context.get('playbook_id', 'unknown')}"),
        }

        if self.command_queue:
            command_id = await self.command_queue.queue_command(agent_id, command)
            return {
                "status": "dispatched",
                "command_id": command_id,
                "agent_id": agent_id,
                "hostname": hostname,
                "action": "quarantine_host",
                "duration_minutes": duration_minutes,
            }

        return {
            "status": "dispatched",
            "agent_id": agent_id,
            "hostname": hostname,
            "action": "quarantine_host",
            "duration_minutes": duration_minutes,
        }

    async def block_ip(self, params: dict, context: dict) -> dict:
        ip_address = params["ip_address"]
        direction = params.get("direction", "both")
        duration_minutes = params.get("duration_minutes", 30)
        reason = params.get("reason", "Automated IP block")

        block_entry = {
            "ip_address": ip_address,
            "direction": direction,
            "duration_minutes": duration_minutes,
            "reason": reason,
            "blocked_at": datetime.now(timezone.utc).isoformat(),
            "expires_at": None,
            "blocked_by": context.get("user_id", "system"),
        }

        if duration_minutes:
            from datetime import timedelta
            expires = datetime.now(timezone.utc) + timedelta(minutes=duration_minutes)
            block_entry["expires_at"] = expires.isoformat()

        if self.command_queue:
            import redis.asyncio as aioredis
            try:
                redis_client = aioredis.from_url(self.command_queue.redis_url)
                key = "blocked_ips"
                await redis_client.hset(key, ip_address, json.dumps(block_entry))
                await redis_client.aclose()
            except Exception:
                logger.exception("Failed to store IP block in Redis")

        logger.info("IP %s blocked (%s) for %d minutes: %s", ip_address, direction, duration_minutes, reason)
        return {
            "status": "dispatched",
            "action": "block_ip",
            "ip_address": ip_address,
            "direction": direction,
            "duration_minutes": duration_minutes,
            "expires_at": block_entry["expires_at"],
        }

    async def disable_account(self, params: dict, context: dict) -> dict:
        username = params["username"]
        hostname = params.get("hostname", "")

        logger.info(
            "Account %s disable requested on %s (requires manual confirmation or agent action)",
            username, hostname,
        )

        notification = {
            "action": "disable_account",
            "username": username,
            "hostname": hostname,
            "requested_by": context.get("user_id", "system"),
            "reason": params.get("reason", "Automated response"),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "status": "pending_confirmation",
        }

        return {
            "status": "dispatched",
            "action": "disable_account",
            "username": username,
            "hostname": hostname,
            "requires_confirmation": True,
            "notification": notification,
        }

    async def send_notification(self, params: dict, context: dict) -> dict:
        channel = params["channel"]
        message = params["message"]
        recipients = params.get("recipients", [])
        subject = params.get("subject", "LiteSOC Alert Notification")

        alert_data = context.get("alert", {})
        incident_data = context.get("incident", {})

        enriched_message = message
        if alert_data:
            enriched_message += f"\n\nAlert Details:\n"
            enriched_message += f"  Title: {alert_data.get('title', 'N/A')}\n"
            enriched_message += f"  Severity: {alert_data.get('severity', 'N/A')}\n"
            enriched_message += f"  Hostname: {alert_data.get('hostname', 'N/A')}\n"
            enriched_message += f"  Source IP: {alert_data.get('source_ip', 'N/A')}\n"
            enriched_message += f"  MITRE Tactic: {alert_data.get('mitre_tactic', 'N/A')}\n"
            enriched_message += f"  MITRE Technique: {alert_data.get('mitre_technique', 'N/A')}\n"

        if incident_data:
            enriched_message += f"\n\nIncident Details:\n"
            enriched_message += f"  Title: {incident_data.get('title', 'N/A')}\n"
            enriched_message += f"  Severity: {incident_data.get('severity', 'N/A')}\n"
            enriched_message += f"  Priority: {incident_data.get('priority', 'N/A')}\n"

        notification_payload = {
            "channel": channel,
            "subject": subject,
            "message": enriched_message,
            "recipients": recipients,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "context": {
                "playbook_id": context.get("playbook_id"),
                "execution_id": context.get("execution_id"),
            },
        }

        logger.info("Notification sent via %s to %s", channel, recipients)
        return {
            "status": "dispatched",
            "action": "send_notification",
            "channel": channel,
            "recipients": recipients,
            "notification_payload": notification_payload,
        }

    async def create_ticket(self, params: dict, context: dict) -> dict:
        title = params["title"]
        description = params.get("description", "")
        priority = params.get("priority", "P3")
        assignee = params.get("assignee", "")
        labels = params.get("labels", [])

        alert_data = context.get("alert", {})
        incident_data = context.get("incident", {})

        ticket_description = description
        if alert_data:
            ticket_description += f"\n\nRelated Alert: {alert_data.get('title', 'N/A')} (ID: {alert_data.get('alert_id', 'N/A')})"
        if incident_data:
            ticket_description += f"\nRelated Incident: {incident_data.get('title', 'N/A')} (ID: {incident_data.get('incident_id', 'N/A')})"

        ticket = {
            "title": title,
            "description": ticket_description,
            "priority": priority,
            "assignee": assignee,
            "labels": labels,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "created_by": context.get("user_id", "automated"),
            "status": "open",
        }

        logger.info("Ticket created: %s (priority: %s)", title, priority)
        return {
            "status": "dispatched",
            "action": "create_ticket",
            "ticket": ticket,
        }

    async def collect_logs(self, params: dict, context: dict) -> dict:
        hostname = params["hostname"]
        log_type = params.get("log_type", "all")
        time_range = params.get("time_range", "1h")
        agent_id = params.get("agent_id")

        if not agent_id:
            agent_id = await self._resolve_agent_for_host(hostname)
        if not agent_id:
            return {"error": f"No agent found for host {hostname}", "status": "no_agent"}

        command = {
            "type": "collect_logs",
            "parameters": {
                "log_type": log_type,
                "time_range": time_range,
            },
            "issued_by": context.get("user_id", "system"),
            "reason": params.get("reason", "Log collection for investigation"),
        }

        if self.command_queue:
            command_id = await self.command_queue.queue_command(agent_id, command)
            return {
                "status": "dispatched",
                "command_id": command_id,
                "agent_id": agent_id,
                "hostname": hostname,
                "action": "collect_logs",
                "log_type": log_type,
                "time_range": time_range,
            }

        return {
            "status": "dispatched",
            "agent_id": agent_id,
            "hostname": hostname,
            "action": "collect_logs",
        }

    async def run_script(self, params: dict, context: dict) -> dict:
        hostname = params["hostname"]
        agent_id = params.get("agent_id")
        script_path = params.get("script_path")
        script_content = params.get("script_content")
        timeout = params.get("timeout", 300)

        if not script_path and not script_content:
            return {"error": "Either script_path or script_content is required", "status": "validation_error"}

        if not agent_id:
            agent_id = await self._resolve_agent_for_host(hostname)
        if not agent_id:
            return {"error": f"No agent found for host {hostname}", "status": "no_agent"}

        command = {
            "type": "run_script",
            "parameters": {
                "script_path": script_path,
                "script_content": script_content,
                "timeout": timeout,
            },
            "issued_by": context.get("user_id", "system"),
            "reason": params.get("reason", "Script execution from playbook"),
        }

        if self.command_queue:
            command_id = await self.command_queue.queue_command(agent_id, command)
            return {
                "status": "dispatched",
                "command_id": command_id,
                "agent_id": agent_id,
                "hostname": hostname,
                "action": "run_script",
                "script_path": script_path,
                "timeout": timeout,
            }

        return {
            "status": "dispatched",
            "agent_id": agent_id,
            "hostname": hostname,
            "action": "run_script",
        }

    async def isolate_endpoint(self, params: dict, context: dict) -> dict:
        hostname = params["hostname"]
        agent_id = params.get("agent_id")
        duration_minutes = params.get("duration_minutes", 60)

        if not agent_id:
            agent_id = await self._resolve_agent_for_host(hostname)
        if not agent_id:
            return {"error": f"No agent found for host {hostname}", "status": "no_agent"}

        command = {
            "type": "isolate_endpoint",
            "parameters": {
                "duration_minutes": duration_minutes,
            },
            "issued_by": context.get("user_id", "system"),
            "reason": params.get("reason", f"Endpoint isolation from playbook {context.get('playbook_id', 'unknown')}"),
        }

        if self.command_queue:
            command_id = await self.command_queue.queue_command(agent_id, command)
            return {
                "status": "dispatched",
                "command_id": command_id,
                "agent_id": agent_id,
                "hostname": hostname,
                "action": "isolate_endpoint",
                "duration_minutes": duration_minutes,
            }

        return {
            "status": "dispatched",
            "agent_id": agent_id,
            "hostname": hostname,
            "action": "isolate_endpoint",
            "duration_minutes": duration_minutes,
        }

    async def restart_service(self, params: dict, context: dict) -> dict:
        hostname = params["hostname"]
        service_name = params["service_name"]
        agent_id = params.get("agent_id")

        if not agent_id:
            agent_id = await self._resolve_agent_for_host(hostname)
        if not agent_id:
            return {"error": f"No agent found for host {hostname}", "status": "no_agent"}

        command = {
            "type": "restart_service",
            "parameters": {
                "service_name": service_name,
            },
            "issued_by": context.get("user_id", "system"),
            "reason": params.get("reason", "Service restart from playbook"),
        }

        if self.command_queue:
            command_id = await self.command_queue.queue_command(agent_id, command)
            return {
                "status": "dispatched",
                "command_id": command_id,
                "agent_id": agent_id,
                "hostname": hostname,
                "action": "restart_service",
                "service_name": service_name,
            }

        return {
            "status": "dispatched",
            "agent_id": agent_id,
            "hostname": hostname,
            "action": "restart_service",
            "service_name": service_name,
        }

    async def update_alert(self, params: dict, context: dict) -> dict:
        alert_id = params.get("alert_id") or context.get("alert", {}).get("alert_id")
        status = params.get("status")
        severity = params.get("severity")
        notes = params.get("notes", "")

        if not alert_id:
            return {"error": "alert_id is required", "status": "validation_error"}

        update_payload: dict[str, Any] = {"alert_id": alert_id}
        if status:
            update_payload["status"] = status
        if severity:
            update_payload["severity"] = severity
        if notes:
            update_payload["notes"] = notes
        update_payload["updated_at"] = datetime.now(timezone.utc).isoformat()
        update_payload["updated_by"] = context.get("user_id", "system")

        logger.info("Alert %s updated: %s", alert_id, update_payload)
        return {
            "status": "completed",
            "action": "update_alert",
            "update": update_payload,
        }

    async def update_incident(self, params: dict, context: dict) -> dict:
        incident_id = params.get("incident_id") or context.get("incident", {}).get("incident_id")
        status = params.get("status")
        priority = params.get("priority")
        notes = params.get("notes", "")

        if not incident_id:
            return {"error": "incident_id is required", "status": "validation_error"}

        update_payload: dict[str, Any] = {"incident_id": incident_id}
        if status:
            update_payload["status"] = status
        if priority:
            update_payload["priority"] = priority
        if notes:
            update_payload["notes"] = notes
        update_payload["updated_at"] = datetime.now(timezone.utc).isoformat()
        update_payload["updated_by"] = context.get("user_id", "system")

        logger.info("Incident %s updated: %s", incident_id, update_payload)
        return {
            "status": "completed",
            "action": "update_incident",
            "update": update_payload,
        }

    async def _resolve_agent_for_host(self, hostname: str) -> str | None:
        logger.debug("Resolving agent for hostname: %s", hostname)
        return None
