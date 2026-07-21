"""Windows Registry change monitor.

Monitors critical registry keys for modifications that may indicate
persistence mechanisms or unauthorized configuration changes.
"""

import time
import logging
from typing import Any

import winreg

logger = logging.getLogger("litesoc_agent.registry_monitor")

MONITORED_KEYS = [
    {
        "hive": "HKLM",
        "path": r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
        "description": "Machine Run Keys",
        "severity": "high",
    },
    {
        "hive": "HKLM",
        "path": r"SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce",
        "description": "Machine RunOnce Keys",
        "severity": "high",
    },
    {
        "hive": "HKCU",
        "path": r"SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
        "description": "User Run Keys",
        "severity": "high",
    },
    {
        "hive": "HKCU",
        "path": r"SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce",
        "description": "User RunOnce Keys",
        "severity": "high",
    },
    {
        "hive": "HKLM",
        "path": r"SOFTWARE\Microsoft\Windows\CurrentVersion\RunServices",
        "description": "Run Services Keys",
        "severity": "high",
    },
    {
        "hive": "HKLM",
        "path": r"SOFTWARE\Microsoft\Windows\CurrentVersion\RunServicesOnce",
        "description": "RunServicesOnce Keys",
        "severity": "high",
    },
    {
        "hive": "HKLM",
        "path": r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Shell Folders",
        "description": "Shell Folders",
        "severity": "medium",
    },
    {
        "hive": "HKLM",
        "path": r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
        "description": "User Shell Folders",
        "severity": "medium",
    },
    {
        "hive": "HKLM",
        "path": r"SYSTEM\CurrentControlSet\Services",
        "description": "Windows Services",
        "severity": "medium",
    },
    {
        "hive": "HKLM",
        "path": r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon",
        "description": "Winlogon Settings",
        "severity": "high",
    },
    {
        "hive": "HKLM",
        "path": r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer\Run",
        "description": "Policy Explorer Run",
        "severity": "high",
    },
    {
        "hive": "HKCU",
        "path": r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\Explorer\Run",
        "description": "User Policy Explorer Run",
        "severity": "high",
    },
]

HIVE_MAP = {
    "HKLM": winreg.HKEY_LOCAL_MACHINE,
    "HKCU": winreg.HKEY_CURRENT_USER,
    "HKCR": winreg.HKEY_CLASSES_ROOT,
    "HKU": winreg.HKEY_USERS,
    "HKCC": winreg.HKEY_CURRENT_CONFIG,
}


