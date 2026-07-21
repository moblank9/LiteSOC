"""Monitors network connections for suspicious activity."""

import logging
import socket
import threading
import time
from datetime import datetime

import psutil

logger = logging.getLogger(__name__)

SUSPICIOUS_PORTS = {
    4444: "metasploit default",
    5555: "android debug / reverse shell",
    6667: "IRC (common malware C2)",
    6668: "IRC (common malware C2)",
    6669: "IRC (common malware C2)",
    31337: "Back Orifice",
    1234: "common trojan",
    31337: "Back Orifice",
    23: "telnet",
    2323: "telnet alt",
    445: "SMB",
    135: "RPC",
    139: "NetBIOS",
    5900: "VNC",
    5901: "VNC",
    3389: "RDP",
    5800: "VNC HTTP",
    1080: "SOCKS proxy",
    9050: "Tor",
    8333: "Bitcoin",
    3333: "Bitcoin alt",
    8888: "alt HTTP / miner",
    14444: "mining pool",
    45560: "mining pool",
    14433: "mining pool",
    45700: "mining pool",
}

KNOWN_SAFE_PORTS = {
    22: "SSH",
    80: "HTTP",
    443: "HTTPS",
    53: "DNS",
    67: "DHCP",
    68: "DHCP",
    123: "NTP",
    8080: "alt HTTP",
    8443: "alt HTTPS",
}

SUSPICIOUS_OUTBOUND_PORTS = {4444, 5555, 6667, 6668, 6669, 31337, 1234, 23, 2323}


