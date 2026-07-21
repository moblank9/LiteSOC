"""LiteSOC Windows Agent - Main entry point.

Runs as a Windows Service or console application.
Collects system metrics, monitors event logs, watches registry changes,
and reports to the LiteSOC backend server.
"""

import os
import sys
import time
import json
import signal
import logging
import threading
from pathlib import Path
from typing import Any

import yaml
import win32serviceutil
import win32service
import win32event
import servicemanager

from agent.collector import MetricsCollector
from agent.log_monitor import LogMonitor
from agent.registry_monitor import RegistryMonitor

logger = logging.getLogger("litesoc_agent")

CONFIG_PATH = Path(__file__).parent / "config.yaml"
STATE_PATH = Path(__file__).parent / "agent_state.json"

LOG_FORMAT = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
DATE_FORMAT = "%Y-%m-%dT%H:%M:%S"


class LiteSOCWindowsService(win32serviceutil.ServiceFramework):
    """Windows Service wrapper for the LiteSOC agent."""

    _svc_name_ = "LiteSOCAgent"
    _svc_display_name_ = "LiteSOC Security Agent"
    _svc_description_ = "LiteSOC endpoint detection and response agent for Windows."
    _svc_deps_ = ["EventLog"]

    def __init__(self, args: list[str]) -> None:
        super().__init__(args)
        self._stop_event = win32event.CreateEvent(None, 0, 0, None)
        self._running = False
        self._agent: AgentRunner | None = None

    def SvcStop(self) -> None:
        """Handle service stop request."""
        self.ReportServiceStatus(win32service.SERVICE_STOP_PENDING)
        logger.info("Service stop requested")
        self._running = False
        if self._agent:
            self._agent.stop()
        win32event.SetEvent(self._stop_event)

    def SvcDoRun(self) -> None:
        """Main service entry point."""
        servicemanager.LogMsg(
            servicemanager.EVENTLOG_INFORMATION_TYPE,
            servicemanager.PYS_SERVICE_STARTED,
            (self._svc_name_, ""),
        )
        self._running = True
        self._agent = AgentRunner.from_config(CONFIG_PATH)
        try:
            self._agent.start()
        except Exception as exc:
            logger.exception("Fatal error in agent: %s", exc)
            servicemanager.LogMsg(
                servicemanager.EVENTLOG_ERROR_TYPE,
                servicemanager.PYS_SERVICE_STOPPED,
                (self._svc_name_, str(exc)),
            )


