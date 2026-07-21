"""Collects system metrics using psutil and checks for threshold alerts."""

import logging
import os
import platform
import subprocess
import time
from datetime import datetime

import psutil

logger = logging.getLogger(__name__)


class MetricsCollector:
    """Gathers comprehensive system metrics via psutil."""

    def __init__(self, config: dict, api_client):
        self.config = config
        self.api = api_client
        self._alert_config = config.get("alerts", {})
        self._monitoring_config = config.get("monitoring", {})
        self._last_network_connections: dict[str, dict] = {}

    def collect_metrics(self) -> dict:
        """Collect all system metrics."""
        metrics = {
            "timestamp": datetime.now().isoformat(),
            "cpu_usage": self._get_cpu_usage(),
            "ram_usage": self._get_ram_usage(),
            "disk_usage": self._get_disk_usage(),
            "load_average": self._get_load_average(),
            "uptime": self._get_uptime(),
            "network_connections": self._get_network_connections(),
            "running_processes": self._get_processes(),
            "installed_packages": self._get_installed_packages(),
            "users_logged_in": self._get_logged_in_users(),
            "open_files": self._get_open_files_count(),
        }
        return metrics

    def _get_cpu_usage(self) -> dict:
        """Get per-core and total CPU usage."""
        per_core = psutil.cpu_percent(interval=1, percpu=True)
        total = psutil.cpu_percent(interval=0)
        try:
            freq = psutil.cpu_freq()
            freq_info = {"current": freq.current, "min": freq.min, "max": freq.max} if freq else None
        except Exception:
            freq_info = None

        try:
            ctx_switches = psutil.cpu_stats()
            ctx = {
                "context_switches": ctx_switches.ctx_switches,
                "interrupts": ctx_switches.interrupts,
            }
        except Exception:
            ctx = {}

        return {
            "total_percent": total,
            "per_core_percent": per_core,
            "core_count": psutil.cpu_count(logical=True),
            "physical_cores": psutil.cpu_count(logical=False),
            "frequency": freq_info,
            "stats": ctx,
        }

    def _get_ram_usage(self) -> dict:
        """Get memory usage statistics."""
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return {
            "total": mem.total,
            "used": mem.used,
            "available": mem.available,
            "percent": mem.percent,
            "buffers": getattr(mem, "buffers", 0),
            "cached": getattr(mem, "cached", 0),
            "swap_total": swap.total,
            "swap_used": swap.used,
            "swap_percent": swap.percent,
        }

    def _get_disk_usage(self) -> list[dict]:
        """Get disk usage for each mounted filesystem."""
        partitions = []
        seen = set()
        for part in psutil.disk_partitions(all=False):
            if part.mountpoint in seen:
                continue
            seen.add(part.mountpoint)
            try:
                usage = psutil.disk_usage(part.mountpoint)
                partitions.append(
                    {
                        "device": part.device,
                        "mountpoint": part.mountpoint,
                        "fstype": part.fstype,
                        "total": usage.total,
                        "used": usage.used,
                        "free": usage.free,
                        "percent": usage.percent,
                    }
                )
            except PermissionError:
                continue
            except OSError:
                continue
        return partitions

    def _get_load_average(self) -> dict:
        """Get system load averages."""
        try:
            load1, load5, load15 = os.getloadavg()
            return {"1m": round(load1, 2), "5m": round(load5, 2), "15m": round(load15, 2)}
        except (OSError, AttributeError):
            return {"1m": 0.0, "5m": 0.0, "15m": 0.0}

    def _get_uptime(self) -> int:
        """Get system uptime in seconds."""
        try:
            return int(time.time() - psutil.boot_time())
        except Exception:
            return 0

    def _get_network_connections(self) -> list[dict]:
        """Get active network connections."""
        connections = []
        if not self._monitoring_config.get("monitor_network_connections", True):
            return connections
        try:
            for conn in psutil.net_connections(kind="inet"):
                entry = {
                    "fd": conn.fd,
                    "family": str(conn.family.name if hasattr(conn.family, 'name') else conn.family),
                    "type": str(conn.type.name if hasattr(conn.type, 'name') else conn.type),
                    "laddr": f"{conn.laddr.ip}:{conn.laddr.port}" if conn.laddr else "",
                    "raddr": f"{conn.raddr.ip}:{conn.raddr.port}" if conn.raddr else "",
                    "status": str(conn.status.name if hasattr(conn.status, 'name') else conn.status),
                    "pid": conn.pid,
                }
                connections.append(entry)
        except psutil.AccessDenied:
            logger.debug("Access denied reading network connections")
        except Exception as exc:
            logger.debug("Error reading network connections: %s", exc)
        return connections

    def _get_processes(self) -> list[dict]:
        """Get running processes with resource usage."""
        processes = []
        suspicious = set(self._monitoring_config.get("suspicious_processes", []))
        for proc in psutil.process_iter(
            ["pid", "name", "username", "cpu_percent", "memory_percent", "cmdline", "status", "create_time"]
        ):
            try:
                info = proc.info
                cmdline = " ".join(info.get("cmdline") or [])
                p = {
                    "pid": info["pid"],
                    "name": info["name"],
                    "username": info.get("username", ""),
                    "cpu_percent": round(info.get("cpu_percent", 0.0) or 0.0, 1),
                    "memory_percent": round(info.get("memory_percent", 0.0) or 0.0, 1),
                    "status": info.get("status", ""),
                    "cmdline": cmdline[:500],
                    "is_suspicious": info["name"] in suspicious,
                }
                try:
                    exe = proc.exe()
                    if exe and os.path.exists(exe):
                        p["binary_path"] = exe
                        p["binary_deleted"] = False
                    elif exe:
                        p["binary_path"] = exe
                        p["binary_deleted"] = True
                    else:
                        p["binary_path"] = ""
                        p["binary_deleted"] = False
                except (psutil.AccessDenied, psutil.NoSuchProcess, OSError):
                    p["binary_path"] = ""
                    p["binary_deleted"] = False

                processes.append(p)
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return processes

    def _get_installed_packages(self) -> list[str]:
        """Get list of installed packages (dpkg or rpm)."""
        packages = []
        if os.path.exists("/var/lib/dpkg/status"):
            try:
                result = subprocess.run(
                    ["dpkg", "--get-selections"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                for line in result.stdout.splitlines():
                    if "\tinstall" in line:
                        packages.append(line.split("\t")[0])
            except Exception as exc:
                logger.debug("dpkg query failed: %s", exc)
        elif os.path.exists("/var/lib/rpm"):
            try:
                result = subprocess.run(
                    ["rpm", "-qa", "--queryformat", "%{NAME}\n"],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                packages = [line.strip() for line in result.stdout.splitlines() if line.strip()]
            except Exception as exc:
                logger.debug("rpm query failed: %s", exc)
        else:
            try:
                result = subprocess.run(
                    ["snap", "list"],
                    capture_output=True,
                    text=True,
                    timeout=15,
                )
                for line in result.stdout.splitlines()[1:]:
                    parts = line.split()
                    if parts:
                        packages.append(parts[0])
            except Exception:
                pass
        return sorted(packages[:2000])

    def _get_logged_in_users(self) -> list[dict]:
        """Get currently logged-in users."""
        users = []
        for user in psutil.users():
            users.append(
                {
                    "name": user.name,
                    "terminal": user.terminal,
                    "host": user.host,
                    "started": datetime.fromtimestamp(user.started).isoformat()
                    if user.started
                    else "",
                    "pid": user.pid,
                }
            )
        return users

    def _get_open_files_count(self) -> int:
        """Count total open file descriptors."""
        try:
            result = subprocess.run(
                ["ls", "/proc/self/fd"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            return len(result.stdout.splitlines())
        except Exception:
            try:
                proc = psutil.Process()
                return proc.num_fds()
            except Exception:
                return 0

    def check_alerts(self, metrics: dict) -> list[dict]:
        """Check metrics against configured thresholds and return alert list."""
        alerts = []
        cpu_threshold = self._alert_config.get("cpu_threshold", 90)
        ram_threshold = self._alert_config.get("ram_threshold", 90)
        disk_threshold = self._alert_config.get("disk_threshold", 95)
        suspicious_names = set(self._monitoring_config.get("suspicious_processes", []))

        cpu_total = metrics.get("cpu_usage", {}).get("total_percent", 0)
        if cpu_total > cpu_threshold:
            alerts.append(
                {
                    "alert_type": "high_cpu",
                    "severity": "high" if cpu_total > 95 else "warning",
                    "message": f"CPU usage at {cpu_total}%",
                    "value": cpu_total,
                    "threshold": cpu_threshold,
                    "timestamp": datetime.now().isoformat(),
                }
            )

        ram_percent = metrics.get("ram_usage", {}).get("percent", 0)
        if ram_percent > ram_threshold:
            alerts.append(
                {
                    "alert_type": "high_ram",
                    "severity": "high" if ram_percent > 95 else "warning",
                    "message": f"RAM usage at {ram_percent}%",
                    "value": ram_percent,
                    "threshold": ram_threshold,
                    "timestamp": datetime.now().isoformat(),
                }
            )

        for disk in metrics.get("disk_usage", []):
            if disk["percent"] > disk_threshold:
                alerts.append(
                    {
                        "alert_type": "disk_full",
                        "severity": "critical" if disk["percent"] > 98 else "high",
                        "message": f"Disk {disk['mountpoint']} at {disk['percent']}%",
                        "value": disk["percent"],
                        "threshold": disk_threshold,
                        "device": disk["device"],
                        "mountpoint": disk["mountpoint"],
                        "timestamp": datetime.now().isoformat(),
                    }
                )

        for proc in metrics.get("running_processes", []):
            if proc["name"] in suspicious_names:
                alerts.append(
                    {
                        "alert_type": "suspicious_process",
                        "severity": "high",
                        "message": f"Suspicious process detected: {proc['name']} (PID {proc['pid']})",
                        "process_name": proc["name"],
                        "pid": proc["pid"],
                        "username": proc.get("username", ""),
                        "cmdline": proc.get("cmdline", "")[:200],
                        "timestamp": datetime.now().isoformat(),
                    }
                )
            if proc.get("binary_deleted"):
                alerts.append(
                    {
                        "alert_type": "deleted_binary",
                        "severity": "high",
                        "message": f"Process {proc['name']} (PID {proc['pid']}) has a deleted binary",
                        "process_name": proc["name"],
                        "pid": proc["pid"],
                        "binary_path": proc.get("binary_path", ""),
                        "timestamp": datetime.now().isoformat(),
                    }
                )
            if proc.get("cpu_percent", 0) > 80 and proc["name"] in suspicious_names:
                alerts.append(
                    {
                        "alert_type": "cryptominer_suspect",
                        "severity": "critical",
                        "message": f"Possible cryptominer: {proc['name']} at {proc['cpu_percent']}% CPU",
                        "process_name": proc["name"],
                        "pid": proc["pid"],
                        "cpu_percent": proc["cpu_percent"],
                        "timestamp": datetime.now().isoformat(),
                    }
                )

        return alerts
