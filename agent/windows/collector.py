"""Windows system metrics collector.

Collects CPU, memory, disk, process, service, and network metrics
using psutil and Windows APIs.
"""

import os
import time
import socket
import platform
import logging
from typing import Any

import psutil

logger = logging.getLogger("litesoc_agent.collector")


class MetricsCollector:
    """Collects system metrics from a Windows host."""

    def __init__(self, config: dict[str, Any]) -> None:
        self._config = config
        self._hostname = socket.gethostname()
        self._prev_cpu_times: dict[str, Any] | None = None
        self._prev_net_io: dict[str, int] | None = None
        self._prev_net_time: float = 0.0

    def collect_all(self) -> dict[str, Any]:
        """Collect a lightweight set of metrics for heartbeat reporting."""
        return {
            "hostname": self._hostname,
            "timestamp": time.time(),
            "cpu": self._collect_cpu_summary(),
            "memory": self._collect_memory(),
            "disk_summary": self._collect_disk_summary(),
            "uptime": self._collect_uptime(),
            "network_summary": self._collect_network_summary(),
        }

    def collect_detailed(self) -> dict[str, Any]:
        """Collect comprehensive metrics for detailed reporting."""
        return {
            "hostname": self._hostname,
            "timestamp": time.time(),
            "system": self._collect_system_info(),
            "cpu": self._collect_cpu_detailed(),
            "memory": self._collect_memory(),
            "disks": self._collect_disk_details(),
            "network": self._collect_network_detailed(),
            "processes": self.collect_processes(),
            "services": self.collect_services(),
        }

    def collect_processes(self) -> list[dict[str, Any]]:
        """Collect information about all running processes."""
        processes: list[dict[str, Any]] = []
        for proc in psutil.process_iter(["pid", "name", "username", "cpu_percent",
                                          "memory_percent", "memory_info", "create_time",
                                          "status", "exe", "cmdline", "ppid"]):
            try:
                info = proc.info
                mem_info = info.get("memory_info")
                processes.append({
                    "pid": info.get("pid"),
                    "name": info.get("name", ""),
                    "username": info.get("username", ""),
                    "cpu_percent": info.get("cpu_percent", 0.0),
                    "memory_percent": round(info.get("memory_percent", 0.0), 2),
                    "memory_rss_kb": mem_info.rss // 1024 if mem_info else 0,
                    "memory_vms_kb": mem_info.vms // 1024 if mem_info else 0,
                    "create_time": info.get("create_time", 0),
                    "status": info.get("status", ""),
                    "exe": info.get("exe", ""),
                    "cmdline": " ".join(info.get("cmdline") or []),
                    "ppid": info.get("ppid"),
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
        return processes

    def collect_services(self) -> list[dict[str, Any]]:
        """Collect Windows service status information."""
        services: list[dict[str, Any]] = []
        try:
            import wmi
            c = wmi.WMI()
            for svc in c.Win32_Service():
                services.append({
                    "name": svc.Name,
                    "display_name": svc.DisplayName,
                    "state": svc.State,
                    "start_mode": svc.StartMode,
                    "process_id": svc.ProcessId,
                    "service_type": svc.ServiceType,
                    "path_name": svc.PathName,
                    "account_name": svc.StartName,
                })
        except Exception as exc:
            logger.warning("Failed to collect services via WMI: %s", exc)
            for svc in psutil.win_service_iter():
                try:
                    svc_info = svc.as_dict()
                    services.append({
                        "name": svc_info.get("name", ""),
                        "display_name": svc_info.get("display_name", ""),
                        "state": svc_info.get("status", ""),
                        "start_mode": svc_info.get("start_type", ""),
                        "process_id": svc_info.get("pid", 0),
                        "service_type": svc_info.get("type", ""),
                        "path_name": svc_info.get("binpath", ""),
                        "account_name": svc_info.get("username", ""),
                    })
                except Exception:
                    continue
        return services

    def _collect_system_info(self) -> dict[str, Any]:
        """Collect general system information."""
        boot_time = psutil.boot_time()
        return {
            "system": platform.system(),
            "node": platform.node(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "python_version": platform.python_version(),
            "boot_time": boot_time,
            "uptime_seconds": time.time() - boot_time,
            "users": self._collect_logged_in_users(),
        }

    def _collect_cpu_summary(self) -> dict[str, Any]:
        """Collect basic CPU usage."""
        return {
            "percent": psutil.cpu_percent(interval=0.5),
            "count_logical": psutil.cpu_count(logical=True),
            "count_physical": psutil.cpu_count(logical=False),
        }

    def _collect_cpu_detailed(self) -> dict[str, Any]:
        """Collect per-core CPU usage and frequency."""
        per_core = psutil.cpu_percent(interval=0.5, percpu=True)
        try:
            freq = psutil.cpu_freq()
            freq_current = freq.current if freq else 0
            freq_min = freq.min if freq else 0
            freq_max = freq.max if freq else 0
        except (AttributeError, OSError):
            freq_current = 0
            freq_min = 0
            freq_max = 0

        try:
            cpu_times = psutil.cpu_times_percent(interval=0)
            times_dict = {
                "user": cpu_times.user,
                "system": cpu_times.system,
                "idle": cpu_times.idle,
                "interrupt": getattr(cpu_times, "interrupt", 0),
                "dpc": getattr(cpu_times, "dpc", 0),
            }
        except Exception:
            times_dict = {}

        try:
            load_avg = os.getloadavg()
        except (OSError, AttributeError):
            load_avg = (0.0, 0.0, 0.0)

        return {
            "percent": psutil.cpu_percent(interval=0),
            "per_core_percent": per_core,
            "count_logical": psutil.cpu_count(logical=True),
            "count_physical": psutil.cpu_count(logical=False),
            "freq_current_mhz": freq_current,
            "freq_min_mhz": freq_min,
            "freq_max_mhz": freq_max,
            "times": times_dict,
            "load_average": {
                "1min": load_avg[0],
                "5min": load_avg[1],
                "15min": load_avg[2],
            },
            "ctx_switches": psutil.cpu_stats().ctx_switches if hasattr(psutil, "cpu_stats") else 0,
            "interrupts": psutil.cpu_stats().interrupts if hasattr(psutil, "cpu_stats") else 0,
        }

    def _collect_memory(self) -> dict[str, Any]:
        """Collect memory usage information."""
        virtual = psutil.virtual_memory()
        swap = psutil.swap_memory()
        return {
            "total_bytes": virtual.total,
            "available_bytes": virtual.available,
            "used_bytes": virtual.used,
            "percent": virtual.percent,
            "swap_total_bytes": swap.total,
            "swap_used_bytes": swap.used,
            "swap_percent": swap.percent,
        }

    def _collect_disk_summary(self) -> dict[str, Any]:
        """Collect basic disk usage across all drives."""
        partitions = psutil.disk_partitions(all=False)
        total_used = 0
        total_size = 0
        for part in partitions:
            try:
                usage = psutil.disk_usage(part.mountpoint)
                total_used += usage.used
                total_size += usage.total
            except (PermissionError, OSError):
                continue
        percent = (total_used / total_size * 100) if total_size > 0 else 0
        return {
            "total_bytes": total_size,
            "used_bytes": total_used,
            "percent": round(percent, 1),
        }

    def _collect_disk_details(self) -> list[dict[str, Any]]:
        """Collect detailed disk usage per partition."""
        disks: list[dict[str, Any]] = []
        partitions = psutil.disk_partitions(all=False)
        for part in partitions:
            try:
                usage = psutil.disk_usage(part.mountpoint)
                disks.append({
                    "device": part.device,
                    "mountpoint": part.mountpoint,
                    "fstype": part.fstype,
                    "opts": part.opts,
                    "total_bytes": usage.total,
                    "used_bytes": usage.used,
                    "free_bytes": usage.free,
                    "percent": usage.percent,
                })
            except (PermissionError, OSError):
                continue

        try:
            io_counters = psutil.disk_io_counters(perdisk=True)
            for disk_data in disks:
                dev_name = disk_data["device"].split("\\")[-1]
                if dev_name in io_counters:
                    io = io_counters[dev_name]
                    disk_data["read_bytes"] = io.read_bytes
                    disk_data["write_bytes"] = io.write_bytes
                    disk_data["read_count"] = io.read_count
                    disk_data["write_count"] = io.write_count
                    disk_data["read_time_ms"] = io.read_time
                    disk_data["write_time_ms"] = io.write_time
        except (AttributeError, OSError):
            pass

        return disks

    def _collect_network_summary(self) -> dict[str, Any]:
        """Collect basic network statistics."""
        counters = psutil.net_io_counters()
        return {
            "bytes_sent": counters.bytes_sent,
            "bytes_recv": counters.bytes_recv,
            "packets_sent": counters.packets_sent,
            "packets_recv": counters.packets_recv,
        }

    def _collect_network_detailed(self) -> dict[str, Any]:
        """Collect detailed network information including connections and interfaces."""
        counters = psutil.net_io_counters()
        now = time.time()

        bytes_per_sec_sent = 0.0
        bytes_per_sec_recv = 0.0
        if self._prev_net_io and self._prev_net_time > 0:
            elapsed = now - self._prev_net_time
            if elapsed > 0:
                bytes_per_sec_sent = (counters.bytes_sent - self._prev_net_io.get("bytes_sent", 0)) / elapsed
                bytes_per_sec_recv = (counters.bytes_recv - self._prev_net_io.get("bytes_recv", 0)) / elapsed

        self._prev_net_io = {
            "bytes_sent": counters.bytes_sent,
            "bytes_recv": counters.bytes_recv,
        }
        self._prev_net_time = now

        interfaces: dict[str, Any] = {}
        try:
            addrs = psutil.net_if_addrs()
            stats = psutil.net_if_stats()
            for iface_name, addr_list in addrs.items():
                iface_data: dict[str, Any] = {
                    "addresses": [],
                    "is_up": False,
                    "speed_mbps": 0,
                    "mtu": 0,
                }
                if iface_name in stats:
                    iface_data["is_up"] = stats[iface_name].isup
                    iface_data["speed_mbps"] = stats[iface_name].speed
                    iface_data["mtu"] = stats[iface_name].mtu
                for addr in addr_list:
                    iface_data["addresses"].append({
                        "family": str(addr.family),
                        "address": addr.address,
                        "netmask": addr.netmask,
                        "broadcast": addr.broadcast,
                    })
                interfaces[iface_name] = iface_data
        except Exception:
            pass

        connections: list[dict[str, Any]] = []
        try:
            for conn in psutil.net_connections(kind="inet"):
                connections.append({
                    "fd": conn.fd,
                    "family": str(conn.family),
                    "type": str(conn.type),
                    "local_address": conn.laddr.ip if conn.laddr else "",
                    "local_port": conn.laddr.port if conn.laddr else 0,
                    "remote_address": conn.raddr.ip if conn.raddr else "",
                    "remote_port": conn.raddr.port if conn.raddr else 0,
                    "status": conn.status,
                    "pid": conn.pid,
                })
        except (psutil.AccessDenied, OSError):
            pass

        return {
            "bytes_sent": counters.bytes_sent,
            "bytes_recv": counters.bytes_recv,
            "packets_sent": counters.packets_sent,
            "packets_recv": counters.packets_recv,
            "errin": counters.errin,
            "errout": counters.errout,
            "dropin": counters.dropin,
            "dropout": counters.dropout,
            "bytes_per_sec_sent": round(bytes_per_sec_sent, 2),
            "bytes_per_sec_recv": round(bytes_per_sec_recv, 2),
            "interfaces": interfaces,
            "connections": connections,
        }

    def _collect_uptime(self) -> dict[str, Any]:
        """Collect system uptime information."""
        boot_time = psutil.boot_time()
        uptime_seconds = time.time() - boot_time
        return {
            "boot_time": boot_time,
            "uptime_seconds": uptime_seconds,
        }

    def _collect_logged_in_users(self) -> list[dict[str, Any]]:
        """Collect information about currently logged in users."""
        users: list[dict[str, Any]] = []
        for user in psutil.users():
            users.append({
                "name": user.name,
                "terminal": user.terminal,
                "host": user.host,
                "started": user.started,
                "pid": user.pid,
            })
        return users