class NetworkMonitor:
    """Tracks network connections and detects anomalies."""

    def __init__(self, config: dict, api_client):
        self.config = config
        self.api = api_client
        self._monitoring_config = config.get("monitoring", {})
        self._known_connections: dict[str, dict] = {}
        self._running = False
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._connection_stats: dict[str, int] = {}

    def start(self):
        """Begin network monitoring."""
        self._snapshot_connections()
        self._running = True
        self._thread = threading.Thread(
            target=self._monitor_loop, name="network-monitor", daemon=True
        )
        self._thread.start()
        logger.info("Network monitor started")

    def stop(self):
        """Stop network monitoring."""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        logger.info("Network monitor stopped")

    def _snapshot_connections(self):
        """Take an initial snapshot of all network connections."""
        try:
            for conn in psutil.net_connections(kind="inet"):
                key = self._conn_key(conn)
                self._known_connections[key] = {
                    "laddr": f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else "",
                    "raddr": f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else "",
                    "status": str(conn.status),
                    "pid": conn.pid,
                    "first_seen": datetime.now().isoformat(),
                }
        except psutil.AccessDenied:
            logger.warning("Access denied for initial connection snapshot")
        except Exception as exc:
            logger.error("Failed to snapshot connections: %s", exc)

    def _monitor_loop(self):
        """Continuously scan for new network connections."""
        interval = self.config.get("agent", {}).get("metrics_interval", 15)
        while self._running:
            try:
                self._scan_connections()
            except Exception as exc:
                logger.error("Network monitor error: %s", exc)
            time.sleep(interval)

    def _scan_connections(self):
        """Scan current connections against known state."""
        if not self._monitoring_config.get("monitor_network_connections", True):
            return

        events = []
        current_keys = set()
        whitelist = set(self._monitoring_config.get("process_whitelist", []))

        try:
            current_conns = list(psutil.net_connections(kind="inet"))
        except psutil.AccessDenied:
            logger.debug("Access denied reading network connections")
            return

        for conn in current_conns:
            key = self._conn_key(conn)
            current_keys.add(key)

            if key not in self._known_connections:
                event = self._handle_new_connection(conn, whitelist)
                if event:
                    events.append(event)

        departed = set(self._known_connections.keys()) - current_keys
        for key in departed:
            del self._known_connections[key]

        if events:
            self._send_events(events)

    def _handle_new_connection(self, conn, whitelist: set) -> dict | None:
        """Analyze a new connection for suspicious characteristics."""
        raddr = f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else ""
        laddr = f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else ""
        status = str(conn.status)
        pid = conn.pid

        if not raddr:
            return None

        process_name = self._get_process_name(pid)
        remote_port = conn.raddr.port if conn.raddr else 0
        local_port = conn.laddr.port if conn.laddr else 0

        remote_ip = conn.raddr.ip if conn.raddr else ""
        is_outbound = self._is_outbound_connection(conn)

        severity = "info"
        event_type = "new_connection"
        message = f"New connection: {laddr} -> {raddr} ({status})"

        if remote_port in SUSPICIOUS_PORTS:
            severity = "high"
            event_type = "suspicious_port_connection"
            reason = SUSPICIOUS_PORTS[remote_port]
            message = f"Connection to suspicious port {remote_port} ({reason}): {laddr} -> {raddr}"

        if is_outbound and remote_port in SUSPICIOUS_OUTBOUND_PORTS:
            severity = "high"
            event_type = "suspicious_outbound_connection"
            message = f"Outbound connection to suspicious port {remote_port}: {laddr} -> {raddr}"

        if remote_ip and self._is_private_ip(remote_ip) is False and is_outbound:
            if process_name and process_name not in whitelist:
                severity = max(severity, "warning")
                event_type = "unexpected_outbound"
                message = f"Unexpected outbound connection from {process_name}: {laddr} -> {raddr}"

        if remote_port == 0:
            return None

        event = {
            "timestamp": datetime.now().isoformat(),
            "event_type": event_type,
            "severity": severity,
            "source": "network_monitor",
            "local_address": laddr,
            "remote_address": raddr,
            "remote_ip": remote_ip,
            "remote_port": remote_port,
            "status": status,
            "pid": pid,
            "process_name": process_name,
            "is_outbound": is_outbound,
            "message": message,
        }

        with self._lock:
            self._known_connections[self._conn_key(conn)] = {
                "laddr": laddr,
                "raddr": raddr,
                "status": status,
                "pid": pid,
                "first_seen": datetime.now().isoformat(),
            }

        if severity in ("high", "critical"):
            return event
        if event_type in ("suspicious_port_connection", "suspicious_outbound_connection"):
            return event
        if event_type == "unexpected_outbound":
            return event

        return None

    def _conn_key(self, conn) -> str:
        """Create a unique key for a connection."""
        laddr = f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else ":"
        raddr = f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else ":"
        return f"{laddr}->{raddr}:{conn.pid}"

    def _get_process_name(self, pid: int) -> str:
        """Look up the process name for a given PID."""
        if not pid:
            return ""
        try:
            proc = psutil.Process(pid)
            return proc.name()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return ""

    def _is_outbound_connection(self, conn) -> bool:
        """Determine if a connection is outbound."""
        if not conn.laddr or not conn.raddr:
            return False
        local_ip = conn.laddr.ip
        remote_ip = conn.raddr.ip
        if local_ip == "0.0.0.0" or local_ip == "::":
            return True
        if remote_ip == "127.0.0.1" or remote_ip == "::1":
            return False
        if local_ip == remote_ip:
            return False
        if self._is_private_ip(remote_ip):
            return False
        return True

    @staticmethod
    def _is_private_ip(ip: str) -> bool:
        """Check if an IP address is in a private range."""
        try:
            parts = ip.split(".")
            if len(parts) != 4:
                return False
            first = int(parts[0])
            second = int(parts[1])
            if first == 10:
                return True
            if first == 172 and 16 <= second <= 31:
                return True
            if first == 192 and second == 168:
                return True
            if first == 127:
                return True
            return False
        except (ValueError, IndexError):
            return False

    def get_connection_stats(self) -> dict:
        """Get summary statistics about network connections."""
        try:
            conns = psutil.net_connections(kind="inet")
        except (psutil.AccessDenied, Exception):
            return {}

        stats = {
            "total": len(conns),
            "by_status": {},
            "by_process": {},
            "outbound_count": 0,
            "suspicious_count": 0,
        }

        for conn in conns:
            status = str(conn.status)
            stats["by_status"][status] = stats["by_status"].get(status, 0) + 1

            proc_name = self._get_process_name(conn.pid) if conn.pid else "unknown"
            stats["by_process"][proc_name] = stats["by_process"].get(proc_name, 0) + 1

            if conn.raddr:
                port = conn.raddr.port
                if port in SUSPICIOUS_PORTS:
                    stats["suspicious_count"] += 1
                if self._is_outbound_connection(conn):
                    stats["outbound_count"] += 1

        return stats

    def _send_events(self, events: list[dict]):
        """Send network events to the server."""
        try:
            self.api.send_events(events)
            logger.debug("Sent %d network events to server", len(events))
        except Exception as exc:
            logger.error("Failed to send network events: %s", exc)
