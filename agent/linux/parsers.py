"""Log line parsers for various Linux log formats."""

import re
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

SYSLOG_RE = re.compile(
    r"^(?P<timestamp>\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})\s+"
    r"(?P<hostname>\S+)\s+"
    r"(?P<process>[^\[:\s]+)(?:\[(?P<pid>\d+)\])?:\s+"
    r"(?P<message>.+)$"
)

AUTH_RE = re.compile(
    r"^(?P<timestamp>\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})\s+"
    r"(?P<hostname>\S+)\s+"
    r"(?P<process>[^\[:\s]+)(?:\[(?P<pid>\d+)\])?:\s+"
    r"(?P<message>.+)$"
)

IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
USER_RE = re.compile(r"\b(?:for|user|from|account)\s+(\S+)", re.IGNORECASE)
PORT_RE = re.compile(r"port\s+(\d+)", re.IGNORECASE)

AUTH_EVENT_PATTERNS = [
    (r"(?:Failed|failure)\s+(?:password|authentication)", "auth_failure", "warning"),
    (r"(?:Accepted|successful)\s+(?:password|authentication|publickey)", "auth_success", "info"),
    (r"session\s+opened\s+for\s+user", "session_open", "info"),
    (r"session\s+closed\s+for\s+user", "session_close", "info"),
    (r"sudo:\s+.*COMMAND=", "sudo_command", "info"),
    (r"sudo:\s+.*authentication\s+failure", "sudo_failure", "warning"),
    (r"user\s+add|useradd", "user_created", "info"),
    (r"user\s+del|userdel", "user_deleted", "info"),
    (r"password\s+changed|passwd.*password\s+changed", "password_changed", "info"),
    (r"Failed\s+password.*from\s+(\S+)", "ssh_bruteforce_attempt", "high"),
    (r" Received disconnect.*from\s+(\S+)", "ssh_disconnect", "info"),
    (r"reverse\s+mapping\s+checking\s+getaddrinfo.*failed", "dns_resolution_failure", "warning"),
    (r"refused\s+connect\s+from", "connection_refused", "warning"),
    (r"_breakpoint_trap|PAM:.*account\s+locked", "account_issue", "warning"),
]

SYSLOG_EVENT_PATTERNS = [
    (r"kernel:\s+.*Out\s+of\s+memory", "oom_kill", "critical"),
    (r"kernel:\s+.*segfault", "segfault", "high"),
    (r"kernel:\s+.*USB\s+(?:Device|Storage)", "usb_event", "info"),
    (r"kernel:\s+.*firewall", "firewall_event", "info"),
    (r"systemd.*Started\s+.*", "service_started", "info"),
    (r"systemd.*Stopped\s+.*", "service_stopped", "info"),
    (r"systemd.*Failed\s+to\s+start", "service_failure", "warning"),
    (r"CRON.*CMD", "cron_execution", "info"),
    (r"kernel:\s+.*Blocked\s+connection", "firewall_block", "warning"),
    (r"sshd.*Received\s+disconnect", "ssh_disconnect", "info"),
    (r"kernel:\s+.*TCP\s+(?:SYN|FIN|RESET)", "kernel_network", "info"),
]

DMESG_EVENT_PATTERNS = [
    (r"USB\s+Storage\s+\d+\.\d+:\s+USB\s+device\s+found", "usb_plug", "info"),
    (r"usb\s+\d+-\d+:\s+new\s+.*device", "usb_plug", "info"),
    (r"Out\s+of\s+memory:\s+Kill", "oom_kill", "critical"),
    (r"segfault\s+at", "segfault", "high"),
    (r"general\s+protection\s+fault", "gpf", "high"),
    (r"hardware\s+error", "hardware_error", "high"),
    (r"EXT4-fs\s+error", "filesystem_error", "high"),
    (r"Buffer\s+I/O\s+error", "io_error", "high"),
    (r"audit:\s+.*avc:\s+.*denied", "selinux_denial", "warning"),
    (r"EDAC\s+.*error", "memory_error", "high"),
]


def extract_ip(text: str) -> str | None:
    """Extract an IPv4 address from text."""
    match = IP_RE.search(text)
    if match:
        ip = match.group(0)
        parts = ip.split(".")
        if all(0 <= int(p) <= 255 for p in parts):
            return ip
    return None


def extract_user(text: str) -> str | None:
    """Extract a username from text using common patterns."""
    match = USER_RE.search(text)
    if match:
        user = match.group(1)
        if user and user not in ("root:", "by", "for", "from"):
            return user
    return None


def determine_severity(event_type: str, details: str) -> str:
    """Determine event severity based on event type and details."""
    critical_events = {"oom_kill", "segfault", "gpf", "hardware_error"}
    high_events = {
        "auth_failure",
        "ssh_bruteforce_attempt",
        "filesystem_error",
        "io_error",
        "memory_error",
    }
    warning_events = {"sudo_failure", "connection_refused", "firewall_block", "service_failure"}

    if event_type in critical_events:
        return "critical"
    if event_type in high_events:
        return "high"
    if event_type in warning_events:
        return "warning"

    details_lower = details.lower()
    if "root" in details_lower or "sudo" in details_lower:
        return "warning"
    if any(word in details_lower for word in ("failed", "error", "denied", "refused")):
        return "warning"

    return "info"


