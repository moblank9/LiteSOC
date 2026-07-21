import re
import json
import logging
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)

SYSLOG_PATTERN = re.compile(
    r"^(?P<month>\w{3})\s+(?P<day>\d{1,2})\s+(?P<time>\d{2}:\d{2}:\d{2})\s+"
    r"(?P<hostname>\S+)\s+(?P<program>\S+?)(?:\[(?P<pid>\d+)\])?:\s+(?P<message>.+)$"
)

SSH_AUTH_PATTERN = re.compile(
    r"(?P<status>Failed|Accepted)\s+(?P<method>password|publickey|keyboard-interactive|gssapi-with-mic)"
    r"\s+(?:for\s+(?:invalid\s+user\s+)?(?P<user>\S+)\s+from\s+(?P<ip>\d{+\.\d+\.\d+\.\d+})"
    r"\s+port\s+(?P<port>\d+)\s+ssh2?)"
)

SUDO_PATTERN = re.compile(
    r"(?P<user>\S+)\s+:\s+(?P<ts>TTY=\S+\s+;\s+PWD=\S+;\s+USER=(?P<runas>\S+)\s+;\s+COMMAND=(?P<command>.+))"
)

PAM_PATTERN = re.compile(
    r"pam_unix\(sshd:auth\):\s+authentication\s+(?P<result>failure|success);\s+"
    r"logname=\S*\s+uid=\d+\s+euid=\d+\s+tty=(?P<tty>\S+)\s+ruser=\S*\s+rhost=(?P<rhost>\S+)"
    r"(?:\s+user=(?P<user>\S+))?"
)

WEBLOG_COMBINED = re.compile(
    r'(?P<ip>\S+)\s+\S+\s+(?P<user>\S+)\s+'
    r'\[(?P<timestamp>[^\]]+)\]\s+'
    r'"(?P<method>\S+)\s+(?P<uri>\S+)\s+(?P<protocol>[^"]+)"\s+'
    r'(?P<status>\d{3})\s+(?P<bytes>\S+)'
    r'(?:\s+"(?P<referrer>[^"]*)"\s+"(?P<user_agent>[^"]*)")?'
    r'(?:\s+(?P<response_time>[\d.]+))?'
)

WEBLOG_PATTERN = re.compile(
    r'(?P<ip>\S+)\s+-\s+(?P<user>\S+)\s+'
    r'\[(?P<timestamp>[^\]]+)\]\s+'
    r'"(?P<method>\S+)\s+(?P<uri>\S+)\s+(?P<protocol>[^"]+)"\s+'
    r'(?P<status>\d{3})\s+(?P<bytes>\S+)'
    r'(?:\s+"(?P<referrer>[^"]*)"\s+"(?P<user_agent>[^"]*)")?'
)

WINDOWS_CHANNEL_PATTERN = re.compile(
    r"<Event\s+xmlns=['\"](?P<xmlns>[^'\"]+)['\"]>"
)

MONTH_MAP = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}

SEVERITY_MAP_WINDOWS = {
    "0": "critical", "1": "critical", "2": "critical",
    "3": "high", "4": "medium", "5": "low", "6": "info", "7": "info",
    "0x1": "critical", "0x2": "critical", "0x3": "critical",
    "0x4": "high", "0x5": "medium", "0x6": "low", "0x7": "info",
}

WINDOWS_AUTH_SUCCESS_IDS = {4624}
WINDOWS_AUTH_FAILURE_IDS = {4625}
WINDOWS_PROCESS_CREATE_IDS = {4688}
WINDOWS_ACCOUNT_LOCKED_IDS = {4740}
WINDOWS_PRIVILEGE_USE_IDS = {4672}

WINDOWS_AUTH_FAILURE_IDS_set = {4625}


