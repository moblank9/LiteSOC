"""Monitors running processes for suspicious activity."""

import logging
import os
import threading
import time
from datetime import datetime

import psutil

logger = logging.getLogger(__name__)


class ProcessMonitor:
    """Tracks process lifecycle and detects anomalies."""

    def __init__(self, config: dict, api_client):
        self.config = config
        self.api = api_client
        self._monitoring_config = config.get("monitoring", {})
        self._known_pids: dict[int, dict] = {}
        self._running = False
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

    def start(self):
        """Begin monitoring processes."""
        self._snapshot_current_processes()
        self._running = True
        self._thread = threading.Thread(
            target=self._monitor_loop, name="process-monitor", daemon=True
        )
        self._thread.start()
        logger.info("Process monitor started with %d known processes", len(self._known_pids))

    def stop(self):
        """Stop the process monitor."""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        logger.info("Process monitor stopped")

    def _snapshot_current_processes(self):
        """Take an initial snapshot of all running processes."""
        suspicious = set(self._monitoring_config.get("suspicious_processes", []))
        for proc in psutil.process_iter(["pid", "name", "username", "cmdline", "create_time"]):
            try:
                info = proc.info
                pid = info["pid"]
                self._known_pids[pid] = {
                    "name": info["name"],
                    "username": info.get("username", ""),
                    "cmdline": " ".join(info.get("cmdline") or []),
                    "create_time": info.get("create_time", 0),
                    "first_seen": datetime.now().isoformat(),
                }
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

    def _monitor_loop(self):
        """Continuously monitor for new and suspicious processes."""
        interval = self.config.get("agent", {}).get("metrics_interval", 15)
        while self._running:
            try:
                self._scan_processes()
            except Exception as exc:
                logger.error("Process monitor error: %s", exc)
            time.sleep(interval)

    def _scan_processes(self):
        """Scan current processes against known state."""
        events = []
        suspicious = set(self._monitoring_config.get("suspicious_processes", []))
        current_pids = set()

        for proc in psutil.process_iter(
            ["pid", "name", "username", "cmdline", "create_time", "cpu_percent", "memory_percent"]
        ):
            try:
                info = proc.info
                pid = info["pid"]
                current_pids.add(pid)

                if pid not in self._known_pids:
                    event = self._handle_new_process(proc, info, suspicious)
                    if event:
                        events.append(event)
                else:
                    event = self._handle_existing_process(proc, info, suspicious)
                    if event:
                        events.append(event)

            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        disappeared = set(self._known_pids.keys()) - current_pids
        for pid in disappeared:
            del self._known_pids[pid]

        if events:
            self._send_events(events)

    def _handle_new_process(self, proc, info: dict, suspicious: set) -> dict | None:
        """Handle detection of a new process."""
        pid = info["pid"]
        name = info["name"]
        cmdline = " ".join(info.get("cmdline") or [])
        username = info.get("username", "")

        with self._lock:
            self._known_pids[pid] = {
                "name": name,
                "username": username,
                "cmdline": cmdline,
                "create_time": info.get("create_time", 0),
                "first_seen": datetime.now().isoformat(),
            }

        event = {
            "timestamp": datetime.now().isoformat(),
            "event_type": "process_new",
            "severity": "info",
            "source": "process_monitor",
            "process_name": name,
            "pid": pid,
            "username": username,
            "cmdline": cmdline[:500],
        }

        if name in suspicious:
            event["event_type"] = "suspicious_process_new"
            event["severity"] = "high"
            event["message"] = f"Suspicious process started: {name} (PID {pid})"
            return event

        binary_deleted = self._check_deleted_binary(proc)
        if binary_deleted:
            event["event_type"] = "deleted_binary_process"
            event["severity"] = "high"
            event["message"] = f"Process with deleted binary: {name} (PID {pid})"
            event["binary_path"] = binary_deleted
            return event

        if username == "root" and name not in self._monitoring_config.get("process_whitelist", []):
            event["severity"] = "warning"
            event["message"] = f"New root process: {name} (PID {pid})"
            return event

        return None

    def _handle_existing_process(self, proc, info: dict, suspicious: set) -> dict | None:
        """Check an existing process for anomalous behavior."""
        pid = info["pid"]
        name = info["name"]
        cpu = info.get("cpu_percent", 0) or 0
        mem = info.get("memory_percent", 0) or 0

        events = []

        if name in suspicious and cpu > 70:
            events.append(
                {
                    "timestamp": datetime.now().isoformat(),
                    "event_type": "cryptominer_suspect",
                    "severity": "critical",
                    "message": f"Possible cryptominer: {name} (PID {pid}) using {cpu}% CPU",
                    "source": "process_monitor",
                    "process_name": name,
                    "pid": pid,
                    "cpu_percent": cpu,
                    "memory_percent": mem,
                }
            )

        if cpu > 95:
            events.append(
                {
                    "timestamp": datetime.now().isoformat(),
                    "event_type": "high_cpu_process",
                    "severity": "warning",
                    "message": f"Process {name} (PID {pid}) using {cpu}% CPU",
                    "source": "process_monitor",
                    "process_name": name,
                    "pid": pid,
                    "cpu_percent": cpu,
                }
            )

        if mem > 50:
            events.append(
                {
                    "timestamp": datetime.now().isoformat(),
                    "event_type": "high_memory_process",
                    "severity": "warning",
                    "message": f"Process {name} (PID {pid}) using {mem}% memory",
                    "source": "process_monitor",
                    "process_name": name,
                    "pid": pid,
                    "memory_percent": mem,
                }
            )

        binary_deleted = self._check_deleted_binary(proc)
        if binary_deleted:
            events.append(
                {
                    "timestamp": datetime.now().isoformat(),
                    "event_type": "deleted_binary_running",
                    "severity": "high",
                    "message": f"Running process has deleted binary: {name} (PID {pid})",
                    "source": "process_monitor",
                    "process_name": name,
                    "pid": pid,
                    "binary_path": binary_deleted,
                }
            )

        return events[0] if events else None

    def _check_deleted_binary(self, proc) -> str | None:
        """Check if a process is running from a deleted binary."""
        try:
            exe = proc.exe()
            if exe and not os.path.exists(exe):
                return exe
        except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
            pass
        return None

    def get_process_tree(self, pid: int = 1, depth: int = 3) -> dict:
        """Get a process tree starting from a given PID."""
        try:
            root = psutil.Process(pid)
            tree = self._build_tree(root, depth, 0)
            return tree
        except psutil.NoSuchProcess:
            return {}

    def _build_tree(self, proc, max_depth: int, current_depth: int) -> dict:
        """Recursively build a process tree."""
        try:
            info = proc.as_dict(attrs=["pid", "name", "username", "cmdline", "status"])
            node = {
                "pid": info["pid"],
                "name": info["name"],
                "username": info.get("username", ""),
                "cmdline": " ".join(info.get("cmdline") or [])[:200],
                "status": info.get("status", ""),
                "children": [],
            }
            if current_depth < max_depth:
                for child in proc.children(recursive=False):
                    try:
                        node["children"].append(
                            self._build_tree(child, max_depth, current_depth + 1)
                        )
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
            return node
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            return {}

    def _send_events(self, events: list[dict]):
        """Send detected events to the server."""
        try:
            self.api.send_events(events)
            logger.debug("Sent %d process events to server", len(events))
        except Exception as exc:
            logger.error("Failed to send process events: %s", exc)
