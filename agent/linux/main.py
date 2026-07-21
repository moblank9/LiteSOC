"""LiteSOC Linux Agent - main entry point.

Collects system metrics, monitors logs, and reports to the LiteSOC backend.
"""

import argparse
import json
import logging
import os
import platform
import signal
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

import psutil
import yaml

from api_client import APIClient
from collector import MetricsCollector
from log_monitor import LogMonitor
from network_monitor import NetworkMonitor
from process_monitor import ProcessMonitor

AGENT_VERSION = "1.0.0"
DEFAULT_CONFIG_PATH = "/etc/litesoc-agent/config.yaml"
LOCAL_CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.yaml")

logger = logging.getLogger("litesoc-agent")

_shutdown_event = threading.Event()


def setup_logging(verbose: bool = False):
    """Configure logging for the agent."""
    level = logging.DEBUG if verbose else logging.INFO
    fmt = "%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    logging.basicConfig(level=level, format=fmt, handlers=[logging.StreamHandler()])
    log_file = "/var/log/litesoc-agent.log"
    try:
        fh = logging.FileHandler(log_file)
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(logging.Formatter(fmt))
        logging.getLogger().addHandler(fh)
    except (PermissionError, OSError):
        pass


def load_config(config_path: str) -> dict:
    """Load the YAML configuration file."""
    path = Path(config_path)
    if not path.exists():
        alt = Path(LOCAL_CONFIG_PATH)
        if alt.exists():
            path = alt
            logger.warning("Config not found at %s, using %s", config_path, alt)
        else:
            logger.error("Configuration file not found: %s", config_path)
            sys.exit(1)
    try:
        with open(path, "r") as f:
            config = yaml.safe_load(f)
        logger.info("Loaded configuration from %s", path)
        return config
    except yaml.YAMLError as exc:
        logger.error("Failed to parse config: %s", exc)
        sys.exit(1)


def get_host_info() -> dict:
    """Gather basic host information."""
    hostname = socket.gethostname()
    try:
        ip_addr = socket.gethostbyname(hostname)
    except socket.gaierror:
        ip_addr = "127.0.0.1"

    os_info = {
        "system": platform.system(),
        "release": platform.release(),
        "version": platform.version(),
        "machine": platform.machine(),
        "processor": platform.processor() or "unknown",
        "python_version": platform.python_version(),
        "hostname": hostname,
    }
    return {"hostname": hostname, "ip_address": ip_addr, "os_info": os_info}


def get_agent_id_file() -> Path:
    """Return the path to the persistent agent ID file."""
    return Path("/var/lib/litesoc-agent/agent_id")


def save_agent_id(agent_id: str):
    """Persist the agent ID to disk."""
    id_file = get_agent_id_file()
    try:
        id_file.parent.mkdir(parents=True, exist_ok=True)
        id_file.write_text(agent_id)
    except OSError as exc:
        logger.warning("Could not persist agent ID: %s", exc)


def load_agent_id() -> str | None:
    """Load a previously saved agent ID."""
    id_file = get_agent_id_file()
    if id_file.exists():
        try:
            return id_file.read_text().strip()
        except OSError:
            return None
    return None


def register_agent(api: APIClient, host_info: dict) -> str:
    """Register with the server and return the agent ID."""
    existing_id = load_agent_id()
    if existing_id:
        logger.info("Using existing agent ID: %s", existing_id)
        return existing_id

    result = api.register(
        hostname=host_info["hostname"],
        ip_address=host_info["ip_address"],
        os_info=host_info["os_info"],
        agent_version=AGENT_VERSION,
    )
    agent_id = result.get("agent_id", "")
    if not agent_id:
        logger.error("Registration failed: no agent_id returned")
        agent_id = f"linux-{host_info['hostname']}-{os.getpid()}"
        logger.warning("Using generated agent ID: %s", agent_id)
    else:
        save_agent_id(agent_id)
    return agent_id