class EventParser:

    def parse_linux_auth_log(self, raw_log: str) -> dict[str, Any]:
        parsed: dict[str, Any] = {
            "source": "auth_system",
            "event_type": "authentication",
            "raw_log": raw_log.strip(),
            "metadata": {},
        }

        syslog_match = SYSLOG_PATTERN.match(raw_log.strip())
        if syslog_match:
            groups = syslog_match.groupdict()
            parsed["hostname"] = groups.get("hostname", "")
            parsed["program"] = groups.get("program", "")
            parsed["pid"] = groups.get("pid")
            message = groups.get("message", "")
            parsed["metadata"]["syslog"] = groups

            timestamp = self._parse_syslog_timestamp(
                groups.get("month", ""),
                groups.get("day", ""),
                groups.get("time", ""),
            )
            if timestamp:
                parsed["timestamp"] = timestamp

            ssh_match = SSH_AUTH_PATTERN.search(message)
            if ssh_match:
                ssh_groups = ssh_match.groupdict()
                parsed["event_type"] = "authentication"
                parsed["user_name"] = ssh_groups.get("user", "")
                parsed["source_ip"] = ssh_groups.get("ip", "")
                parsed["metadata"]["auth_method"] = ssh_groups.get("method", "")
                parsed["metadata"]["auth_status"] = ssh_groups.get("status", "").lower()
                parsed["metadata"]["port"] = ssh_groups.get("port")
                if ssh_groups.get("status", "").lower() == "failed":
                    parsed["severity"] = "medium"
                else:
                    parsed["severity"] = "info"
                return parsed

            pam_match = PAM_PATTERN.search(message)
            if pam_match:
                pam_groups = pam_match.groupdict()
                parsed["event_type"] = "authentication"
                parsed["user_name"] = pam_groups.get("user", "")
                parsed["source_ip"] = pam_groups.get("rhost", "")
                parsed["metadata"]["auth_result"] = pam_groups.get("result", "")
                if pam_groups.get("result") == "failure":
                    parsed["severity"] = "medium"
                else:
                    parsed["severity"] = "info"
                return parsed

            sudo_match = SUDO_PATTERN.search(message)
            if sudo_match:
                sudo_groups = sudo_match.groupdict()
                parsed["event_type"] = "privilege_escalation"
                parsed["user_name"] = sudo_groups.get("user", "")
                parsed["metadata"]["run_as"] = sudo_groups.get("runas", "")
                parsed["metadata"]["command"] = sudo_groups.get("command", "")
                parsed["severity"] = "low"
                return parsed

            parsed["event_type"] = "system"
            parsed["description"] = message
            parsed["severity"] = "info"
            return parsed

        parsed["event_type"] = "unknown"
        parsed["description"] = raw_log.strip()
        parsed["severity"] = "info"
        return parsed

    def parse_windows_event(self, raw_log: str) -> dict[str, Any]:
        parsed: dict[str, Any] = {
            "source": "auth_system",
            "event_type": "system",
            "raw_log": raw_log.strip(),
            "metadata": {},
        }

        raw_log = raw_log.strip()

        try:
            event_data = json.loads(raw_log)
            return self._parse_windows_dict(event_data)
        except (json.JSONDecodeError, TypeError):
            pass

        if raw_log.startswith("{") and "EventID" in raw_log:
            try:
                event_data = json.loads(raw_log)
                return self._parse_windows_dict(event_data)
            except (json.JSONDecodeError, TypeError):
                pass

        if "<Event" in raw_log:
            return self._parse_windows_xml(raw_log)

        parsed["event_type"] = "unknown"
        parsed["description"] = raw_log
        parsed["severity"] = "info"
        return parsed

    def _parse_windows_dict(self, data: dict) -> dict[str, Any]:
        parsed: dict[str, Any] = {
            "source": "auth_system",
            "raw_log": json.dumps(data),
            "metadata": {},
        }

        event_id = data.get("EventID") or data.get("event_id") or data.get("EventId")
        channel = data.get("Channel") or data.get("ChannelName") or data.get("channel")
        provider = data.get("Provider") or data.get("ProviderName") or data.get("provider")
        level = data.get("Level") or data.get("LevelDisplayName") or data.get("level")
        hostname = data.get("Computer") or data.get("ComputerName") or data.get("computer")
        timestamp_str = data.get("TimeCreated") or data.get("TimeGenerated") or data.get("time_created")

        if isinstance(event_id, str):
            event_id = int(event_id) if event_id.isdigit() else event_id
        parsed["event_id"] = str(event_id) if event_id else None
        parsed["hostname"] = str(hostname) if hostname else ""
        parsed["metadata"]["channel"] = str(channel) if channel else ""
        parsed["metadata"]["provider"] = str(provider) if provider else ""
        parsed["metadata"]["level"] = str(level) if level else ""

        severity_key = str(level) if level else ""
        parsed["severity"] = SEVERITY_MAP_WINDOWS.get(severity_key, "info")

        if timestamp_str:
            ts = self._parse_windows_timestamp(str(timestamp_str))
            if ts:
                parsed["timestamp"] = ts

        event_data_fields = data.get("EventData") or data.get("EventData") or data.get("event_data")
        if isinstance(event_data_fields, dict):
            parsed["metadata"]["event_data"] = event_data_fields
        elif isinstance(event_data_fields, list):
            ed_dict: dict[str, str] = {}
            for item in event_data_fields:
                if isinstance(item, dict):
                    name = item.get("Name") or item.get("name", "")
                    value = item.get("Value") or item.get("value", "")
                    ed_dict[str(name)] = str(value)
            parsed["metadata"]["event_data"] = ed_dict

        target_data = parsed["metadata"].get("event_data", {})
        if isinstance(target_data, dict):
            if event_id in WINDOWS_AUTH_SUCCESS_IDS:
                parsed["event_type"] = "authentication"
                parsed["user_name"] = target_data.get("TargetUserName", "")
                parsed["source_ip"] = target_data.get("IpAddress", "")
                parsed["metadata"]["auth_status"] = "success"
                parsed["metadata"]["logon_type"] = target_data.get("LogonType", "")
                parsed["severity"] = "info"
            elif event_id in WINDOWS_AUTH_FAILURE_IDS:
                parsed["event_type"] = "authentication"
                parsed["user_name"] = target_data.get("TargetUserName", "")
                parsed["source_ip"] = target_data.get("IpAddress", "")
                parsed["metadata"]["auth_status"] = "failure"
                parsed["metadata"]["failure_reason"] = target_data.get("Status", "")
                parsed["severity"] = "medium"
            elif event_id in WINDOWS_PROCESS_CREATE_IDS:
                parsed["event_type"] = "process_creation"
                parsed["user_name"] = target_data.get("SubjectUserName", "")
                parsed["metadata"]["process_name"] = target_data.get("NewProcessName", "")
                parsed["metadata"]["process_command_line"] = target_data.get("CommandLine", "")
                parsed["metadata"]["parent_process"] = target_data.get("ParentProcessName", "")
                parsed["severity"] = "info"
            elif event_id in WINDOWS_ACCOUNT_LOCKED_IDS:
                parsed["event_type"] = "account_management"
                parsed["user_name"] = target_data.get("TargetUserName", "")
                parsed["metadata"]["lockout_reason"] = "account_locked_out"
                parsed["severity"] = "high"
            elif event_id in WINDOWS_PRIVILEGE_USE_IDS:
                parsed["event_type"] = "privilege_escalation"
                parsed["user_name"] = target_data.get("SubjectUserName", "")
                parsed["severity"] = "low"
            else:
                parsed["event_type"] = "system"
                parsed["severity"] = "info"
        else:
            parsed["event_type"] = "system"
            parsed["severity"] = "info"

        return parsed

    def _parse_windows_xml(self, xml_str: str) -> dict[str, Any]:
        import xml.etree.ElementTree as ET

        parsed: dict[str, Any] = {
            "source": "auth_system",
            "raw_log": xml_str,
            "metadata": {},
        }

        try:
            root = ET.fromstring(xml_str)
        except ET.ParseError:
            parsed["event_type"] = "unknown"
            parsed["severity"] = "info"
            return parsed

        ns_match = WINDOWS_CHANNEL_PATTERN.search(xml_str)
        ns = ""
        if ns_match:
            xmlns = ns_match.group("xmlns")
            ns = xmlns.split("/")[-1] if "/" in xmlns else ""

        def find_text(tag: str) -> str | None:
            elem = root.find(f".//{tag}")
            if elem is not None and elem.text:
                return elem.text.strip()
            return None

        event_id_str = find_text("EventID")
        if event_id_str and event_id_str.isdigit():
            parsed["event_id"] = event_id_str
            event_id = int(event_id_str)
        else:
            event_id = 0

        parsed["hostname"] = find_text("Computer") or ""
        parsed["metadata"]["channel"] = find_text("Channel") or ""
        parsed["metadata"]["provider"] = find_text("Provider") or ""
        parsed["metadata"]["level"] = find_text("Level") or ""
        parsed["severity"] = SEVERITY_MAP_WINDOWS.get(parsed["metadata"]["level"], "info")

        time_created = find_text("TimeCreated")
        if time_created:
            ts = self._parse_windows_timestamp(time_created)
            if ts:
                parsed["timestamp"] = ts

        event_data_elem = root.find(".//EventData")
        target_data: dict[str, str] = {}
        if event_data_elem is not None:
            for data_elem in event_data_elem.findall("Data"):
                name = data_elem.get("Name", "")
                value = data_elem.text or ""
                target_data[name] = value.strip()
        parsed["metadata"]["event_data"] = target_data

        if event_id in WINDOWS_AUTH_SUCCESS_IDS:
            parsed["event_type"] = "authentication"
            parsed["user_name"] = target_data.get("TargetUserName", "")
            parsed["source_ip"] = target_data.get("IpAddress", "")
            parsed["metadata"]["auth_status"] = "success"
        elif event_id in WINDOWS_AUTH_FAILURE_IDS:
            parsed["event_type"] = "authentication"
            parsed["user_name"] = target_data.get("TargetUserName", "")
            parsed["source_ip"] = target_data.get("IpAddress", "")
            parsed["metadata"]["auth_status"] = "failure"
            parsed["severity"] = "medium"
        elif event_id in WINDOWS_PROCESS_CREATE_IDS:
            parsed["event_type"] = "process_creation"
            parsed["user_name"] = target_data.get("SubjectUserName", "")
            parsed["metadata"]["process_name"] = target_data.get("NewProcessName", "")
            parsed["metadata"]["process_command_line"] = target_data.get("CommandLine", "")
        elif event_id in WINDOWS_ACCOUNT_LOCKED_IDS:
            parsed["event_type"] = "account_management"
            parsed["user_name"] = target_data.get("TargetUserName", "")
            parsed["severity"] = "high"
        else:
            parsed["event_type"] = "system"

        return parsed

    def parse_firewall_log(self, raw_log: str) -> dict[str, Any]:
        parsed: dict[str, Any] = {
            "source": "firewall",
            "event_type": "network",
            "raw_log": raw_log.strip(),
            "metadata": {},
        }

        raw_log = raw_log.strip()

        try:
            data = json.loads(raw_log)
            return self._parse_firewall_json(data, parsed)
        except (json.JSONDecodeError, TypeError):
            pass

        if "SYN" in raw_log or "ACK" in raw_log or "DROP" in raw_log or "ACCEPT" in raw_log:
            return self._parse_iptables_log(raw_log, parsed)

        parts = raw_log.split()
        if len(parts) >= 3:
            parsed["metadata"]["tokens"] = parts

        if re.match(r"\d+\.\d+\.\d+\.\d+", parts[0] if parts else ""):
            parsed["source_ip"] = parts[0]
            if len(parts) >= 2 and re.match(r"\d+\.\d+\.\d+\.\d+", parts[1]):
                parsed["destination_ip"] = parts[1]

        if "DENY" in raw_log.upper() or "DROP" in raw_log.upper() or "BLOCK" in raw_log.upper():
            parsed["severity"] = "low"
            parsed["metadata"]["action"] = "blocked"
        elif "ALLOW" in raw_log.upper() or "ACCEPT" in raw_log.upper():
            parsed["severity"] = "info"
            parsed["metadata"]["action"] = "allowed"
        else:
            parsed["severity"] = "info"

        port_match = re.search(r"dpt=(\d+)", raw_log)
        if port_match:
            parsed["metadata"]["destination_port"] = port_match.group(1)

        proto_match = re.search(r"PROTO=(\w+)", raw_log)
        if proto_match:
            parsed["metadata"]["protocol"] = proto_match.group(1)

        return parsed

    def _parse_firewall_json(self, data: dict, parsed: dict) -> dict[str, Any]:
        parsed["source_ip"] = data.get("src") or data.get("source_ip") or data.get("src_ip", "")
        parsed["destination_ip"] = data.get("dst") or data.get("dest_ip") or data.get("destination_ip", "")
        parsed["hostname"] = data.get("hostname") or data.get("host", "")
        parsed["metadata"]["action"] = data.get("action", "")
        parsed["metadata"]["protocol"] = data.get("protocol") or data.get("proto", "")
        parsed["metadata"]["source_port"] = str(data.get("sport") or data.get("src_port", ""))
        parsed["metadata"]["destination_port"] = str(data.get("dport") or data.get("dst_port", ""))
        parsed["metadata"]["rule"] = data.get("rule") or data.get("rule_id", "")
        parsed["metadata"]["bytes"] = data.get("bytes", "")
        parsed["metadata"]["packets"] = data.get("packets", "")

        ts = data.get("timestamp") or data.get("time") or data.get("@timestamp")
        if ts:
            try:
                parsed["timestamp"] = datetime.fromisoformat(str(ts).replace("Z", "+00:00"))
            except ValueError:
                pass

        action = str(parsed["metadata"].get("action", "")).lower()
        if action in ("deny", "drop", "block", "reject"):
            parsed["severity"] = "low"
        elif action in ("accept", "allow"):
            parsed["severity"] = "info"
        else:
            parsed["severity"] = "info"

        return parsed

    def _parse_iptables_log(self, raw_log: str, parsed: dict) -> dict[str, Any]:
        src_match = re.search(r"SRC=(\S+)", raw_log)
        dst_match = re.search(r"DST=(\S+)", raw_log)
        proto_match = re.search(r"PROTO=(\S+)", raw_log)
        spt_match = re.search(r"SPT=(\d+)", raw_log)
        dpt_match = re.search(r"DPT=(\d+)", raw_log)

        if src_match:
            parsed["source_ip"] = src_match.group(1)
        if dst_match:
            parsed["destination_ip"] = dst_match.group(1)
        if proto_match:
            parsed["metadata"]["protocol"] = proto_match.group(1)
        if spt_match:
            parsed["metadata"]["source_port"] = spt_match.group(1)
        if dpt_match:
            parsed["metadata"]["destination_port"] = dpt_match.group(1)

        if "DROP" in raw_log:
            parsed["metadata"]["action"] = "drop"
            parsed["severity"] = "low"
        elif "REJECT" in raw_log:
            parsed["metadata"]["action"] = "reject"
            parsed["severity"] = "low"
        elif "ACCEPT" in raw_log:
            parsed["metadata"]["action"] = "accept"
            parsed["severity"] = "info"

        hostname_match = re.search(r"kernel:\s+\[[\d.]+\]\s+(\S+)", raw_log)
        if hostname_match:
            parsed["hostname"] = hostname_match.group(1)

        prefix_match = re.search(r"kernel:\s+\[[\d.]+\]\s+(\S+)\s*:", raw_log)
        if prefix_match:
            parsed["metadata"]["iptables_prefix"] = prefix_match.group(1)

        return parsed

    def parse_webserver_log(self, raw_log: str) -> dict[str, Any]:
        parsed: dict[str, Any] = {
            "source": "webserver",
            "event_type": "web_request",
            "raw_log": raw_log.strip(),
            "metadata": {},
        }

        match = WEBLOG_COMBINED.match(raw_log.strip()) or WEBLOG_PATTERN.match(raw_log.strip())
        if not match:
            parsed["event_type"] = "unknown"
            parsed["severity"] = "info"
            return parsed

        groups = match.groupdict()
        parsed["source_ip"] = groups.get("ip", "")
        parsed["user_name"] = groups.get("user", "") if groups.get("user") != "-" else ""
        parsed["metadata"]["method"] = groups.get("method", "")
        parsed["metadata"]["uri"] = groups.get("uri", "")
        parsed["metadata"]["protocol"] = groups.get("protocol", "")
        parsed["metadata"]["status_code"] = groups.get("status", "")
        parsed["metadata"]["bytes"] = groups.get("bytes", "")
        parsed["metadata"]["referrer"] = groups.get("referrer", "")
        parsed["metadata"]["user_agent"] = groups.get("user_agent", "")
        if groups.get("response_time"):
            parsed["metadata"]["response_time"] = groups["response_time"]

        ts_str = groups.get("timestamp", "")
        if ts_str:
            ts = self._parse_apache_timestamp(ts_str)
            if ts:
                parsed["timestamp"] = ts

        status_code = int(groups.get("status", "0"))
        if status_code >= 500:
            parsed["severity"] = "medium"
            parsed["metadata"]["status_category"] = "server_error"
        elif status_code == 404:
            parsed["severity"] = "info"
            parsed["metadata"]["status_category"] = "not_found"
        elif status_code >= 400:
            parsed["severity"] = "low"
            parsed["metadata"]["status_category"] = "client_error"
        elif status_code >= 300:
            parsed["severity"] = "info"
            parsed["metadata"]["status_category"] = "redirect"
        else:
            parsed["severity"] = "info"
            parsed["metadata"]["status_category"] = "success"

        suspicious_patterns = [
            (r"(\.\.\/|\.\.\\)", "path_traversal"),
            (r"(union\s+select|insert\s+into|drop\s+table|--)", "sql_injection"),
            (r"(<script|javascript:|onerror=|onload=)", "xss_attempt"),
            (r"(\/etc\/passwd|\/etc\/shadow)", "file_inclusion"),
            (r"(cmd\.exe|powershell|/bin/sh|/bin/bash)", "command_injection"),
        ]
        uri = groups.get("uri", "")
        ua = groups.get("user_agent", "")
        check_string = f"{uri} {ua}".lower()
        for pattern, attack_type in suspicious_patterns:
            if re.search(pattern, check_string, re.IGNORECASE):
                parsed["severity"] = "high"
                parsed["metadata"]["suspicious_activity"] = attack_type
                break

        return parsed

    def parse_json_log(self, raw_log: str) -> dict[str, Any]:
        parsed: dict[str, Any] = {
            "source": "application",
            "event_type": "application",
            "raw_log": raw_log.strip(),
            "metadata": {},
        }

        try:
            data = json.loads(raw_log.strip())
        except (json.JSONDecodeError, TypeError):
            parsed["event_type"] = "unknown"
            parsed["description"] = raw_log.strip()
            parsed["severity"] = "info"
            return parsed

        if not isinstance(data, dict):
            parsed["description"] = raw_log.strip()
            parsed["severity"] = "info"
            return parsed

        hostname_fields = ["hostname", "host", "computer_name", "host_name", "server"]
        for field in hostname_fields:
            if field in data and data[field]:
                parsed["hostname"] = str(data[field])
                break

        ip_fields = ["source_ip", "src_ip", "src", "client_ip", "remote_addr", "remote_ip"]
        for field in ip_fields:
            if field in data and data[field]:
                parsed["source_ip"] = str(data[field])
                break

        dest_ip_fields = ["destination_ip", "dest_ip", "dst", "server_ip"]
        for field in dest_ip_fields:
            if field in data and data[field]:
                parsed["destination_ip"] = str(data[field])
                break

        user_fields = ["user", "username", "user_name", "account", "actor", "subject"]
        for field in user_fields:
            if field in data and data[field]:
                parsed["user_name"] = str(data[field])
                break

        ts_fields = ["timestamp", "time", "@timestamp", "datetime", "ts", "event_time", "created"]
        for field in ts_fields:
            if field in data and data[field]:
                try:
                    parsed["timestamp"] = datetime.fromisoformat(
                        str(data[field]).replace("Z", "+00:00")
                    )
                except (ValueError, TypeError):
                    pass
                break

        severity_fields = ["severity", "level", "log_level", "priority"]
        for field in severity_fields:
            if field in data and data[field]:
                raw_severity = str(data[field]).lower()
                parsed["severity"] = self._normalize_severity(raw_severity)
                break
        else:
            parsed["severity"] = "info"

        type_fields = ["event_type", "type", "event", "category", "log_type"]
        for field in type_fields:
            if field in data and data[field]:
                parsed["event_type"] = str(data[field])
                break

        event_id_fields = ["event_id", "eventid", "event_id_code", "code"]
        for field in event_id_fields:
            if field in data and data[field]:
                parsed["event_id"] = str(data[field])
                break

        desc_fields = ["message", "description", "msg", "text", "log_message"]
        for field in desc_fields:
            if field in data and data[field]:
                parsed["description"] = str(data[field])
                break

        metadata = {}
        known_fields = set(hostname_fields + ip_fields + dest_ip_fields + user_fields +
                           ts_fields + severity_fields + type_fields + event_id_fields + desc_fields)
        for key, value in data.items():
            if key not in known_fields:
                metadata[key] = value
        parsed["metadata"] = metadata

        return parsed

    def normalize_event(self, parsed: dict, source: str) -> dict[str, Any]:
        normalized: dict[str, Any] = {
            "timestamp": parsed.get("timestamp") or datetime.now(timezone.utc),
            "hostname": parsed.get("hostname", ""),
            "source": source,
            "severity": parsed.get("severity", "info"),
            "event_id": parsed.get("event_id"),
            "event_type": parsed.get("event_type", "unknown"),
            "description": parsed.get("description", ""),
            "user_name": parsed.get("user_name") or None,
            "source_ip": parsed.get("source_ip") or None,
            "destination_ip": parsed.get("destination_ip") or None,
            "raw_log": parsed.get("raw_log", ""),
            "metadata": parsed.get("metadata", {}),
            "processed": False,
        }

        if isinstance(normalized["timestamp"], str):
            try:
                normalized["timestamp"] = datetime.fromisoformat(
                    normalized["timestamp"].replace("Z", "+00:00")
                )
            except ValueError:
                normalized["timestamp"] = datetime.now(timezone.utc)

        if isinstance(normalized["timestamp"], datetime):
            if normalized["timestamp"].tzinfo is None:
                normalized["timestamp"] = normalized["timestamp"].replace(tzinfo=timezone.utc)

        normalized["severity"] = self._normalize_severity(normalized["severity"])

        source_map = {
            "agent": "agent",
            "firewall": "firewall",
            "ids": "ids",
            "ips": "ips",
            "webserver": "webserver",
            "application": "application",
            "auth_system": "auth_system",
        }
        normalized["source"] = source_map.get(source, "other")

        return normalized

    def _parse_syslog_timestamp(
        self, month_str: str, day_str: str, time_str: str
    ) -> datetime | None:
        month = MONTH_MAP.get(month_str)
        if month is None:
            return None
        try:
            day = int(day_str)
            parts = time_str.split(":")
            hour, minute, second = int(parts[0]), int(parts[1]), int(parts[2])
            now = datetime.now(timezone.utc)
            return now.replace(month=month, day=day, hour=hour, minute=minute, second=second, microsecond=0)
        except (ValueError, IndexError):
            return None

    def _parse_windows_timestamp(self, ts_str: str) -> datetime | None:
        cleaned = ts_str.strip()
        formats = [
            "%Y-%m-%dT%H:%M:%S.%fZ",
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%dT%H:%M:%S.%f%z",
            "%Y-%m-%dT%H:%M:%S%z",
            "%m/%d/%Y %I:%M:%S %p",
            "%m/%d/%Y %H:%M:%S",
            "%Y-%m-%d %H:%M:%S",
        ]
        for fmt in formats:
            try:
                dt = datetime.strptime(cleaned, fmt)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt
            except ValueError:
                continue
        return None

    def _parse_apache_timestamp(self, ts_str: str) -> datetime | None:
        formats = [
            "%d/%b/%Y:%H:%M:%S %z",
            "%d/%b/%Y:%H:%M:%S",
        ]
        for fmt in formats:
            try:
                dt = datetime.strptime(ts_str, fmt)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt
            except ValueError:
                continue
        return None

    def _normalize_severity(self, raw: str) -> str:
        raw_lower = str(raw).lower().strip()
        severity_map = {
            "critical": "critical",
            "crit": "critical",
            "fatal": "critical",
            "emergency": "critical",
            "emerg": "critical",
            "high": "high",
            "err": "high",
            "error": "high",
            "warning": "medium",
            "warn": "medium",
            "medium": "medium",
            "med": "medium",
            "notice": "low",
            "low": "low",
            "info": "info",
            "informational": "info",
            "debug": "info",
            "trace": "info",
        }
        return severity_map.get(raw_lower, "info")