class AgentRunner:
    """Core agent logic that manages collection loops and reporting."""

    def __init__(self, config: dict[str, Any]) -> None:
        self._config = config
        self._running = False
        self._agent_id = ""
        self._stop_event = threading.Event()

        server_cfg = config.get("server", {})
        agent_cfg = config.get("agent", {})

        self._server_url: str = server_cfg.get("url", "http://localhost:8000")
        self._api_key: str = server_cfg.get("api_key", "")
        self._verify_ssl: bool = server_cfg.get("verify_ssl", True)
        self._heartbeat_interval: int = agent_cfg.get("heartbeat_interval", 30)
        self._log_scan_interval: int = agent_cfg.get("log_scan_interval", 10)
        self._metrics_interval: int = agent_cfg.get("metrics_interval", 15)

        self._collector = MetricsCollector(config)
        self._log_monitor = LogMonitor(config)
        self._registry_monitor = RegistryMonitor(config)

        self._threads: list[threading.Thread] = []

    @classmethod
    def from_config(cls, config_path: Path) -> "AgentRunner":
        """Create an AgentRunner from a YAML config file."""
        with open(config_path, "r", encoding="utf-8") as f:
            config = yaml.safe_load(f) or {}
        return cls(config)

    @property
    def agent_id(self) -> str:
        return self._agent_id

    def _load_state(self) -> dict[str, Any]:
        """Load persisted agent state from disk."""
        if STATE_PATH.exists():
            try:
                with open(STATE_PATH, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, OSError):
                pass
        return {}

    def _save_state(self, state: dict[str, Any]) -> None:
        """Persist agent state to disk."""
        try:
            with open(STATE_PATH, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2)
        except OSError as exc:
            logger.warning("Failed to save agent state: %s", exc)

    def _api_request(self, method: str, endpoint: str, data: dict | None = None) -> dict[str, Any] | None:
        """Make an HTTP request to the backend server."""
        import requests
        from requests.adapters import HTTPAdapter
        from urllib3.util.retry import Retry

        url = f"{self._server_url.rstrip('/')}{endpoint}"
        session = requests.Session()
        session.headers.update({
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "User-Agent": "LiteSOC-WinAgent/1.0",
        })
        session.verify = self._verify_ssl

        retry_strategy = Retry(
            total=2,
            backoff_factor=1,
            status_forcelist=[500, 502, 503, 504],
            allowed_methods=["GET", "POST", "PUT"],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        session.mount("http://", adapter)
        session.mount("https://", adapter)

        try:
            if method == "GET":
                resp = session.get(url, timeout=15)
            elif method == "POST":
                resp = session.post(url, json=data, timeout=15)
            else:
                return None

            if resp.status_code in (200, 201, 204):
                try:
                    return resp.json()
                except ValueError:
                    return {"status": "ok"}
            logger.warning("API request failed: %s %s -> %d", method, endpoint, resp.status_code)
            return None
        except requests.exceptions.RequestException as exc:
            logger.warning("API request error: %s %s -> %s", method, endpoint, exc)
            return None

    def _register_agent(self) -> str:
        """Register this agent with the LiteSOC server."""
        import platform
        import socket

        hostname = socket.gethostname()
        try:
            local_ip = socket.gethostbyname(hostname)
        except socket.gaierror:
            local_ip = "127.0.0.1"

        os_info = {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "python_version": platform.python_version(),
            "windows_version": platform.win32_ver(),
        }

        result = self._api_request("POST", "/api/v1/agents/register", data={
            "hostname": hostname,
            "ip_address": local_ip,
            "os_info": os_info,
            "agent_version": "1.0.0",
            "agent_type": "windows",
        })

        if result:
            agent_id = result.get("agent_id", "")
            logger.info("Registered with server, agent_id=%s", agent_id)
            return agent_id
        logger.warning("Failed to register agent, using generated ID")
        return f"windows-{hostname}-{os.getpid()}"

    def _heartbeat_loop(self) -> None:
        """Periodically send heartbeat with system metrics."""
        while self._running and not self._stop_event.is_set():
            try:
                metrics = self._collector.collect_all()
                result = self._api_request("POST", "/api/v1/agents/heartbeat", data={
                    "agent_id": self._agent_id,
                    "timestamp": time.time(),
                    "metrics": metrics,
                })
                if result:
                    logger.debug("Heartbeat sent successfully")
                else:
                    logger.debug("Heartbeat sent (no response)")
            except Exception as exc:
                logger.error("Heartbeat error: %s", exc)

            self._stop_event.wait(timeout=self._heartbeat_interval)

    def _log_scan_loop(self) -> None:
        """Periodically scan Windows event logs for new entries."""
        while self._running and not self._stop_event.is_set():
            try:
                events = self._log_monitor.collect_events()
                if events:
                    result = self._api_request("POST", "/api/v1/events", data={
                        "events": events,
                    })
                    if result:
                        logger.debug("Sent %d events to server", len(events))
                    else:
                        logger.warning("Failed to send %d events", len(events))
            except Exception as exc:
                logger.error("Log scan error: %s", exc)

            self._stop_event.wait(timeout=self._log_scan_interval)

    def _metrics_loop(self) -> None:
        """Periodically collect and report detailed system metrics."""
        while self._running and not self._stop_event.is_set():
            try:
                detailed_metrics = self._collector.collect_detailed()
                alerts = self._check_thresholds(detailed_metrics)
                if alerts:
                    self._api_request("POST", "/api/v1/alerts", data={"alerts": alerts})
            except Exception as exc:
                logger.error("Metrics collection error: %s", exc)

            self._stop_event.wait(timeout=self._metrics_interval)

    def _registry_watch_loop(self) -> None:
        """Watch registry keys for changes in a background thread."""
        if not self._config.get("monitoring", {}).get("monitor_registry", True):
            return

        while self._running and not self._stop_event.is_set():
            try:
                registry_events = self._registry_monitor.poll_changes()
                if registry_events:
                    self._api_request("POST", "/api/v1/events", data={
                        "events": registry_events,
                    })
                    logger.debug("Sent %d registry events", len(registry_events))
            except Exception as exc:
                logger.error("Registry monitor error: %s", exc)

            self._stop_event.wait(timeout=15)

    def _check_thresholds(self, metrics: dict[str, Any]) -> list[dict[str, Any]]:
        """Check metrics against configured alert thresholds."""
        alerts: list[dict[str, Any]] = []
        alert_config = self._config.get("alerts", {})
        cpu_threshold = alert_config.get("cpu_threshold", 90)
        ram_threshold = alert_config.get("ram_threshold", 90)
        disk_threshold = alert_config.get("disk_threshold", 95)

        cpu_usage = metrics.get("cpu", {}).get("percent", 0)
        if cpu_usage > cpu_threshold:
            alerts.append({
                "alert_type": "threshold",
                "metric": "cpu_usage",
                "value": cpu_usage,
                "threshold": cpu_threshold,
                "hostname": metrics.get("hostname", ""),
                "severity": "high" if cpu_usage > 95 else "medium",
                "timestamp": time.time(),
            })

        ram_usage = metrics.get("memory", {}).get("percent", 0)
        if ram_usage > ram_threshold:
            alerts.append({
                "alert_type": "threshold",
                "metric": "ram_usage",
                "value": ram_usage,
                "threshold": ram_threshold,
                "hostname": metrics.get("hostname", ""),
                "severity": "high" if ram_usage > 95 else "medium",
                "timestamp": time.time(),
            })

        for drive_data in metrics.get("disks", []):
            disk_usage = drive_data.get("percent", 0)
            if disk_usage > disk_threshold:
                alerts.append({
                    "alert_type": "threshold",
                    "metric": "disk_usage",
                    "value": disk_usage,
                    "threshold": disk_threshold,
                    "drive": drive_data.get("device", ""),
                    "hostname": metrics.get("hostname", ""),
                    "severity": "critical" if disk_usage > 98 else "high",
                    "timestamp": time.time(),
                })

        return alerts

    def _command_poll_loop(self) -> None:
        """Poll server for pending commands and execute them."""
        while self._running and not self._stop_event.is_set():
            try:
                result = self._api_request("GET", f"/api/v1/agents/{self._agent_id}/commands")
                if result and "commands" in result:
                    for cmd in result["commands"]:
                        self._execute_command(cmd)
            except Exception as exc:
                logger.error("Command poll error: %s", exc)

            self._stop_event.wait(timeout=30)

    def _execute_command(self, cmd: dict[str, Any]) -> None:
        """Execute a command received from the server."""
        command_id = cmd.get("command_id", "")
        command_type = cmd.get("type", "")
        params = cmd.get("parameters", {})

        logger.info("Executing command: %s (type=%s)", command_id, command_type)
        result: dict[str, Any] = {"command_id": command_id, "status": "completed"}

        try:
            if command_type == "collect_metrics":
                result["data"] = self._collector.collect_all()
            elif command_type == "list_processes":
                result["data"] = self._collector.collect_processes()
            elif command_type == "list_services":
                result["data"] = self._collector.collect_services()
            elif command_type == "collect_event_logs":
                channel = params.get("channel", "Security")
                result["data"] = self._log_monitor.get_log_entries(channel, params.get("count", 100))
            elif command_type == "check_registry":
                key_path = params.get("key_path", "")
                result["data"] = self._registry_monitor.read_key(key_path) if key_path else {}
            elif command_type == "agent_info":
                result["data"] = {
                    "agent_id": self._agent_id,
                    "config": self._config,
                }
            elif command_type == "reload_config":
                try:
                    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                        self._config = yaml.safe_load(f) or {}
                    result["data"] = {"message": "Configuration reloaded"}
                except Exception as exc:
                    result["status"] = "error"
                    result["data"] = {"error": str(exc)}
            else:
                result["status"] = "unknown_command"
                result["data"] = {"error": f"Unknown command type: {command_type}"}
        except Exception as exc:
            result["status"] = "error"
            result["data"] = {"error": str(exc)}

        self._api_request("POST", f"/api/v1/commands/{command_id}/acknowledge", data=result)

    def start(self) -> None:
        """Start all agent collection loops."""
        logger.info("Starting LiteSOC Windows Agent")
        self._running = True

        state = self._load_state()
        self._agent_id = self._register_agent()
        state["agent_id"] = self._agent_id
        state["last_start"] = time.time()
        self._save_state(state)

        loops = [
            ("heartbeat", self._heartbeat_loop),
            ("log_scan", self._log_scan_loop),
            ("metrics", self._metrics_loop),
            ("registry_watch", self._registry_watch_loop),
            ("command_poll", self._command_poll_loop),
        ]

        for name, target in loops:
            thread = threading.Thread(target=target, name=f"agent-{name}", daemon=True)
            thread.start()
            self._threads.append(thread)
            logger.info("Started thread: %s", name)

        logger.info("Agent started with %d collection threads", len(self._threads))

        for thread in self._threads:
            thread.join()

    def stop(self) -> None:
        """Signal all threads to stop."""
        logger.info("Stopping LiteSOC Windows Agent")
        self._running = False
        self._stop_event.set()

        for thread in self._threads:
            thread.join(timeout=10)

        state = self._load_state()
        state["last_stop"] = time.time()
        self._save_state(state)
        logger.info("Agent stopped")


def setup_logging() -> None:
    """Configure logging for the agent."""
    log_dir = Path(__file__).parent / "logs"
    log_dir.mkdir(exist_ok=True)

    logging.basicConfig(
        level=logging.INFO,
        format=LOG_FORMAT,
        datefmt=DATE_FORMAT,
        handlers=[
            logging.FileHandler(log_dir / "agent.log", encoding="utf-8"),
            logging.StreamHandler(sys.stdout),
        ],
    )

    for lib_logger in ("urllib3", "requests"):
        logging.getLogger(lib_logger).setLevel(logging.WARNING)


def run_console() -> None:
    """Run the agent as a console application (for development/testing)."""
    setup_logging()
    logger.info("Starting in console mode")

    agent = AgentRunner.from_config(CONFIG_PATH)

    def signal_handler(signum: int, frame: Any) -> None:
        logger.info("Received signal %d, stopping", signum)
        agent.stop()

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    agent.start()


def main() -> None:
    """Entry point for the agent."""
    if len(sys.argv) > 1:
        setup_logging()
        if sys.argv[1] == "install":
            win32serviceutil.HandleCommandLine(LiteSOCWindowsService)
        elif sys.argv[1] == "start":
            win32serviceutil.HandleCommandLine(LiteSOCWindowsService)
        elif sys.argv[1] == "stop":
            win32serviceutil.HandleCommandLine(LiteSOCWindowsService)
        elif sys.argv[1] == "remove":
            win32serviceutil.HandleCommandLine(LiteSOCWindowsService)
        elif sys.argv[1] == "console":
            run_console()
        else:
            win32serviceutil.HandleCommandLine(LiteSOCWindowsService)
    else:
        if hasattr(win32serviceutil, "HandleCommandLine"):
            try:
                win32serviceutil.HandleCommandLine(LiteSOCWindowsService)
            except Exception:
                run_console()
        else:
            run_console()


if __name__ == "__main__":
    main()