class AgentDaemon:
    """Main agent daemon that orchestrates all monitors."""

    def __init__(self, config: dict):
        self.config = config
        self.host_info = get_host_info()

        server_cfg = config.get("server", {})
        self.api = APIClient(
            server_url=server_cfg.get("url", "http://localhost:8000"),
            api_key=server_cfg.get("api_key", ""),
            verify_ssl=server_cfg.get("verify_ssl", True),
        )

        self.collector = MetricsCollector(config, self.api)
        self.log_monitor = LogMonitor(config, self.api)
        self.process_monitor = ProcessMonitor(config, self.api)
        self.network_monitor = NetworkMonitor(config, self.api)

        self.agent_id = ""
        self._running = False

    def run(self):
        """Start the agent daemon."""
        logger.info("LiteSOC Agent v%s starting", AGENT_VERSION)
        logger.info("Host: %s (%s)", self.host_info["hostname"], self.host_info["ip_address"])

        self.agent_id = register_agent(self.api, self.host_info)
        self.config["_agent_id"] = self.agent_id
        logger.info("Agent ID: %s", self.agent_id)

        self._running = True
        signal.signal(signal.SIGTERM, self._signal_handler)
        signal.signal(signal.SIGINT, self._signal_handler)

        heartbeat_interval = self.config.get("agent", {}).get("heartbeat_interval", 30)
        metrics_interval = self.config.get("agent", {}).get("metrics_interval", 15)

        self.log_monitor.start()
        self.process_monitor.start()
        self.network_monitor.start()

        logger.info("All monitors started, entering main loop")

        last_metrics_time = 0

        while self._running:
            try:
                now = time.time()
                if now - last_metrics_time >= metrics_interval:
                    metrics = self.collector.collect_metrics()
                    alerts = self.collector.check_alerts(metrics)
                    if alerts:
                        self.api.send_alerts(alerts)
                        logger.info("Sent %d alerts", len(alerts))
                    last_metrics_time = now

                self.api.heartbeat(self.agent_id, metrics if 'metrics' in dir() else {})
                self._process_commands()

            except Exception as exc:
                logger.error("Main loop error: %s", exc)

            _shutdown_event.wait(timeout=heartbeat_interval)

        self._cleanup()

    def _process_commands(self):
        """Poll and execute pending commands from the server."""
        try:
            commands = self.api.get_commands(self.agent_id)
        except Exception:
            return

        for cmd in commands:
            cmd_id = cmd.get("command_id", "")
            cmd_type = cmd.get("type", "")
            cmd_args = cmd.get("args", {})

            logger.info("Executing command: %s (id=%s)", cmd_type, cmd_id)
            result = self._execute_command(cmd_type, cmd_args)
            self.api.acknowledge_command(cmd_id, result)

    def _execute_command(self, cmd_type: str, args: dict) -> dict:
        """Execute a command received from the server."""
        try:
            if cmd_type == "ping":
                return {"status": "ok", "message": "pong", "timestamp": datetime.now().isoformat()}

            elif cmd_type == "collect_metrics":
                metrics = self.collector.collect_metrics()
                return {"status": "ok", "metrics": metrics}

            elif cmd_type == "run_process_tree":
                pid = args.get("pid", 1)
                depth = args.get("depth", 3)
                tree = self.process_monitor.get_process_tree(pid, depth)
                return {"status": "ok", "tree": tree}

            elif cmd_type == "network_stats":
                stats = self.network_monitor.get_connection_stats()
                return {"status": "ok", "stats": stats}

            elif cmd_type == "exec":
                command = args.get("command", "")
                timeout = args.get("timeout", 30)
                result = subprocess.run(
                    command,
                    shell=True,
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                )
                return {
                    "status": "ok",
                    "stdout": result.stdout[:10000],
                    "stderr": result.stderr[:5000],
                    "returncode": result.returncode,
                }

            elif cmd_type == "read_file":
                filepath = args.get("path", "")
                max_lines = args.get("max_lines", 100)
                lines = []
                with open(filepath, "r", errors="replace") as f:
                    for i, line in enumerate(f):
                        if i >= max_lines:
                            break
                        lines.append(line.rstrip("\n"))
                return {"status": "ok", "lines": lines}

            elif cmd_type == "list_services":
                result = subprocess.run(
                    ["systemctl", "list-units", "--type=service", "--state=running", "--no-pager", "--no-legend"],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                return {"status": "ok", "output": result.stdout[:5000]}

            elif cmd_type == "check_updates":
                result = subprocess.run(
                    ["apt", "list", "--upgradable"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                return {"status": "ok", "output": result.stdout[:5000]}

            else:
                return {"status": "error", "message": f"Unknown command type: {cmd_type}"}

        except subprocess.TimeoutExpired:
            return {"status": "error", "message": "Command timed out"}
        except Exception as exc:
            return {"status": "error", "message": str(exc)}

    def _signal_handler(self, signum, frame):
        """Handle shutdown signals."""
        sig_name = signal.Signals(signum).name
        logger.info("Received signal %s, shutting down...", sig_name)
        self._running = False
        _shutdown_event.set()

    def _cleanup(self):
        """Clean up all resources."""
        logger.info("Stopping monitors...")
        self.log_monitor.stop()
        self.process_monitor.stop()
        self.network_monitor.stop()
        logger.info("LiteSOC Agent stopped")


def install_service():
    """Install the agent as a systemd service."""
    script_dir = Path(os.path.dirname(os.path.abspath(__file__)))
    target_dir = Path("/opt/litesoc-agent")

    logger.info("Installing LiteSOC agent to %s", target_dir)
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        logger.error("Permission denied. Run with sudo.")
        sys.exit(1)

    import shutil
    for f in script_dir.iterdir():
        if f.is_file():
            shutil.copy2(f, target_dir / f.name)
    logger.info("Copied agent files to %s", target_dir)

    req_file = target_dir / "requirements.txt"
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", str(req_file)],
        check=True,
    )
    logger.info("Installed Python dependencies")

    config_target = Path("/etc/litesoc-agent")
    config_target.mkdir(parents=True, exist_ok=True)
    if not (config_target / "config.yaml").exists():
        import shutil
        shutil.copy2(script_dir / "config.yaml", config_target / "config.yaml")

    service_content = f"""[Unit]
Description=LiteSOC Linux Security Agent
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
ExecStart={sys.executable} {target_dir}/main.py --config /etc/litesoc-agent/config.yaml
Restart=on-failure
RestartSec=10
StandardOutput=journal
StandardError=journal
WorkingDirectory={target_dir}
ProtectSystem=strict
ReadWritePaths=/var/log /var/lib/litesoc-agent /tmp
NoNewPrivileges=false

[Install]
WantedBy=multi-user.target
"""
    service_path = Path("/etc/systemd/system/litesoc-agent.service")
    try:
        service_path.write_text(service_content)
        subprocess.run(["systemctl", "daemon-reload"], check=True)
        subprocess.run(["systemctl", "enable", "litesoc-agent.service"], check=True)
        subprocess.run(["systemctl", "start", "litesoc-agent.service"], check=True)
        logger.info("Service installed and started")
    except PermissionError:
        logger.error("Permission denied. Run with sudo.")
        sys.exit(1)
    except subprocess.CalledProcessError as exc:
        logger.error("Service setup failed: %s", exc)
        sys.exit(1)

    print("LiteSOC Agent installed successfully!")
    print(f"  Files: {target_dir}")
    print(f"  Config: /etc/litesoc-agent/config.yaml")
    print(f"  Service: {service_path}")
    print("  Status: systemctl status litesoc-agent")


def uninstall_service():
    """Remove the systemd service and agent files."""
    logger.info("Uninstalling LiteSOC agent...")

    subprocess.run(["systemctl", "stop", "litesoc-agent.service"], check=False)
    subprocess.run(["systemctl", "disable", "litesoc-agent.service"], check=False)

    service_path = Path("/etc/systemd/system/litesoc-agent.service")
    if service_path.exists():
        service_path.unlink()

    subprocess.run(["systemctl", "daemon-reload"], check=False)

    agent_dir = Path("/opt/litesoc-agent")
    if agent_dir.exists():
        import shutil
        shutil.rmtree(agent_dir)

    config_dir = Path("/etc/litesoc-agent")
    if config_dir.exists():
        import shutil
        shutil.rmtree(config_dir)

    id_file = get_agent_id_file()
    if id_file.exists():
        id_file.unlink()

    print("LiteSOC Agent uninstalled.")


def show_status():
    """Show the current service status."""
    result = subprocess.run(
        ["systemctl", "status", "litesoc-agent.service"],
        capture_output=False,
    )


def daemonize():
    """Fork into background (classic double-fork)."""
    pid = os.fork()
    if pid > 0:
        sys.exit(0)
    os.setsid()
    pid = os.fork()
    if pid > 0:
        sys.exit(0)
    sys.stdin = open(os.devnull, "r")
    sys.stdout = open(os.devnull, "w")
    sys.stderr = open(os.devnull, "w")


def main():
    """Parse CLI arguments and start the agent."""
    parser = argparse.ArgumentParser(
        description="LiteSOC Linux Security Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""Examples:
  %(prog)s --start                Start the agent in foreground
  %(prog)s --start --daemon       Start in background as daemon
  %(prog)s --install              Install as systemd service
  %(prog)s --uninstall            Remove systemd service
  %(prog)s --status               Show service status
""",
    )
    parser.add_argument("--config", default=DEFAULT_CONFIG_PATH, help="Path to config.yaml")
    parser.add_argument("--server-url", help="Override server URL from config")
    parser.add_argument("--api-key", help="Override API key from config")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable debug logging")
    parser.add_argument("--install", action="store_true", help="Install as systemd service")
    parser.add_argument("--uninstall", action="store_true", help="Uninstall systemd service")
    parser.add_argument("--status", action="store_true", help="Show service status")
    parser.add_argument("--start", action="store_true", help="Start the agent")
    parser.add_argument("--daemon", action="store_true", help="Run in background (daemon mode)")

    args = parser.parse_args()
    setup_logging(args.verbose)

    if args.install:
        install_service()
        return

    if args.uninstall:
        uninstall_service()
        return

    if args.status:
        show_status()
        return

    if not args.start:
        parser.print_help()
        return

    config = load_config(args.config)

    if args.server_url:
        config.setdefault("server", {})["url"] = args.server_url
    if args.api_key:
        config.setdefault("server", {})["api_key"] = args.api_key

    if args.daemon:
        logger.info("Entering daemon mode")
        daemonize()

    agent = AgentDaemon(config)
    agent.run()


if __name__ == "__main__":
    main()
