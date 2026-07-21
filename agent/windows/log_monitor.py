"""Windows Event Log monitor.

Reads and parses Windows Event Logs using the Win32 Event Log API.
Filters by Event ID and channel, and produces normalized security events.
"""

import time
import json
import logging
from datetime import datetime, timezone
from typing import Any

import win32evtlog
import win32evtlogutil

logger = logging.getLogger("litesoc_agent.log_monitor")


SECURITY_EVENT_IDS = {
    4624: "Logon Success",
    4625: "Logon Failure",
    4634: "Logoff",
    4647: "User Initiated Logoff",
    4648: "Explicit Credentials Logon",
    4663: "Object Access Attempt",
    4656: "Handle to Object Requested",
    4672: "Special Privileges Assigned",
    4688: "Process Created",
    4689: "Process Terminated",
    4697: "Service Installed",
    4698: "Scheduled Task Created",
    4702: "Scheduled Task Updated",
    4719: "System Audit Policy Changed",
    4720: "User Account Created",
    4722: "User Account Enabled",
    4724: "Password Reset Attempt",
    4725: "User Account Disabled",
    4726: "User Account Deleted",
    4728: "Member Added to Security-Enabled Global Group",
    4732: "Member Added to Security-Enabled Local Group",
    4735: "Local Group Changed",
    4737: "Security-Enabled Global Group Changed",
    4740: "User Account Locked",
    4756: "Member Added to Security-Enabled Universal Group",
    4767: "User Account Unlocked",
    4776: "Credential Validation",
    4778: "Session Reconnected",
    4779: "Session Disconnected",
    1102: "Audit Log Cleared",
}

SUSPICIOUS_EVENT_IDS = {
    4688, 4720, 4732, 4697, 4698, 1102, 4719, 4663, 4656,
    4625, 4648, 4726, 4740, 4776,
}

PROCESS_CREATION_FIELDS = {
    "SubjectUserSid", "SubjectUserName", "SubjectDomainName",
    "SubjectLogonId", "NewProcessId", "NewProcessName",
    "TokenElevationType", "ProcessId", "CommandLine",
    "TargetUserSid", "TargetUserName", "TargetDomainName",
    "TargetLogonId", "ParentProcessName", "MandatoryLabel",
}

LOGON_FIELDS = {
    "SubjectUserSid", "SubjectUserName", "SubjectDomainName",
    "SubjectLogonId", "TargetUserSid", "TargetUserName",
    "TargetDomainName", "TargetLogonId", "LogonType",
    "LogonProcessName", "AuthenticationPackageName", "WorkstationName",
    "IpAddress", "IpPort", "LmPackageName", "KeyLength",
    "ProcessId", "ProcessName", "LogonGuid", "TransmittedServices",
    "LmPackageName", "Status", "SubStatus", "RestrictedAdminMode",
    "TargetOutboundUserName", "TargetOutboundDomainName",
}


