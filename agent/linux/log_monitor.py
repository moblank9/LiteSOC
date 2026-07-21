"""Monitors log files for new entries and sends parsed events to the server."""

import logging
import os
import threading
import time
from pathlib import Path

from parsers import get_parser

logger = logging.getLogger(__name__)


class LogMonitor:
    """Watches configured log files and parses new entries."""

    def __init__(self, config: dict, api_client):
        self.config = config
        self.api = api_client
        self.watchers: dict[str, int] = {}
        self.parsers: dict[str, callable] = {}
        self._running = False
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

        for source in config.get("log_sources", []):
            if not source.get("enabled", True):
                continue
            path = source["path"]
            parser_type = source.get("parser", "syslog")
            self.parsers[path] = get_parser(parser_type)

    def start(self):
        """Initialize file positions for all monitored log sources."""
        for source in self.config.get("log_sources", []):
            if not source.get("enabled", True):
                continue
            path = source["path"]
            if not os.path.exists(path):
                logger.warning("Log file does not exist: %s", path)
                continue
            try:
                with open(path, "r") as f:
                    f.seek(0, os.SEEK_END)
                    position = f.tell()
                self.watchers[path] = position
                logger.info("Watching log file: %s (position %d)", path, position)
            except PermissionError:
                logger.error("No permission to read log file: %s", path)
            except OSError as exc:
                logger.error("Failed to open log file %s: %s", path, exc)

        self._running = True
        self._thread = threading.Thread(target=self._scan_loop, name="log-monitor", daemon=True)
        self._thread.start()
        logger.info("Log monitor started")

    def stop(self):
        """Stop the log monitoring thread."""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        logger.info("Log monitor stopped")

    def _scan_loop(self):
        """Continuously scan log files at the configured interval."""
        interval = self.config.get("agent", {}).get("log_scan_interval", 10)
        while self._running:
            try:
                self.scan_logs()
            except Exception as exc:
                logger.error("Error during log scan: %s", exc)
            time.sleep(interval)

    def scan_logs(self):
        """Check all monitored log files for new entries."""
        all_events = []

        for source in self.config.get("log_sources", []):
            if not source.get("enabled", True):
                continue
            path = source["path"]
            if path not in self.watchers:
                if os.path.exists(path):
                    try:
                        with open(path, "r") as f:
                            f.seek(0, os.SEEK_END)
                            self.watchers[path] = f.tell()
                    except (PermissionError, OSError):
                        continue
                else:
                    continue

            try:
                new_lines, new_position = self._read_new_lines(path, self.watchers[path])
            except (PermissionError, OSError) as exc:
                logger.debug("Cannot read %s: %s", path, exc)
                continue

            if not new_lines:
                continue

            with self._lock:
                self.watchers[path] = new_position

            parser = self.parsers.get(path)
            for line in new_lines:
                if not line.strip():
                    continue
                if parser:
                    event = parser(line)
                else:
                    event = self._default_parse(line, source)

                if event:
                    event["agent_id"] = self.config.get("_agent_id", "unknown")
                    event["log_source"] = source.get("name", path)
                    all_events.append(event)

        if all_events:
            self._send_events(all_events)

    def _read_new_lines(self, filepath: str, from_position: int) -> tuple[list[str], int]:
        """Read new lines from a file starting at from_position.

        Handles log rotation by detecting if the file shrunk.
        """
        try:
            current_size = os.path.getsize(filepath)
        except OSError:
            return [], from_position

        if current_size < from_position:
            logger.info("Log file rotated or truncated: %s", filepath)
            from_position = 0

        if current_size == from_position:
            return [], from_position

        lines = []
        try:
            with open(filepath, "r", errors="replace") as f:
                f.seek(from_position)
                for line in f:
                    lines.append(line.rstrip("\n"))
                new_position = f.tell()
            return lines, new_position
        except (PermissionError, OSError) as exc:
            logger.error("Failed to read %s: %s", filepath, exc)
            return [], from_position

    def _default_parse(self, line: str, source: dict) -> dict:
        """Fallback parser for unrecognized log types."""
        import socket
        from datetime import datetime

        return {
            "timestamp": datetime.now().isoformat(),
            "source": source.get("name", "unknown"),
            "hostname": socket.gethostname(),
            "process": "unknown",
            "pid": 0,
            "event_type": "log_entry",
            "message": line,
            "severity": "info",
            "username": None,
            "source_ip": None,
        }

    def _send_events(self, events: list[dict]):
        """Send parsed events to the server in batches."""
        batch_size = 50
        for i in range(0, len(events), batch_size):
            batch = events[i : i + batch_size]
            try:
                self.api.send_events(batch)
                logger.debug("Sent %d log events to server", len(batch))
            except Exception as exc:
                logger.error("Failed to send log events: %s", exc)
