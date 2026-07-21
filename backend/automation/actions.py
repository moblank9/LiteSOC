import ipaddress
import re
from typing import Any


class ActionValidationError(Exception):
    pass


class ActionValidator:

    ACTION_SCHEMAS: dict[str, dict[str, Any]] = {
        "kill_process": {
            "required": {"hostname": str},
            "optional": {
                "process_name": str,
                "pid": int,
                "agent_id": str,
                "reason": str,
            },
        },
        "quarantine_host": {
            "required": {"hostname": str},
            "optional": {
                "agent_id": str,
                "duration_minutes": int,
                "reason": str,
            },
        },
        "block_ip": {
            "required": {"ip_address": str},
            "optional": {
                "direction": str,
                "duration_minutes": int,
                "reason": str,
            },
        },
        "disable_account": {
            "required": {"username": str},
            "optional": {
                "hostname": str,
                "reason": str,
            },
        },
        "send_notification": {
            "required": {"channel": str, "message": str},
            "optional": {
                "recipients": list,
                "subject": str,
            },
        },
        "create_ticket": {
            "required": {"title": str},
            "optional": {
                "description": str,
                "priority": str,
                "assignee": str,
                "labels": list,
            },
        },
        "collect_logs": {
            "required": {"hostname": str},
            "optional": {
                "log_type": str,
                "time_range": str,
                "agent_id": str,
            },
        },
        "run_script": {
            "required": {"hostname": str},
            "optional": {
                "script_path": str,
                "script_content": str,
                "agent_id": str,
                "timeout": int,
            },
        },
        "isolate_endpoint": {
            "required": {"hostname": str},
            "optional": {
                "agent_id": str,
                "duration_minutes": int,
                "reason": str,
            },
        },
        "restart_service": {
            "required": {"hostname": str, "service_name": str},
            "optional": {
                "agent_id": str,
                "reason": str,
            },
        },
        "update_alert": {
            "required": {},
            "optional": {
                "alert_id": str,
                "status": str,
                "severity": str,
                "notes": str,
            },
        },
        "update_incident": {
            "required": {},
            "optional": {
                "incident_id": str,
                "status": str,
                "priority": str,
                "notes": str,
            },
        },
    }

    VALID_DIRECTIONS = {"inbound", "outbound", "both"}
    VALID_CHANNELS = {"email", "slack", "teams", "webhook", "sms", "pagerduty"}
    VALID_PRIORITIES = {"P1", "P2", "P3", "P4", "p1", "p2", "p3", "p4"}
    VALID_ALERT_STATUSES = {"new", "investigating", "resolved", "false_positive"}
    VALID_INCIDENT_STATUSES = {"open", "investigating", "contained", "eradicated", "recovered", "closed"}
    VALID_SEVERITIES = {"critical", "high", "medium", "low", "info"}

    @classmethod
    def validate(cls, action_type: str, params: dict[str, Any]) -> None:
        if action_type not in cls.ACTION_SCHEMAS:
            raise ActionValidationError(f"Unknown action type: {action_type}")

        schema = cls.ACTION_SCHEMAS[action_type]

        for field, expected_type in schema["required"].items():
            if field not in params or params[field] is None:
                raise ActionValidationError(f"Missing required field '{field}' for action '{action_type}'")
            if not isinstance(params[field], expected_type):
                raise ActionValidationError(
                    f"Field '{field}' must be of type {expected_type.__name__} for action '{action_type}'"
                )

        for field, expected_type in schema.get("optional", {}).items():
            if field in params and params[field] is not None:
                if not isinstance(params[field], expected_type):
                    raise ActionValidationError(
                        f"Optional field '{field}' must be of type {expected_type.__name__} for action '{action_type}'"
                    )

        validator_method = getattr(cls, f"_validate_{action_type}", None)
        if validator_method:
            validator_method(params)

    @classmethod
    def _validate_kill_process(cls, params: dict[str, Any]) -> None:
        if "process_name" not in params and "pid" not in params:
            raise ActionValidationError("kill_process requires either 'process_name' or 'pid'")
        if "pid" in params and params["pid"] is not None:
            if not isinstance(params["pid"], int) or params["pid"] <= 0:
                raise ActionValidationError("'pid' must be a positive integer")

    @classmethod
    def _validate_quarantine_host(cls, params: dict[str, Any]) -> None:
        duration = params.get("duration_minutes")
        if duration is not None:
            if not isinstance(duration, int) or duration <= 0:
                raise ActionValidationError("'duration_minutes' must be a positive integer")

    @classmethod
    def _validate_block_ip(cls, params: dict[str, Any]) -> None:
        ip_str = params["ip_address"]
        try:
            ipaddress.ip_address(ip_str)
        except ValueError:
            raise ActionValidationError(f"Invalid IP address: {ip_str}")

        direction = params.get("direction", "both")
        if direction not in cls.VALID_DIRECTIONS:
            raise ActionValidationError(
                f"Invalid direction '{direction}'. Must be one of: {cls.VALID_DIRECTIONS}"
            )

        duration = params.get("duration_minutes")
        if duration is not None:
            if not isinstance(duration, int) or duration <= 0:
                raise ActionValidationError("'duration_minutes' must be a positive integer")

    @classmethod
    def _validate_disable_account(cls, params: dict[str, Any]) -> None:
        username = params["username"]
        if not username or not username.strip():
            raise ActionValidationError("'username' must not be empty")
        if re.search(r'[;|&`$]', username):
            raise ActionValidationError("'username' contains invalid characters")

    @classmethod
    def _validate_send_notification(cls, params: dict[str, Any]) -> None:
        channel = params["channel"]
        if channel not in cls.VALID_CHANNELS:
            raise ActionValidationError(
                f"Invalid channel '{channel}'. Must be one of: {cls.VALID_CHANNELS}"
            )
        if not params.get("message", "").strip():
            raise ActionValidationError("'message' must not be empty")

    @classmethod
    def _validate_create_ticket(cls, params: dict[str, Any]) -> None:
        title = params["title"]
        if not title or not title.strip():
            raise ActionValidationError("'title' must not be empty")

        priority = params.get("priority", "P3")
        if priority not in cls.VALID_PRIORITIES:
            raise ActionValidationError(
                f"Invalid priority '{priority}'. Must be one of: {cls.VALID_PRIORITIES}"
            )

    @classmethod
    def _validate_collect_logs(cls, params: dict[str, Any]) -> None:
        time_range = params.get("time_range", "1h")
        if not re.match(r"^\d+[smhd]$", time_range):
            raise ActionValidationError(
                f"Invalid time_range '{time_range}'. Use format like '30m', '1h', '7d'"
            )

    @classmethod
    def _validate_run_script(cls, params: dict[str, Any]) -> None:
        if "script_path" not in params and "script_content" not in params:
            raise ActionValidationError("run_script requires either 'script_path' or 'script_content'")

        script_content = params.get("script_content")
        if script_content:
            dangerous_patterns = [
                r"rm\s+-rf\s+/",
                r"mkfs\.",
                r":(){ :\|:& };:",
                r"dd\s+if=.*of=/dev/",
            ]
            for pattern in dangerous_patterns:
                if re.search(pattern, script_content):
                    raise ActionValidationError(
                        f"Script content matches dangerous pattern: {pattern}. "
                        "Blocked for safety."
                    )

        timeout = params.get("timeout", 300)
        if isinstance(timeout, int) and (timeout <= 0 or timeout > 3600):
            raise ActionValidationError("'timeout' must be between 1 and 3600 seconds")

    @classmethod
    def _validate_isolate_endpoint(cls, params: dict[str, Any]) -> None:
        duration = params.get("duration_minutes")
        if duration is not None:
            if not isinstance(duration, int) or duration <= 0:
                raise ActionValidationError("'duration_minutes' must be a positive integer")

    @classmethod
    def _validate_restart_service(cls, params: dict[str, Any]) -> None:
        service_name = params["service_name"]
        if not service_name or not service_name.strip():
            raise ActionValidationError("'service_name' must not be empty")

    @classmethod
    def _validate_update_alert(cls, params: dict[str, Any]) -> None:
        if "status" in params and params["status"] is not None:
            if params["status"] not in cls.VALID_ALERT_STATUSES:
                raise ActionValidationError(
                    f"Invalid alert status '{params['status']}'. Must be one of: {cls.VALID_ALERT_STATUSES}"
                )
        if "severity" in params and params["severity"] is not None:
            if params["severity"] not in cls.VALID_SEVERITIES:
                raise ActionValidationError(
                    f"Invalid severity '{params['severity']}'. Must be one of: {cls.VALID_SEVERITIES}"
                )

    @classmethod
    def _validate_update_incident(cls, params: dict[str, Any]) -> None:
        if "status" in params and params["status"] is not None:
            if params["status"] not in cls.VALID_INCIDENT_STATUSES:
                raise ActionValidationError(
                    f"Invalid incident status '{params['status']}'. Must be one of: {cls.VALID_INCIDENT_STATUSES}"
                )
        if "priority" in params and params["priority"] is not None:
            if params["priority"] not in cls.VALID_PRIORITIES:
                raise ActionValidationError(
                    f"Invalid priority '{params['priority']}'. Must be one of: {cls.VALID_PRIORITIES}"
                )


def get_action_schema(action_type: str) -> dict[str, Any] | None:
    return ActionValidator.ACTION_SCHEMAS.get(action_type)


def list_action_types() -> list[str]:
    return list(ActionValidator.ACTION_SCHEMAS.keys())