class RegistryMonitor:
    """Monitors Windows registry keys for unauthorized changes."""

    def __init__(self, config: dict[str, Any]) -> None:
        self._config = config
        self._baseline: dict[str, dict[str, str]] = {}
        self._baseline_initialized = False
        self._poll_interval: int = 15
        self._hostname = ""

        self._build_baseline()

    def _build_baseline(self) -> None:
        """Build initial baseline of registry values for all monitored keys."""
        for key_config in MONITORED_KEYS:
            key_id = f"{key_config['hive']}\\{key_config['path']}"
            try:
                values = self._read_registry_values(key_config["hive"], key_config["path"])
                self._baseline[key_id] = values
                logger.debug("Baseline for %s: %d values", key_id, len(values))
            except Exception as exc:
                logger.debug("Could not read registry key %s: %s", key_id, exc)
                self._baseline[key_id] = {}

        self._baseline_initialized = True
        logger.info("Registry baseline built with %d monitored keys", len(self._baseline))

    def _read_registry_values(self, hive_name: str, path: str) -> dict[str, str]:
        """Read all values from a registry key."""
        hive = HIVE_MAP.get(hive_name)
        if hive is None:
            raise ValueError(f"Unknown hive: {hive_name}")

        values: dict[str, str] = {}
        try:
            key = winreg.OpenKey(hive, path, 0, winreg.KEY_READ)
        except FileNotFoundError:
            return values
        except PermissionError:
            logger.warning("Permission denied reading %s\\%s", hive_name, path)
            return values

        try:
            index = 0
            while True:
                try:
                    name, value, reg_type = winreg.EnumValue(key, index)
                    values[name] = str(value)
                    index += 1
                except OSError:
                    break
        finally:
            winreg.CloseKey(key)

        return values

    def poll_changes(self) -> list[dict[str, Any]]:
        """Poll all monitored registry keys for changes since last baseline."""
        if not self._baseline_initialized:
            self._build_baseline()
            return []

        events: list[dict[str, Any]] = []

        for key_config in MONITORED_KEYS:
            key_id = f"{key_config['hive']}\\{key_config['path']}"
            previous_values = self._baseline.get(key_id, {})

            try:
                current_values = self._read_registry_values(
                    key_config["hive"], key_config["path"]
                )
            except Exception as exc:
                logger.debug("Error reading %s: %s", key_id, exc)
                continue

            new_keys = set(current_values.keys()) - set(previous_values.keys())
            removed_keys = set(previous_values.keys()) - set(current_values.keys())
            modified_keys = {
                k for k in set(current_values.keys()) & set(previous_values.keys())
                if current_values[k] != previous_values[k]
            }

            for name in new_keys:
                events.append(self._create_event(
                    event_type="registry_value_added",
                    key_id=key_id,
                    key_description=key_config["description"],
                    value_name=name,
                    value_data=current_values[name],
                    severity=key_config["severity"],
                ))

            for name in removed_keys:
                events.append(self._create_event(
                    event_type="registry_value_removed",
                    key_id=key_id,
                    key_description=key_config["description"],
                    value_name=name,
                    value_data=previous_values[name],
                    severity=key_config["severity"],
                ))

            for name in modified_keys:
                events.append(self._create_event(
                    event_type="registry_value_modified",
                    key_id=key_id,
                    key_description=key_config["description"],
                    value_name=name,
                    value_data=current_values[name],
                    old_value=previous_values[name],
                    severity=key_config["severity"],
                ))

            self._baseline[key_id] = current_values

        return events

    def read_key(self, key_path: str) -> dict[str, Any]:
        """Read all values from a specific registry key path.

        Format: HKLM\\SOFTWARE\\SomeKey or HKCU\\Software\\SomeKey
        """
        parts = key_path.split("\\", 1)
        if len(parts) != 2:
            return {"error": f"Invalid key path format: {key_path}. Expected HKLM\\Path"}

        hive_name = parts[0].upper()
        sub_path = parts[1]

        hive = HIVE_MAP.get(hive_name)
        if hive is None:
            return {"error": f"Unknown hive: {hive_name}. Valid: HKLM, HKCU, HKCR, HKU, HKCC"}

        values = self._read_registry_values(hive_name, sub_path)
        subkeys = self._list_subkeys(hive_name, sub_path)

        return {
            "key_path": key_path,
            "values": values,
            "subkeys": subkeys,
            "value_count": len(values),
            "subkey_count": len(subkeys),
        }

    def _list_subkeys(self, hive_name: str, path: str) -> list[str]:
        """List immediate subkeys of a registry key."""
        hive = HIVE_MAP.get(hive_name)
        if hive is None:
            return []

        subkeys: list[str] = []
        try:
            key = winreg.OpenKey(hive, path, 0, winreg.KEY_READ)
        except (FileNotFoundError, PermissionError):
            return subkeys

        try:
            index = 0
            while True:
                try:
                    subkey_name = winreg.EnumKey(key, index)
                    subkeys.append(subkey_name)
                    index += 1
                except OSError:
                    break
        finally:
            winreg.CloseKey(key)

        return subkeys

    def check_services_registry(self) -> list[dict[str, Any]]:
        """Check for new or suspicious entries in the Windows Services registry key."""
        events: list[dict[str, Any]] = []
        try:
            key = winreg.OpenKey(
                winreg.HKEY_LOCAL_MACHINE,
                r"SYSTEM\CurrentControlSet\Services",
                0,
                winreg.KEY_READ,
            )
        except (FileNotFoundError, PermissionError):
            return events

        try:
            index = 0
            while True:
                try:
                    subkey_name = winreg.EnumKey(key, index)
                    subkey = winreg.OpenKey(key, subkey_name, 0, winreg.KEY_READ)

                    image_path = ""
                    try:
                        image_path_value, _ = winreg.QueryValueEx(subkey, "ImagePath")
                        image_path = str(image_path_value)
                    except FileNotFoundError:
                        pass

                    start_type = ""
                    try:
                        start_value, _ = winreg.QueryValueEx(subkey, "Start")
                        start_type = str(start_value)
                    except FileNotFoundError:
                        pass

                    winreg.CloseKey(subkey)

                    if image_path and self._is_suspicious_service(subkey_name, image_path):
                        events.append(self._create_event(
                            event_type="suspicious_service_found",
                            key_id=f"HKLM\\SYSTEM\\CurrentControlSet\\Services\\{subkey_name}",
                            key_description="Windows Services",
                            value_name=subkey_name,
                            value_data=image_path,
                            severity="high",
                            extra_data={
                                "service_name": subkey_name,
                                "image_path": image_path,
                                "start_type": start_type,
                            },
                        ))

                    index += 1
                except OSError:
                    break
        finally:
            winreg.CloseKey(key)

        return events

    def _is_suspicious_service(self, name: str, image_path: str) -> bool:
        """Determine if a service entry looks suspicious."""
        path_lower = image_path.lower()
        suspicious_indicators = [
            "cmd.exe",
            "powershell",
            "pwsh",
            "mshta",
            "wscript",
            "cscript",
            "rundll32",
            "regsvr32",
            "certutil",
            "bitsadmin",
            "cmd /c",
            "cmd /k",
            "\\temp\\",
            "\\tmp\\",
            "\\appdata\\local\\temp\\",
            "http://",
            "https://",
            "ftp://",
            ".vbs",
            ".js",
            ".ps1",
            ".bat",
            ".hta",
            "net user",
            "net group",
        ]

        return any(indicator in path_lower for indicator in suspicious_indicators)

    def _create_event(
        self,
        event_type: str,
        key_id: str,
        key_description: str,
        value_name: str,
        value_data: str,
        severity: str = "medium",
        old_value: str = "",
        extra_data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Create a normalized registry change event."""
        metadata: dict[str, Any] = {
            "registry_key": key_id,
            "registry_key_description": key_description,
            "value_name": value_name,
            "value_data": value_data,
            "monitor_type": "registry",
        }
        if old_value:
            metadata["old_value"] = old_value
        if extra_data:
            metadata.update(extra_data)

        return {
            "timestamp": time.time(),
            "hostname": self._hostname or self._get_hostname(),
            "source": "agent",
            "severity": severity,
            "event_id": "REGISTRY_CHANGE",
            "event_type": event_type,
            "description": f"Registry change: {event_type} in {key_id}\\{value_name}",
            "raw_log": f"{event_type}: {key_id}\\{value_name} = {value_data}",
            "metadata": metadata,
        }

    def _get_hostname(self) -> str:
        """Get the local hostname."""
        import socket
        self._hostname = socket.gethostname()
        return self._hostname