class LogMonitor:
    """Monitors Windows Event Logs and produces normalized security events."""

    def __init__(self, config: dict[str, Any]) -> None:
        self._config = config
        self._log_sources: list[dict[str, Any]] = config.get("log_sources", [])
        self._suspicious_event_ids: set[int] = set(
            config.get("alerts", {}).get("suspicious_event_ids", [])
        )
        self._last_record_ids: dict[str, int] = {}
        self._hostname = ""

    def collect_events(self) -> list[dict[str, Any]]:
        """Read new events from all enabled log sources and return normalized events."""
        all_events: list[dict[str, Any]] = []

        for source in self._log_sources:
            if not source.get("enabled", True):
                continue

            channel = source.get("channel", "")
            source_name = source.get("name", channel)

            try:
                raw_events = self._read_event_log(channel)
                for raw_event in raw_events:
                    normalized = self._normalize_event(raw_event, source_name)
                    if normalized:
                        all_events.append(normalized)
            except Exception as exc:
                logger.error("Failed to read log channel '%s': %s", channel, exc)

        return all_events

    def get_log_entries(self, channel: str, count: int = 100) -> list[dict[str, Any]]:
        """Read the most recent entries from a specific event log channel."""
        try:
            raw_events = self._read_event_log(channel, max_count=count)
            normalized: list[dict[str, Any]] = []
            for raw_event in raw_events:
                event = self._normalize_event(raw_event, channel)
                if event:
                    normalized.append(event)
            return normalized
        except Exception as exc:
            logger.error("Failed to get log entries from '%s': %s", channel, exc)
            return []

    def _read_event_log(self, channel: str, max_count: int = 50) -> list[dict[str, Any]]:
        """Read events from a Windows Event Log channel using Win32 API."""
        events: list[dict[str, Any]] = []
        hand = None

        try:
            hand = win32evtlog.OpenEventLog(None, channel)
            last_id = self._last_record_ids.get(channel, 0)
            flags = win32evtlog.EVENTLOG_BACKWARDS_READ | win32evtlog.EVENTLOG_SEQUENTIAL_READ

            total_read = 0
            while total_read < max_count:
                batch = win32evtlog.ReadEventLog(hand, flags, 0)
                if not batch:
                    break

                for event in batch:
                    event_record_id = getattr(event, "RecordNumber", 0)
                    if event_record_id <= last_id and last_id > 0:
                        continue

                    event_dict = self._event_to_dict(event)
                    if event_dict:
                        events.append(event_dict)

                    if event_record_id > self._last_record_ids.get(channel, 0):
                        self._last_record_ids[channel] = event_record_id

                    total_read += 1
                    if total_read >= max_count:
                        break

        except Exception as exc:
            logger.error("Error reading event log '%s': %s", channel, exc)
        finally:
            if hand:
                try:
                    win32evtlog.CloseEventLog(hand)
                except Exception:
                    pass

        return events[:max_count]

    def _event_to_dict(self, event: Any) -> dict[str, Any] | None:
        """Convert a raw Win32 event object to a dictionary."""
        try:
            time_generated = getattr(event, "TimeGenerated", None)
            if time_generated:
                try:
                    ts = time_generated.Format("%Y-%m-%dT%H:%M:%S")
                except Exception:
                    ts = str(time_generated)
            else:
                ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")

            event_dict: dict[str, Any] = {
                "event_id": getattr(event, "EventID", 0),
                "channel": getattr(event, "EventCategory", ""),
                "source": getattr(event, "SourceName", ""),
                "computer": getattr(event, "ComputerName", ""),
                "time_created": ts,
                "event_type": getattr(event, "EventType", 0),
                "record_number": getattr(event, "RecordNumber", 0),
                "message": "",
                "event_data": {},
            }

            try:
                msg = win32evtlogutil.SafeFormatMessage(event, getattr(event, "SourceName", ""))
                event_dict["message"] = msg
            except Exception:
                pass

            try:
                strings = getattr(event, "StringInserts", None)
                if strings:
                    event_dict["string_inserts"] = list(strings)
            except Exception:
                pass

            try:
                event_data = getattr(event, "Data", None)
                if event_data:
                    event_dict["raw_data"] = event_data.hex() if isinstance(event_data, bytes) else str(event_data)
            except Exception:
                pass

            return event_dict
        except Exception as exc:
            logger.debug("Failed to convert event to dict: %s", exc)
            return None

    def _normalize_event(self, raw_event: dict[str, Any], source_name: str) -> dict[str, Any] | None:
        """Normalize a raw Windows event into the standard LiteSOC event format."""
        event_id = raw_event.get("event_id", 0)
        if isinstance(event_id, str):
            try:
                event_id = int(event_id)
            except ValueError:
                return None

        hostname = raw_event.get("computer", "")

        parsed: dict[str, Any] = {
            "timestamp": raw_event.get("time_created", datetime.now(timezone.utc).isoformat()),
            "hostname": hostname,
            "source": "agent",
            "severity": "info",
            "event_id": str(event_id),
            "event_type": "system",
            "description": SECURITY_EVENT_IDS.get(event_id, f"Windows Event ID {event_id}"),
            "raw_log": raw_event.get("message", ""),
            "metadata": {
                "channel": source_name,
                "provider": raw_event.get("source", ""),
                "event_type_code": raw_event.get("event_type", 0),
                "record_number": raw_event.get("record_number", 0),
            },
        }

        if event_id in self._suspicious_event_ids:
            parsed["metadata"]["suspicious"] = True

        if event_id in (4624, 4625):
            parsed = self._parse_logon_event(parsed, raw_event, event_id)
        elif event_id == 4648:
            parsed = self._parse_explicit_credentials(parsed, raw_event)
        elif event_id == 4688:
            parsed = self._parse_process_creation(parsed, raw_event)
        elif event_id == 4689:
            parsed = self._parse_process_termination(parsed, raw_event)
        elif event_id == 4697:
            parsed = self._parse_service_install(parsed, raw_event)
        elif event_id in (4698, 4702):
            parsed = self._parse_scheduled_task(parsed, raw_event, event_id)
        elif event_id in (4720, 4722, 4725, 4726):
            parsed = self._parse_account_change(parsed, raw_event, event_id)
        elif event_id == 4732:
            parsed = self._parse_group_membership(parsed, raw_event)
        elif event_id == 4740:
            parsed = self._parse_account_lockout(parsed, raw_event)
        elif event_id == 4776:
            parsed = self._parse_credential_validation(parsed, raw_event)
        elif event_id == 1102:
            parsed = self._parse_log_cleared(parsed, raw_event)
        elif event_id == 4719:
            parsed = self._parse_audit_policy_change(parsed, raw_event)
        elif event_id in (4663, 4656):
            parsed = self._parse_object_access(parsed, raw_event, event_id)
        elif event_id == 4672:
            parsed = self._parse_special_privileges(parsed, raw_event)
        elif event_id in (4778, 4779):
            parsed = self._parse_session_change(parsed, raw_event, event_id)

        return parsed

    def _parse_logon_event(self, parsed: dict, raw_event: dict, event_id: int) -> dict[str, Any]:
        """Parse logon success (4624) or failure (4625) events."""
        parsed["event_type"] = "authentication"

        msg = raw_event.get("message", "")
        string_inserts = raw_event.get("string_inserts", [])

        if event_id == 4624:
            parsed["metadata"]["auth_status"] = "success"
            parsed["severity"] = "info"
        else:
            parsed["metadata"]["auth_status"] = "failure"
            parsed["severity"] = "medium"

        if string_inserts and len(string_inserts) >= 20:
            parsed["user_name"] = string_inserts[5] if len(string_inserts) > 5 else ""
            parsed["metadata"]["target_domain"] = string_inserts[6] if len(string_inserts) > 6 else ""
            parsed["metadata"]["logon_type"] = string_inserts[8] if len(string_inserts) > 8 else ""
            parsed["metadata"]["logon_process"] = string_inserts[9] if len(string_inserts) > 9 else ""
            parsed["metadata"]["auth_package"] = string_inserts[10] if len(string_inserts) > 10 else ""
            parsed["source_ip"] = string_inserts[18] if len(string_inserts) > 18 else ""
            parsed["metadata"]["source_port"] = string_inserts[19] if len(string_inserts) > 19 else ""
            parsed["metadata"]["workstation"] = string_inserts[11] if len(string_inserts) > 11 else ""
            parsed["metadata"]["lm_package"] = string_inserts[15] if len(string_inserts) > 15 else ""
            parsed["metadata"]["key_length"] = string_inserts[16] if len(string_inserts) > 16 else ""

            if event_id == 4625:
                parsed["metadata"]["failure_substatus"] = string_inserts[9] if len(string_inserts) > 9 else ""
                parsed["metadata"]["failure_status"] = string_inserts[7] if len(string_inserts) > 7 else ""
        else:
            parsed["user_name"] = self._extract_field(msg, "TargetUserName")
            parsed["source_ip"] = self._extract_field(msg, "IpAddress")
            parsed["metadata"]["logon_type"] = self._extract_field(msg, "LogonType")
            parsed["metadata"]["auth_package"] = self._extract_field(msg, "AuthenticationPackageName")
            parsed["metadata"]["workstation"] = self._extract_field(msg, "WorkstationName")

        return parsed

    def _parse_explicit_credentials(self, parsed: dict, raw_event: dict) -> dict[str, Any]:
        """Parse explicit credentials logon (4648) events."""
        parsed["event_type"] = "authentication"
        parsed["metadata"]["auth_status"] = "explicit_credentials"
        parsed["severity"] = "medium"

        msg = raw_event.get("message", "")
        string_inserts = raw_event.get("string_inserts", [])

        if string_inserts and len(string_inserts) >= 16:
            parsed["user_name"] = string_inserts[5] if len(string_inserts) > 5 else ""
            parsed["metadata"]["target_server"] = string_inserts[7] if len(string_inserts) > 7 else ""
            parsed["metadata"]["target_user"] = string_inserts[8] if len(string_inserts) > 8 else ""
            parsed["metadata"]["target_domain"] = string_inserts[9] if len(string_inserts) > 9 else ""
            parsed["source_ip"] = string_inserts[14] if len(string_inserts) > 14 else ""
        else:
            parsed["user_name"] = self._extract_field(msg, "SubjectUserName")
            parsed["metadata"]["target_server"] = self._extract_field(msg, "TargetServerName")
            parsed["source_ip"] = self._extract_field(msg, "IpAddress")

        return parsed

    def _parse_process_creation(self, parsed: dict, raw_event: dict) -> dict[str, Any]:
        """Parse process creation (4688) events."""
        parsed["event_type"] = "process_creation"
        parsed["severity"] = "info"

        msg = raw_event.get("message", "")
        string_inserts = raw_event.get("string_inserts", [])

        if string_inserts and len(string_inserts) >= 16:
            parsed["user_name"] = string_inserts[1] if len(string_inserts) > 1 else ""
            parsed["metadata"]["process_name"] = string_inserts[5] if len(string_inserts) > 5 else ""
            parsed["metadata"]["process_command_line"] = string_inserts[9] if len(string_inserts) > 9 else ""
            parsed["metadata"]["parent_process_name"] = string_inserts[13] if len(string_inserts) > 13 else ""
            parsed["metadata"]["process_id"] = string_inserts[4] if len(string_inserts) > 4 else ""
            parsed["metadata"]["parent_process_id"] = string_inserts[12] if len(string_inserts) > 12 else ""
            parsed["metadata"]["token_elevation"] = string_inserts[7] if len(string_inserts) > 7 else ""
            parsed["metadata"]["target_user"] = string_inserts[10] if len(string_inserts) > 10 else ""
        else:
            parsed["user_name"] = self._extract_field(msg, "SubjectUserName")
            parsed["metadata"]["process_name"] = self._extract_field(msg, "NewProcessName")
            parsed["metadata"]["process_command_line"] = self._extract_field(msg, "CommandLine")
            parsed["metadata"]["parent_process_name"] = self._extract_field(msg, "ParentProcessName")

        cmdline = parsed["metadata"].get("process_command_line", "")
        if self._is_suspicious_command_line(cmdline):
            parsed["severity"] = "high"
            parsed["metadata"]["suspicious_command_line"] = True

        return parsed

    def _parse_process_termination(self, parsed: dict, raw_event: dict) -> dict[str, Any]:
        """Parse process termination (4689) events."""
        parsed["event_type"] = "process_termination"
        parsed["severity"] = "info"

        string_inserts = raw_event.get("string_inserts", [])
        msg = raw_event.get("message", "")

        if string_inserts and len(string_inserts) >= 6:
            parsed["user_name"] = string_inserts[1] if len(string_inserts) > 1 else ""
            parsed["metadata"]["process_name"] = string_inserts[5] if len(string_inserts) > 5 else ""
            parsed["metadata"]["exit_code"] = string_inserts[6] if len(string_inserts) > 6 else ""
        else:
            parsed["user_name"] = self._extract_field(msg, "SubjectUserName")
            parsed["metadata"]["process_name"] = self._extract_field(msg, "ProcessName")
            parsed["metadata"]["exit_code"] = self._extract_field(msg, "Status")

        return parsed

    def _parse_service_install(self, parsed: dict, raw_event: dict) -> dict[str, Any]:
        """Parse service installed (4697) events."""
        parsed["event_type"] = "service_install"
        parsed["severity"] = "medium"

        msg = raw_event.get("message", "")
        string_inserts = raw_event.get("string_inserts", [])

        if string_inserts and len(string_inserts) >= 6:
            parsed["user_name"] = string_inserts[1] if len(string_inserts) > 1 else ""
            parsed["metadata"]["service_name"] = string_inserts[3] if len(string_inserts) > 3 else ""
            parsed["metadata"]["service_type"] = string_inserts[4] if len(string_inserts) > 4 else ""
            parsed["metadata"]["service_start_type"] = string_inserts[5] if len(string_inserts) > 5 else ""
            parsed["metadata"]["service_account"] = string_inserts[7] if len(string_inserts) > 7 else ""
        else:
            parsed["user_name"] = self._extract_field(msg, "SubjectUserName")
            parsed["metadata"]["service_name"] = self._extract_field(msg, "ServiceName")
            parsed["metadata"]["service_type"] = self._extract_field(msg, "ServiceType")
            parsed["metadata"]["service_start_type"] = self._extract_field(msg, "StartType")
            parsed["metadata"]["service_account"] = self._extract_field(msg, "ServiceAccountName")

        return parsed

    def _parse_scheduled_task(self, parsed: dict, raw_event: dict, event_id: int) -> dict[str, Any]:
        """Parse scheduled task created (4698) or updated (4702) events."""
        if event_id == 4698:
            parsed["event_type"] = "scheduled_task_created"
            parsed["description"] = "New scheduled task created"
        else:
            parsed["event_type"] = "scheduled_task_updated"
            parsed["description"] = "Scheduled task updated"

        parsed["severity"] = "high"

        msg = raw_event.get("message", "")
        string_inserts = raw_event.get("string_inserts", [])

        if string_inserts and len(string_inserts) >= 6:
            parsed["user_name"] = string_inserts[1] if len(string_inserts) > 1 else ""
            parsed["metadata"]["task_name"] = string_inserts[3] if len(string_inserts) > 3 else ""
            parsed["metadata"]["task_content"] = string_inserts[5] if len(string_inserts) > 5 else ""
        else:
            parsed["user_name"] = self._extract_field(msg, "SubjectUserName")
            parsed["metadata"]["task_name"] = self._extract_field(msg, "TaskName")

        return parsed

    def _parse_account_change(self, parsed: dict, raw_event: dict, event_id: int) -> dict[str, Any]:
        """Parse account management events (4720, 4722, 4725, 4726)."""
        parsed["event_type"] = "account_management"
        parsed["severity"] = "medium"

        action_map = {
            4720: "account_created",
            4722: "account_enabled",
            4725: "account_disabled",
            4726: "account_deleted",
        }
        parsed["metadata"]["action"] = action_map.get(event_id, "account_changed")

        msg = raw_event.get("message", "")
        string_inserts = raw_event.get("string_inserts", [])

        if string_inserts and len(string_inserts) >= 5:
            parsed["user_name"] = string_inserts[1] if len(string_inserts) > 1 else ""
            parsed["metadata"]["target_account"] = string_inserts[4] if len(string_inserts) > 4 else ""
            parsed["metadata"]["target_domain"] = string_inserts[5] if len(string_inserts) > 5 else ""
        else:
            parsed["user_name"] = self._extract_field(msg, "SubjectUserName")
            parsed["metadata"]["target_account"] = self._extract_field(msg, "TargetUserName")
            parsed["metadata"]["target_domain"] = self._extract_field(msg, "TargetDomainName")

        return parsed

    def _parse_group_membership(self, parsed: dict, raw_event: dict) -> dict[str, Any]:
        """Parse member added to security-enabled local group (4732)."""
        parsed["event_type"] = "group_membership_change"
        parsed["severity"] = "high"

        msg = raw_event.get("message", "")
        string_inserts = raw_event.get("string_inserts", [])

        if string_inserts and len(string_inserts) >= 8:
            parsed["user_name"] = string_inserts[1] if len(string_inserts) > 1 else ""
            parsed["metadata"]["member_added"] = string_inserts[4] if len(string_inserts) > 4 else ""
            parsed["metadata"]["target_group"] = string_inserts[7] if len(string_inserts) > 7 else ""
        else:
            parsed["user_name"] = self._extract_field(msg, "SubjectUserName")
            parsed["metadata"]["member_added"] = self._extract_field(msg, "MemberName")
            parsed["metadata"]["target_group"] = self._extract_field(msg, "TargetUserName")

        return parsed

    def _parse_account_lockout(self, parsed: dict, raw_event: dict) -> dict[str, Any]:
        """Parse user account locked (4740) events."""
        parsed["event_type"] = "account_lockout"
        parsed["severity"] = "high"

        msg = raw_event.get("message", "")
        string_inserts = raw_event.get("string_inserts", [])

        if string_inserts and len(string_inserts) >= 3:
            parsed["user_name"] = string_inserts[0] if string_inserts else ""
            parsed["metadata"]["locked_account"] = string_inserts[0] if string_inserts else ""
        else:
            parsed["user_name"] = self._extract_field(msg, "TargetUserName")
            parsed["metadata"]["locked_account"] = self._extract_field(msg, "TargetUserName")

        parsed["source_ip"] = self._extract_field(msg, "IpAddress")
        return parsed

    def _parse_credential_validation(self, parsed: dict, raw_event: dict) -> dict[str, Any]:
        """Parse credential validation (4776) events."""
        parsed["event_type"] = "credential_validation"

        msg = raw_event.get("message", "")
        string_inserts = raw_event.get("string_inserts", [])

        if string_inserts and len(string_inserts) >= 4:
            parsed["user_name"] = string_inserts[1] if len(string_inserts) > 1 else ""
            parsed["metadata"]["workstation"] = string_inserts[3] if len(string_inserts) > 3 else ""
            status_code = string_inserts[2] if len(string_inserts) > 2 else ""
            parsed["metadata"]["status_code"] = status_code
            if status_code == "0x0":
                parsed["metadata"]["auth_status"] = "success"
                parsed["severity"] = "info"
            else:
                parsed["metadata"]["auth_status"] = "failure"
                parsed["severity"] = "medium"
        else:
            parsed["user_name"] = self._extract_field(msg, "TargetUserName")
            parsed["metadata"]["workstation"] = self._extract_field(msg, "Workstation")

        return parsed

    def _parse_log_cleared(self, parsed: dict, raw_event: dict) -> dict[str, Any]:
        """Parse audit log cleared (1102) events."""
        parsed["event_type"] = "audit_log_cleared"
        parsed["severity"] = "critical"

        msg = raw_event.get("message", "")
        parsed["user_name"] = self._extract_field(msg, "SubjectUserName")
        parsed["metadata"]["channel"] = self._extract_field(msg, "ChannelName")

        return parsed

    def _parse_audit_policy_change(self, parsed: dict, raw_event: dict) -> dict[str, Any]:
        """Parse system audit policy changed (4719) events."""
        parsed["event_type"] = "audit_policy_change"
        parsed["severity"] = "medium"

        msg = raw_event.get("message", "")
        parsed["user_name"] = self._extract_field(msg, "SubjectUserName")
        parsed["metadata"]["audit_policy_changed"] = True

        return parsed

    def _parse_object_access(self, parsed: dict, raw_event: dict, event_id: int) -> dict[str, Any]:
        """Parse object access events (4663, 4656)."""
        parsed["event_type"] = "object_access"
        parsed["severity"] = "info"

        if event_id == 4663:
            parsed["metadata"]["access_type"] = "object_access_attempt"
        else:
            parsed["metadata"]["access_type"] = "handle_requested"

        msg = raw_event.get("message", "")
        string_inserts = raw_event.get("string_inserts", [])

        if string_inserts and len(string_inserts) >= 8:
            parsed["user_name"] = string_inserts[1] if len(string_inserts) > 1 else ""
            parsed["metadata"]["object_type"] = string_inserts[4] if len(string_inserts) > 4 else ""
            parsed["metadata"]["object_name"] = string_inserts[5] if len(string_inserts) > 5 else ""
            parsed["metadata"]["access_mask"] = string_inserts[7] if len(string_inserts) > 7 else ""
        else:
            parsed["user_name"] = self._extract_field(msg, "SubjectUserName")
            parsed["metadata"]["object_type"] = self._extract_field(msg, "ObjectType")
            parsed["metadata"]["object_name"] = self._extract_field(msg, "ObjectName")
            parsed["metadata"]["access_mask"] = self._extract_field(msg, "AccessMask")

        return parsed

    def _parse_special_privileges(self, parsed: dict, raw_event: dict) -> dict[str, Any]:
        """Parse special privileges assigned (4672) events."""
        parsed["event_type"] = "privilege_escalation"
        parsed["severity"] = "low"

        msg = raw_event.get("message", "")
        parsed["user_name"] = self._extract_field(msg, "SubjectUserName")
        parsed["metadata"]["privileges"] = self._extract_field(msg, "PrivilegeList")

        return parsed

    def _parse_session_change(self, parsed: dict, raw_event: dict, event_id: int) -> dict[str, Any]:
        """Parse session reconnected (4778) or disconnected (4779) events."""
        parsed["event_type"] = "session_change"

        if event_id == 4778:
            parsed["metadata"]["session_action"] = "reconnected"
        else:
            parsed["metadata"]["session_action"] = "disconnected"

        parsed["severity"] = "info"

        msg = raw_event.get("message", "")
        string_inserts = raw_event.get("string_inserts", [])

        if string_inserts and len(string_inserts) >= 6:
            parsed["user_name"] = string_inserts[0] if string_inserts else ""
            parsed["metadata"]["session_name"] = string_inserts[3] if len(string_inserts) > 3 else ""
            parsed["metadata"]["target_server"] = string_inserts[4] if len(string_inserts) > 4 else ""
        else:
            parsed["user_name"] = self._extract_field(msg, "SubjectUserName")
            parsed["metadata"]["session_name"] = self._extract_field(msg, "SessionName")

        return parsed

    def _is_suspicious_command_line(self, cmdline: str) -> bool:
        """Check if a command line contains suspicious patterns."""
        if not cmdline:
            return False
        cmd_lower = cmdline.lower()
        suspicious_patterns = [
            "-enc ", "-encodedcommand ", "-e ", "bypass", "hidden",
            "downloadstring", "invoke-expression", "iex ", "invoke-webrequest",
            "certutil", "bitsadmin", "mshta", "wscript", "cscript",
            "psexec", "mimikatz", "sekurlsa", "procdump",
            "reg add", "schtasks", "net user", "net group",
            "cmd.exe /c", "powershell -nop", "windowstyle hidden",
        ]
        return any(pattern in cmd_lower for pattern in suspicious_patterns)

    def _extract_field(self, message: str, field_name: str) -> str:
        """Extract a field value from a formatted Windows event message."""
        import re
        patterns = [
            rf"{field_name}:\s*(.+?)(?:\n|$)",
            rf"{field_name}=(.+?)(?:\s|\n|$)",
        ]
        for pattern in patterns:
            match = re.search(pattern, message, re.IGNORECASE)
            if match:
                return match.group(1).strip()
        return ""