def _match_patterns(text: str, patterns: list[tuple[str, str, str]]) -> tuple[str, str] | None:
    """Match text against a list of (regex, event_type, default_severity) tuples."""
    for pattern, event_type, severity in patterns:
        if re.search(pattern, text, re.IGNORECASE):
            return event_type, severity
    return None


def parse_auth_line(line: str) -> dict | None:
    """Parse a Linux auth.log line and return a structured event dict."""
    line = line.strip()
    if not line:
        return None

    match = AUTH_RE.match(line)
    if not match:
        return None

    timestamp_str = match.group("timestamp")
    hostname = match.group("hostname")
    process = match.group("process")
    pid = match.group("pid") or "0"
    message = match.group("message")

    result = _match_patterns(message, AUTH_EVENT_PATTERNS)
    if result is None:
        result = ("unknown_event", "info")

    event_type, base_severity = result
    severity = determine_severity(event_type, message)

    username = extract_user(message)
    source_ip = extract_ip(message)

    port_match = PORT_RE.search(message)
    port = int(port_match.group(1)) if port_match else None

    parsed_timestamp = _parse_timestamp(timestamp_str)

    event = {
        "timestamp": parsed_timestamp.isoformat() if parsed_timestamp else timestamp_str,
        "source": "auth",
        "hostname": hostname,
        "process": process,
        "pid": int(pid),
        "event_type": event_type,
        "message": message,
        "severity": severity,
        "username": username,
        "source_ip": source_ip,
        "source_port": port,
    }

    if "failed" in message.lower() and source_ip:
        event["event_type"] = "ssh_bruteforce_attempt"
        event["severity"] = "high"

    if process == "sudo":
        sudo_match = re.search(r"sudo:\s+(\S+)", message)
        if sudo_match:
            event["username"] = sudo_match.group(1)
        event["event_type"] = "sudo_command"
        if "authentication failure" in message.lower():
            event["event_type"] = "sudo_failure"
            event["severity"] = "warning"

    return event


def parse_syslog_line(line: str) -> dict | None:
    """Parse a standard syslog line."""
    line = line.strip()
    if not line:
        return None

    match = SYSLOG_RE.match(line)
    if not match:
        return None

    timestamp_str = match.group("timestamp")
    hostname = match.group("hostname")
    process = match.group("process")
    pid = match.group("pid") or "0"
    message = match.group("message")

    result = _match_patterns(line, SYSLOG_EVENT_PATTERNS)
    if result is None:
        event_type = "log_entry"
        severity = "info"
    else:
        event_type, severity = result

    severity = determine_severity(event_type, message)

    parsed_timestamp = _parse_timestamp(timestamp_str)

    return {
        "timestamp": parsed_timestamp.isoformat() if parsed_timestamp else timestamp_str,
        "source": "syslog",
        "hostname": hostname,
        "process": process,
        "pid": int(pid),
        "event_type": event_type,
        "message": message,
        "severity": severity,
        "username": extract_user(message),
        "source_ip": extract_ip(message),
    }


def parse_dmesg_line(line: str) -> dict | None:
    """Parse a dmesg line."""
    line = line.strip()
    if not line:
        return None

    timestamp_match = re.match(r"^\[\s*(\d+\.\d+)\]\s+(.+)$", line)
    if timestamp_match:
        kernel_time = float(timestamp_match.group(1))
        message = timestamp_match.group(2)
        timestamp_str = f"boot+{kernel_time:.3f}s"
    else:
        message = line
        timestamp_str = datetime.now().isoformat()
        kernel_time = 0

    result = _match_patterns(line, DMESG_EVENT_PATTERNS)
    if result is None:
        event_type = "kernel_message"
        severity = "info"
    else:
        event_type, severity = result

    severity = determine_severity(event_type, message)

    hostname = ""
    try:
        import socket
        hostname = socket.gethostname()
    except Exception:
        pass

    return {
        "timestamp": timestamp_str,
        "source": "dmesg",
        "hostname": hostname,
        "process": "kernel",
        "pid": 0,
        "event_type": event_type,
        "message": message,
        "severity": severity,
        "kernel_time": kernel_time,
        "username": extract_user(message),
        "source_ip": extract_ip(message),
    }


def _parse_timestamp(timestamp_str: str) -> datetime | None:
    """Parse a syslog-style timestamp into a datetime object."""
    now = datetime.now()
    try:
        parsed = datetime.strptime(f"{now.year} {timestamp_str}", "%Y %b %d %H:%M:%S")
        if parsed.month > now.month + 1:
            parsed = parsed.replace(year=now.year - 1)
        return parsed
    except ValueError:
        return None


PARSERS = {
    "linux_auth": parse_auth_line,
    "syslog": parse_syslog_line,
    "dmesg": parse_dmesg_line,
}


def get_parser(parser_type: str):
    """Get a parser function by type name."""
    return PARSERS.get(parser_type, parse_syslog_line)
