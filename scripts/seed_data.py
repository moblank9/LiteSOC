#!/usr/bin/env python3
"""
LiteSOC Seed Script
===================
Populates the database with realistic demo data for development and testing.
Run with: python scripts/seed_data.py
"""

import asyncio
import random
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from backend.config import settings
from backend.models.user import User
from backend.models.asset import Asset
from backend.models.agent import Agent
from backend.models.event import SecurityEvent
from backend.models.alert import Alert
from backend.models.incident import Incident
from backend.models.playbook import Playbook, PlaybookAction
from backend.models.threat_intel import ThreatFeed
from backend.models.audit import AuditLog
from backend.core.security import hash_password

ENGINE = create_async_engine(settings.DATABASE_URL, echo=False)
SESSION_FACTORY = async_sessionmaker(ENGINE, class_=AsyncSession, expire_on_commit=False)

NOW = datetime.now(timezone.utc)

# ---------------------------------------------------------------------------
# Helper utilities
# ---------------------------------------------------------------------------

def _uuid() -> str:
    return str(uuid.uuid4())

def _ago(days: int = 0, hours: int = 0, minutes: int = 0, seconds: int = 0) -> datetime:
    return NOW - timedelta(days=days, hours=hours, minutes=minutes, seconds=seconds)

def _random_ip_private() -> str:
    prefixes = ["10.0", "172.16", "192.168"]
    prefix = random.choice(prefixes)
    return f"{prefix}.{random.randint(1, 254)}.{random.randint(1, 254)}"

def _random_mac() -> str:
    return ":".join(f"{random.randint(0, 255):02x}" for _ in range(6))

# ---------------------------------------------------------------------------
# User definitions
# ---------------------------------------------------------------------------

USERS = [
    {
        "id": _uuid(),
        "username": "admin",
        "email": "admin@litesoc.local",
        "full_name": "System Administrator",
        "hashed_password": hash_password("admin123"),
        "role": "admin",
        "is_active": True,
        "created_at": _ago(days=30),
    },
    {
        "id": _uuid(),
        "username": "analyst1",
        "email": "sarah.chen@litesoc.local",
        "full_name": "Sarah Chen",
        "hashed_password": hash_password("analyst123"),
        "role": "analyst",
        "is_active": True,
        "created_at": _ago(days=25),
    },
    {
        "id": _uuid(),
        "username": "analyst2",
        "email": "mike.rodriguez@litesoc.local",
        "full_name": "Mike Rodriguez",
        "hashed_password": hash_password("analyst123"),
        "role": "analyst",
        "is_active": True,
        "created_at": _ago(days=20),
    },
    {
        "id": _uuid(),
        "username": "auditor",
        "email": "audit@litesoc.local",
        "full_name": "Compliance Auditor",
        "hashed_password": hash_password("auditor123"),
        "role": "auditor",
        "is_active": True,
        "created_at": _ago(days=15),
    },
    {
        "id": _uuid(),
        "username": "readonly",
        "email": "viewer@litesoc.local",
        "full_name": "Read Only User",
        "hashed_password": hash_password("readonly123"),
        "role": "readonly",
        "is_active": True,
        "created_at": _ago(days=10),
    },
]

ADMIN_ID = USERS[0]["id"]
ANALYST1_ID = USERS[1]["id"]
ANALYST2_ID = USERS[2]["id"]

# ---------------------------------------------------------------------------
# Asset definitions
# ---------------------------------------------------------------------------

ASSET_TEMPLATES = [
    {"hostname": "webserver-01", "os_type": "linux", "os_version": "Ubuntu 22.04 LTS", "asset_type": "server", "department": "Engineering", "location": "US-East-1"},
    {"hostname": "webserver-02", "os_type": "linux", "os_version": "Ubuntu 22.04 LTS", "asset_type": "server", "department": "Engineering", "location": "US-East-1"},
    {"hostname": "db-master", "os_type": "linux", "os_version": "Rocky Linux 9.3", "asset_type": "server", "department": "Engineering", "location": "US-East-1"},
    {"hostname": "db-replica-01", "os_type": "linux", "os_version": "Rocky Linux 9.3", "asset_type": "server", "department": "Engineering", "location": "US-West-2"},
    {"hostname": "db-replica-02", "os_type": "linux", "os_version": "Rocky Linux 9.3", "asset_type": "server", "department": "Engineering", "location": "US-West-2"},
    {"hostname": "app-server-01", "os_type": "linux", "os_version": "Debian 12", "asset_type": "server", "department": "Engineering", "location": "US-East-1"},
    {"hostname": "app-server-02", "os_type": "linux", "os_version": "Debian 12", "asset_type": "server", "department": "Engineering", "location": "US-East-1"},
    {"hostname": "mail-server", "os_type": "linux", "os_version": "Ubuntu 22.04 LTS", "asset_type": "server", "department": "IT", "location": "US-East-1"},
    {"hostname": "dns-primary", "os_type": "linux", "os_version": "Alpine 3.19", "asset_type": "server", "department": "IT", "location": "US-East-1"},
    {"hostname": "workstation-john", "os_type": "windows", "os_version": "Windows 11 Pro 23H2", "asset_type": "workstation", "department": "Engineering", "location": "NYC-Office"},
    {"hostname": "workstation-sarah", "os_type": "windows", "os_version": "Windows 11 Pro 23H2", "asset_type": "workstation", "department": "Security", "location": "NYC-Office"},
    {"hostname": "workstation-mike", "os_type": "windows", "os_version": "Windows 10 Pro 22H2", "asset_type": "workstation", "department": "Security", "location": "NYC-Office"},
    {"hostname": "workstation-lisa", "os_type": "windows", "os_version": "Windows 11 Pro 23H2", "asset_type": "workstation", "department": "Finance", "location": "SF-Office"},
    {"hostname": "dev-laptop-kumar", "os_type": "linux", "os_version": "Ubuntu 23.10", "asset_type": "workstation", "department": "Engineering", "location": "Remote"},
    {"hostname": "jump-box", "os_type": "linux", "os_version": "Amazon Linux 2023", "asset_type": "server", "department": "IT", "location": "US-East-1"},
]

ASSETS = []
for tmpl in ASSET_TEMPLATES:
    asset = {
        "id": _uuid(),
        "hostname": tmpl["hostname"],
        "ip_address": _random_ip_private(),
        "mac_address": _random_mac(),
        "os_type": tmpl["os_type"],
        "os_version": tmpl["os_version"],
        "asset_type": tmpl["asset_type"],
        "department": tmpl["department"],
        "location": tmpl["location"],
        "criticality": random.choice(["low", "medium", "high", "critical"]),
        "is_online": random.random() > 0.2,
        "last_seen": _ago(minutes=random.randint(1, 120)),
        "created_at": _ago(days=random.randint(5, 30)),
    }
    if tmpl["asset_type"] == "server":
        asset["criticality"] = random.choice(["high", "critical"])
    ASSETS.append(asset)

# ---------------------------------------------------------------------------
# Agent definitions
# ---------------------------------------------------------------------------

AGENT_DEFINITIONS = [
    {"hostname": "webserver-01", "os_type": "linux", "version": "1.2.0"},
    {"hostname": "webserver-02", "os_type": "linux", "version": "1.2.0"},
    {"hostname": "db-master", "os_type": "linux", "version": "1.2.0"},
    {"hostname": "db-replica-01", "os_type": "linux", "version": "1.1.5"},
    {"hostname": "db-replica-02", "os_type": "linux", "version": "1.1.5"},
    {"hostname": "app-server-01", "os_type": "linux", "version": "1.2.0"},
    {"hostname": "workstation-john", "os_type": "windows", "version": "1.2.0"},
    {"hostname": "workstation-sarah", "os_type": "windows", "version": "1.1.5"},
]

AGENTS = []
for tmpl in AGENT_DEFINITIONS:
    asset = next(a for a in ASSETS if a["hostname"] == tmpl["hostname"])
    is_online = random.random() > 0.25
    AGENTS.append({
        "id": _uuid(),
        "hostname": tmpl["hostname"],
        "asset_id": asset["id"],
        "api_key": _uuid(),
        "os_type": tmpl["os_type"],
        "agent_version": tmpl["version"],
        "ip_address": asset["ip_address"],
        "is_online": is_online,
        "last_heartbeat": _ago(seconds=random.randint(5, 600)) if is_online else _ago(hours=random.randint(2, 48)),
        "registered_at": _ago(days=random.randint(5, 25)),
        "metadata": {
            "cpu_count": random.choice([2, 4, 8, 16]),
            "memory_gb": random.choice([8, 16, 32, 64]),
            "disk_gb": random.choice([256, 512, 1024, 2048]),
        },
    })

# ---------------------------------------------------------------------------
# Security event definitions
# ---------------------------------------------------------------------------

EVENT_TYPES = [
    {
        "event_type": "authentication",
        "events": [
            {"action": "failed", "protocol": "ssh", "severity": "low", "descriptions": [
                "Failed password for root from {ip}",
                "Failed keyboard-interactive authentication for user deploy from {ip}",
                "Invalid user test from {ip}",
            ]},
            {"action": "failed", "protocol": "ssh", "severity": "medium", "descriptions": [
                "Multiple failed SSH attempts from {ip} for user admin",
                "Brute force pattern detected for user root from {ip}",
            ]},
            {"action": "success", "protocol": "ssh", "severity": "info", "descriptions": [
                "Accepted publickey for deploy from {ip}",
                "Accepted password for john from {ip}",
            ]},
            {"action": "success", "protocol": "rdp", "severity": "info", "descriptions": [
                "Successful RDP login from {ip} for user john",
            ]},
            {"action": "failed", "protocol": "rdp", "severity": "low", "descriptions": [
                "RDP authentication failure from {ip} for user administrator",
            ]},
        ],
    },
    {
        "event_type": "network",
        "events": [
            {"action": "connection", "severity": "info", "descriptions": [
                "Outbound connection to {ext_ip}:443 from {ip}",
                "DNS query for {domain}",
            ]},
            {"action": "suspicious", "severity": "high", "descriptions": [
                "Connection to known C2 server {ext_ip}:4444 from {ip}",
                "Unusual outbound data transfer of 2.3 GB from {ip}",
                "DNS tunneling pattern detected from {ip}",
            ]},
            {"action": "blocked", "severity": "medium", "descriptions": [
                "Firewall blocked inbound connection from {ext_ip}:22 to {ip}",
                "Outbound connection to blocklisted IP {ext_ip} prevented",
            ]},
        ],
    },
    {
        "event_type": "process",
        "events": [
            {"action": "created", "severity": "info", "descriptions": [
                "Process /usr/bin/curl spawned by root",
                "Scheduled task \\Microsoft\\Windows\\Defrag scheduled",
            ]},
            {"action": "suspicious", "severity": "high", "descriptions": [
                "Suspicious PowerShell execution: Invoke-WebRequest from hidden window on {ip}",
                "Encoded PowerShell command detected on {ip}",
                "Process injection into explorer.exe on {ip}",
                "Mimikatz-like credential dumping tool detected on {ip}",
            ]},
            {"action": "terminated", "severity": "medium", "descriptions": [
                "Process /tmp/.hidden/miner terminated by EDR on {ip}",
                "Suspicious script /dev/shm/update.sh killed on {ip}",
            ]},
        ],
    },
    {
        "event_type": "file",
        "events": [
            {"action": "created", "severity": "info", "descriptions": [
                "New file /var/log/auth.log.1 rotated",
                "Configuration file /etc/nginx/nginx.conf modified",
            ]},
            {"action": "modified", "severity": "medium", "descriptions": [
                "SSH authorized_keys modified for user deploy on {ip}",
                "Crontab modified for user root on {ip}",
                "/etc/passwd modified on {ip}",
            ]},
            {"action": "suspicious", "severity": "high", "descriptions": [
                "Suspicious ELF binary /tmp/.cache/X11-unix/.X11-lock created on {ip}",
                "Ransomware note README_DECRYPT.txt created on {ip}",
                "Web shell /var/www/html/shell.php uploaded on {ip}",
            ]},
        ],
    },
    {
        "event_type": "system",
        "events": [
            {"action": "info", "severity": "info", "descriptions": [
                "System reboot detected on {ip}",
                "Package manager update completed on {ip}",
                "Service nginx restarted on {ip}",
            ]},
            {"action": "anomaly", "severity": "medium", "descriptions": [
                "CPU usage spike to 98% for 15 minutes on {ip}",
                "Disk usage exceeded 90% on {ip}",
                "Memory usage critical at 95% on {ip}",
            ]},
            {"action": "policy_violation", "severity": "medium", "descriptions": [
                "Unauthorized service docker started on {ip}",
                "USB device connected against policy on {ip}",
            ]},
        ],
    },
]

EXTERNAL_IPS = [
    "203.0.113.42", "198.51.100.17", "192.0.2.88", "104.236.228.48",
    "45.77.65.211", "185.220.101.34", "176.111.174.26", "91.189.88.162",
    "89.248.167.131", "141.98.10.63", "185.56.83.83", "77.247.181.162",
]

INTERNAL_IPS = list({a["ip_address"] for a in ASSETS})

DOMAINS = [
    "updates.microsoft.com", "dl.google.com", "archive.ubuntu.com",
    "cdn.jsdelivr.net", "registry.npmjs.org", "pypi.org",
    "malware-c2.evil.com", "data.exfil.badnet.org", "cryptominer.pool.io",
    "phishing-site.scam.net", "tor-relay.hidden.xyz", "paste.ee",
]

EVENTS = []
for day_offset in range(7):
    event_date = _ago(days=day_offset)
    num_events = random.randint(20, 40) if day_offset > 0 else random.randint(10, 20)
    for _ in range(num_events):
        type_group = random.choice(EVENT_TYPES)
        event_def = random.choice(type_group["events"])
        src_asset = random.choice(ASSETS)
        description_template = random.choice(event_def["descriptions"])
        description = description_template.format(
            ip=src_asset["ip_address"],
            ext_ip=random.choice(EXTERNAL_IPS),
            domain=random.choice(DOMAINS),
        )
        ts = event_date - timedelta(
            hours=random.randint(0, 23),
            minutes=random.randint(0, 59),
            seconds=random.randint(0, 59),
        )
        EVENTS.append({
            "id": _uuid(),
            "event_type": type_group["event_type"],
            "action": event_def["action"],
            "severity": event_def["severity"],
            "source_ip": src_asset["ip_address"],
            "destination_ip": random.choice(INTERNAL_IPS + EXTERNAL_IPS),
            "hostname": src_asset["hostname"],
            "asset_id": src_asset["id"],
            "user": random.choice(["root", "john", "sarah", "deploy", "mike", "SYSTEM", "localadmin"]),
            "protocol": random.choice(["ssh", "rdp", "https", "http", "dns", "tcp", "udp", None]),
            "description": description,
            "raw_log": f"<13>1 {ts.strftime('%Y-%m-%dT%H:%M:%S')} {src_asset['hostname']} litesoc-agent - - - {description}",
            "agent_id": next((a["id"] for a in AGENTS if a["hostname"] == src_asset["hostname"]), None),
            "timestamp": ts,
            "ingested_at": ts + timedelta(seconds=random.randint(1, 30)),
            "processed": True,
        })

EVENTS.sort(key=lambda e: e["timestamp"], reverse=True)

# ---------------------------------------------------------------------------
# Alert definitions
# ---------------------------------------------------------------------------

ALERT_DEFINITIONS = [
    {
        "title": "SSH Brute Force Attack - Multiple Targets",
        "description": "Detected 47 failed SSH authentication attempts from external IP 45.77.65.211 targeting webserver-01 and webserver-02 within 10 minutes.",
        "severity": "high",
        "status": "open",
        "category": "brute_force",
        "mitre_tactic": "initial-access",
        "mitre_technique": "T1110.001",
        "source_event_count": 47,
        "created_at": _ago(hours=3),
    },
    {
        "title": "Suspicious PowerShell Execution",
        "description": "Encoded PowerShell command executed from hidden window on workstation-john. Command appears to download and execute a remote payload.",
        "severity": "critical",
        "status": "in_progress",
        "assigned_to": ANALYST1_ID,
        "category": "malware_execution",
        "mitre_tactic": "execution",
        "mitre_technique": "T1059.001",
        "source_event_count": 3,
        "created_at": _ago(hours=8),
    },
    {
        "title": "Potential Lateral Movement via RDP",
        "description": "Unusual RDP connection chain detected: workstation-sarah -> db-replica-01 -> app-server-01. This sequence does not match normal access patterns.",
        "severity": "high",
        "status": "in_progress",
        "assigned_to": ANALYST2_ID,
        "category": "lateral_movement",
        "mitre_tactic": "lateral-movement",
        "mitre_technique": "T1021.001",
        "source_event_count": 12,
        "created_at": _ago(hours=12),
    },
    {
        "title": "C2 Communication Detected",
        "description": "Beaconing pattern detected to IP 185.220.101.34 on port 4444 from app-server-02. Communication interval matches known APT29 infrastructure.",
        "severity": "critical",
        "status": "open",
        "category": "command_and_control",
        "mitre_tactic": "command-and-control",
        "mitre_technique": "T1071.001",
        "source_event_count": 156,
        "created_at": _ago(hours=1),
    },
    {
        "title": "Web Shell Upload Detected",
        "description": "PHP web shell uploaded to /var/www/html/shell.php on webserver-01. File hashes match known China Chopper variant.",
        "severity": "critical",
        "status": "in_progress",
        "assigned_to": ANALYST1_ID,
        "category": "initial_access",
        "mitre_tactic": "persistence",
        "mitre_technique": "T1505.003",
        "source_event_count": 1,
        "created_at": _ago(hours=5),
    },
    {
        "title": "Unauthorized Crontab Modification",
        "description": "Crontab for root user modified on db-master to execute /tmp/.cache/X11-unix/.X11-lock every 5 minutes. Binary flagged as cryptominer.",
        "severity": "high",
        "status": "open",
        "category": "persistence",
        "mitre_tactic": "persistence",
        "mitre_technique": "T1053.003",
        "source_event_count": 2,
        "created_at": _ago(hours=6),
    },
    {
        "title": "DNS Tunneling Activity",
        "description": "Unusual DNS query volume (2,847 queries in 5 minutes) from workstation-lisa to subdomains of data.exfil.badog. Pattern consistent with DNS tunneling.",
        "severity": "high",
        "status": "in_progress",
        "assigned_to": ANALYST2_ID,
        "category": "exfiltration",
        "mitre_tactic": "exfiltration",
        "mitre_technique": "T1048.003",
        "source_event_count": 2847,
        "created_at": _ago(hours=18),
    },
    {
        "title": "Suspicious SSH Authorized Keys Change",
        "description": "SSH authorized_keys file modified for user 'deploy' on db-replica-01. New key added: ssh-rsa AAAAB3... (not in known key inventory).",
        "severity": "medium",
        "status": "open",
        "category": "persistence",
        "mitre_tactic": "persistence",
        "mitre_technique": "T1098.004",
        "source_event_count": 1,
        "created_at": _ago(hours=10),
    },
    {
        "title": "Credential Dumping Tool Detected",
        "description": "Mimikatz-like tool execution detected on workstation-sarah via process monitoring. Command line: sekurlsa::logonpasswords",
        "severity": "critical",
        "status": "resolved",
        "assigned_to": ANALYST1_ID,
        "category": "credential_access",
        "mitre_tactic": "credential-access",
        "mitre_technique": "T1003.001",
        "source_event_count": 1,
        "created_at": _ago(days=2),
        "resolved_at": _ago(days=1, hours=12),
    },
    {
        "title": "Mass Data Exfiltration Attempt",
        "description": "Unusual outbound data transfer of 2.3 GB detected from app-server-02 to external IP 91.189.88.162 via HTTPS during off-hours (2:30 AM UTC).",
        "severity": "critical",
        "status": "resolved",
        "assigned_to": ANALYST2_ID,
        "category": "exfiltration",
        "mitre_tactic": "exfiltration",
        "mitre_technique": "T1041",
        "source_event_count": 1,
        "created_at": _ago(days=3),
        "resolved_at": _ago(days=2, hours=6),
    },
    {
        "title": "Privilege Escalation via Sudo Misconfiguration",
        "description": "User 'deploy' on jump-box successfully ran sudo su without password prompt. Sudoers file may be misconfigured.",
        "severity": "medium",
        "status": "resolved",
        "assigned_to": ANALYST1_ID,
        "category": "privilege_escalation",
        "mitre_tactic": "privilege-escalation",
        "mitre_technique": "T1548.003",
        "source_event_count": 1,
        "created_at": _ago(days=4),
        "resolved_at": _ago(days=3),
    },
    {
        "title": "Ransomware Indicator on Filesystem",
        "description": "README_DECRYPT.txt ransomware note detected on workstation-mike. No encryption activity observed yet — possible dry run or detonation test.",
        "severity": "critical",
        "status": "open",
        "category": "malware_execution",
        "mitre_tactic": "impact",
        "mitre_technique": "T1486",
        "source_event_count": 1,
        "created_at": _ago(hours=2),
    },
    {
        "title": "Abnormal Login Hours - Administrator Account",
        "description": "Admin account login detected from IP 77.247.181.162 at 03:47 UTC. This IP has not been seen in previous authentication logs.",
        "severity": "medium",
        "status": "triaged",
        "assigned_to": ANALYST1_ID,
        "category": "anomalous_access",
        "mitre_tactic": "initial-access",
        "mitre_technique": "T1078",
        "source_event_count": 1,
        "created_at": _ago(hours=14),
    },
    {
        "title": "Unauthorized Service Installation",
        "description": "Docker service started on dns-primary. Docker is not an approved service on DNS infrastructure per security policy SEC-POL-004.",
        "severity": "medium",
        "status": "triaged",
        "assigned_to": ANALYST2_ID,
        "category": "policy_violation",
        "mitre_tactic": "defense-evasion",
        "mitre_technique": "T1562.001",
        "source_event_count": 1,
        "created_at": _ago(days=1),
    },
    {
        "title": "Expired TLS Certificate on Mail Server",
        "description": "TLS certificate for mail-server expired 3 days ago. Server is now accepting connections without TLS, exposing credentials in transit.",
        "severity": "high",
        "status": "open",
        "category": "configuration",
        "mitre_tactic": "collection",
        "mitre_technique": "T1557",
        "source_event_count": 1,
        "created_at": _ago(days=3),
    },
    {
        "title": "Kubernetes Pod Security Violation",
        "description": "Container running as root in privileged mode detected in production namespace on app-server-01.",
        "severity": "medium",
        "status": "open",
        "category": "policy_violation",
        "mitre_tactic": "defense-evasion",
        "mitre_technique": "T1611",
        "source_event_count": 1,
        "created_at": _ago(hours=22),
    },
    {
        "title": "USB Device Connected Against Policy",
        "description": "USB mass storage device connected to workstation-lisa. Policy SEC-POL-007 prohibits removable media on finance workstations.",
        "severity": "low",
        "status": "triaged",
        "assigned_to": ANALYST1_ID,
        "category": "policy_violation",
        "mitre_tactic": "collection",
        "mitre_technique": "T1091",
        "source_event_count": 1,
        "created_at": _ago(days=2, hours=8),
    },
    {
        "title": "Multiple Failed Login Attempts - Service Account",
        "description": "Service account 'svc-backup' failed authentication 23 times from db-replica-02. Account may be compromised or credentials rotated.",
        "severity": "medium",
        "status": "open",
        "category": "brute_force",
        "mitre_tactic": "credential-access",
        "mitre_technique": "T1110",
        "source_event_count": 23,
        "created_at": _ago(hours=16),
    },
    {
        "title": "Suspicious Scheduled Task Created",
        "description": "New scheduled task 'WindowsUpdate' created on workstation-mike pointing to C:\\Users\\Public\\update.exe. Task runs every 15 minutes.",
        "severity": "high",
        "status": "in_progress",
        "assigned_to": ANALYST2_ID,
        "category": "persistence",
        "mitre_tactic": "persistence",
        "mitre_technique": "T1053.005",
        "source_event_count": 1,
        "created_at": _ago(hours=7),
    },
    {
        "title": "Network Scan Detected from Internal Host",
        "description": "Port scan (SYN scan, all 65535 ports) detected from dev-laptop-kumar targeting the 10.0.1.0/24 subnet. May be unauthorized security testing.",
        "severity": "medium",
        "status": "open",
        "category": "reconnaissance",
        "mitre_tactic": "discovery",
        "mitre_technique": "T1046",
        "source_event_count": 65535,
        "created_at": _ago(hours=20),
    },
    {
        "title": "SSH Root Login from External IP",
        "description": "Direct SSH root login accepted from external IP 141.98.10.63 on jump-box. External root access is prohibited by policy.",
        "severity": "high",
        "status": "open",
        "category": "unauthorized_access",
        "mitre_tactic": "initial-access",
        "mitre_technique": "T1078.004",
        "source_event_count": 1,
        "created_at": _ago(hours=4),
    },
    {
        "title": "High Volume Authentication Failures",
        "description": "Over 500 failed authentication events across all Linux servers in the last hour. Potential distributed brute force attack.",
        "severity": "high",
        "status": "open",
        "category": "brute_force",
        "mitre_tactic": "credential-access",
        "mitre_technique": "T1110.001",
        "source_event_count": 523,
        "created_at": _ago(hours=9),
    },
    {
        "title": "Potential SQL Injection on Web Application",
        "description": "SQL injection payload detected in HTTP request parameters on webserver-01. Request contained UNION-based injection attempt.",
        "severity": "high",
        "status": "triaged",
        "assigned_to": ANALYST1_ID,
        "category": "web_attack",
        "mitre_tactic": "initial-access",
        "mitre_technique": "T1190",
        "source_event_count": 15,
        "created_at": _ago(days=1, hours=6),
    },
    {
        "title": "Agent Heartbeat Lost - db-replica-02",
        "description": "Agent on db-replica-02 has not sent a heartbeat in 4 hours. Agent may be disabled, network partition, or host compromise.",
        "severity": "medium",
        "status": "open",
        "category": "availability",
        "mitre_tactic": "",
        "mitre_technique": "",
        "source_event_count": 0,
        "created_at": _ago(hours=4),
    },
    {
        "title": "New Admin User Created Without Approval",
        "description": "New administrative user 'temp-admin' created on mail-server without a corresponding change request. Possible unauthorized persistence.",
        "severity": "high",
        "status": "open",
        "category": "policy_violation",
        "mitre_tactic": "persistence",
        "mitre_technique": "T1136.001",
        "source_event_count": 1,
        "created_at": _ago(hours=11),
    },
]

ALERTS = []
for alert_def in ALERT_DEFINITIONS:
    alert_id = _uuid()
    created = alert_def["created_at"]
    ALERTS.append({
        "id": alert_id,
        "title": alert_def["title"],
        "description": alert_def["description"],
        "severity": alert_def["severity"],
        "status": alert_def["status"],
        "category": alert_def["category"],
        "assigned_to": alert_def.get("assigned_to"),
        "mitre_tactic": alert_def.get("mitre_tactic", ""),
        "mitre_technique": alert_def.get("mitre_technique", ""),
        "source_event_count": alert_def.get("source_event_count", 1),
        "created_at": created,
        "updated_at": created + timedelta(hours=random.randint(1, 6)),
        "resolved_at": alert_def.get("resolved_at"),
        "tags": [],
        "notes": "",
    })

# ---------------------------------------------------------------------------
# Incident definitions
# ---------------------------------------------------------------------------

INCIDENT_DEFINITIONS = [
    {
        "title": "APT29 C2 Beaconing Activity",
        "description": "Active C2 communication detected from app-server-02 to known APT29 infrastructure. Initial beacon identified via network anomaly detection.",
        "severity": "critical",
        "status": "investigation",
        "incident_commander": ANALYST1_ID,
        "related_alert_ids": [a["id"] for a in ALERTS if "C2 Communication" in a["title"]],
        "created_at": _ago(hours=1),
        "timeline": [
            {"time": _ago(hours=1), "action": "Incident created", "actor": "system"},
            {"time": _ago(hours=1, minutes=5), "action": "Assigned to Sarah Chen as IC", "actor": "admin"},
            {"time": _ago(hours=1, minutes=15), "action": "Initial triage: confirmed C2 beaconing", "actor": "analyst1"},
            {"time": _ago(hours=1, minutes=30), "action": "Network isolation of app-server-02 initiated", "actor": "analyst1"},
        ],
    },
    {
        "title": "Ransomware Detonation - Workstation Group",
        "description": "Ransomware indicators detected on workstation-mike. Potential patient zero for a broader ransomware campaign targeting the finance department.",
        "severity": "critical",
        "status": "containment",
        "incident_commander": ADMIN_ID,
        "related_alert_ids": [a["id"] for a in ALERTS if "Ransomware" in a["title"]],
        "created_at": _ago(hours=2),
        "timeline": [
            {"time": _ago(hours=2), "action": "Incident created", "actor": "system"},
            {"time": _ago(hours=1, minutes=55), "action": "Escalated to Incident Commander", "actor": "analyst1"},
            {"time": _ago(hours=1, minutes=45), "action": "Network isolation of workstation-mike", "actor": "admin"},
            {"time": _ago(hours=1, minutes=30), "action": "Finance department endpoints placed on monitoring", "actor": "admin"},
            {"time": _ago(hours=1, minutes=15), "action": "Forensic image of workstation-mike initiated", "actor": "analyst2"},
        ],
    },
    {
        "title": "Credential Compromise - Deploy Service Account",
        "description": "Multiple indicators suggest the 'deploy' service account credentials have been compromised. Unauthorized SSH key additions and lateral movement observed.",
        "severity": "high",
        "status": "investigation",
        "incident_commander": ANALYST2_ID,
        "related_alert_ids": [a["id"] for a in ALERTS if "deploy" in a["title"].lower() or "SSH Authorized" in a["title"] or "Lateral Movement" in a["title"]],
        "created_at": _ago(hours=12),
        "timeline": [
            {"time": _ago(hours=12), "action": "Incident created from correlated alerts", "actor": "system"},
            {"time": _ago(hours=11, minutes=30), "action": "Assigned to Mike Rodriguez as IC", "actor": "admin"},
            {"time": _ago(hours=11), "action": "Deploy service account credentials rotated", "actor": "analyst2"},
            {"time": _ago(hours=10, minutes=30), "action": "Affected hosts enumerated: 5 systems", "actor": "analyst2"},
        ],
    },
    {
        "title": "Data Exfiltration via DNS Tunneling",
        "description": "DNS tunneling activity from workstation-lisa likely used to exfiltrate financial data. Investigation ongoing to determine scope of compromised data.",
        "severity": "high",
        "status": "investigation",
        "incident_commander": ANALYST1_ID,
        "related_alert_ids": [a["id"] for a in ALERTS if "DNS Tunneling" in a["title"] or "Exfiltration" in a["title"]],
        "created_at": _ago(hours=18),
        "timeline": [
            {"time": _ago(hours=18), "action": "Incident created", "actor": "system"},
            {"time": _ago(hours=17, minutes=30), "action": "Workstation-lisa network quarantine", "actor": "analyst1"},
            {"time": _ago(hours=17), "action": "DNS logs exported for forensic analysis", "actor": "analyst1"},
            {"time": _ago(hours=16), "action": "Blocklisted exfiltration domain at DNS level", "actor": "analyst2"},
        ],
    },
    {
        "title": "Brute Force Campaign - Web Servers",
        "description": "Coordinated brute force attack targeting SSH on webserver-01 and webserver-02 from multiple external IPs. Appears to be credential stuffing attempt.",
        "severity": "high",
        "status": "eradication",
        "incident_commander": ANALYST2_ID,
        "related_alert_ids": [a["id"] for a in ALERTS if "Brute Force" in a["title"] or "SSH Root" in a["title"]],
        "created_at": _ago(days=1),
        "timeline": [
            {"time": _ago(days=1), "action": "Incident created", "actor": "system"},
            {"time": _ago(days=1, hours=-1), "action": "IC assigned", "actor": "admin"},
            {"time": _ago(days=1, hours=-2), "action": "Attacker IPs blocked at network perimeter", "actor": "analyst2"},
            {"time": _ago(days=1, hours=-4), "action": "SSH key-based auth enforced on web servers", "actor": "analyst2"},
            {"time": _ago(days=1, hours=-6), "action": "Password policy review initiated", "actor": "analyst2"},
        ],
    },
    {
        "title": "Unauthorized Infrastructure Modification",
        "description": "Docker service started on dns-primary and new admin user created on mail-server without change requests. Indicates possible insider threat or compromised privileged account.",
        "severity": "medium",
        "status": "detection",
        "incident_commander": ADMIN_ID,
        "related_alert_ids": [a["id"] for a in ALERTS if "Unauthorized" in a["title"] and ("Docker" in a["title"] or "Admin User" in a["title"])],
        "created_at": _ago(hours=22),
        "timeline": [
            {"time": _ago(hours=22), "action": "Incident created", "actor": "system"},
            {"time": _ago(hours=21), "action": "Preliminary investigation started", "actor": "admin"},
        ],
    },
    {
        "title": "SQL Injection Campaign Against Web Application",
        "description": "Repeated SQL injection attempts targeting the public-facing web application on webserver-01. Attack appears automated and ongoing.",
        "severity": "high",
        "status": "containment",
        "incident_commander": ANALYST1_ID,
        "related_alert_ids": [a["id"] for a in ALERTS if "SQL Injection" in a["title"]],
        "created_at": _ago(days=1, hours=6),
        "timeline": [
            {"time": _ago(days=1, hours=6), "action": "Incident created", "actor": "system"},
            {"time": _ago(days=1, hours=5), "action": "WAF rules updated to block injection patterns", "actor": "analyst1"},
            {"time": _ago(days=1, hours=4), "action": "Application logs reviewed — no successful exploitation found", "actor": "analyst1"},
            {"time": _ago(days=1, hours=3), "action": "Source IPs added to blocklist", "actor": "analyst2"},
        ],
    },
]

INCIDENTS = []
for inc_def in INCIDENT_DEFINITIONS:
    inc_id = _uuid()
    INCIDENTS.append({
        "id": inc_id,
        "title": inc_def["title"],
        "description": inc_def["description"],
        "severity": inc_def["severity"],
        "status": inc_def["status"],
        "incident_commander": inc_def["incident_commander"],
        "related_alert_ids": inc_def["related_alert_ids"],
        "created_at": inc_def["created_at"],
        "updated_at": inc_def["created_at"] + timedelta(hours=random.randint(1, 6)),
        "resolved_at": None if inc_def["status"] not in ("resolved", "closed") else inc_def["created_at"] + timedelta(days=1),
        "timeline": inc_def["timeline"],
    })

# ---------------------------------------------------------------------------
# Playbook definitions
# ---------------------------------------------------------------------------

PLAYBOOKS = [
    {
        "id": _uuid(),
        "name": "Block IP Temporarily",
        "description": "Blocks a source IP address at the network firewall for a configurable duration, then automatically removes the block.",
        "trigger_type": "manual",
        "enabled": True,
        "created_at": _ago(days=15),
        "created_by": ADMIN_ID,
        "actions": [
            {
                "id": _uuid(),
                "order": 1,
                "action_type": "firewall_block",
                "name": "Block IP at Firewall",
                "config": {"ip": "{{ source_ip }}", "duration_minutes": 60},
            },
            {
                "id": _uuid(),
                "order": 2,
                "action_type": "notification",
                "name": "Notify Security Team",
                "config": {"channel": "email", "recipients": ["security@litesoc.local"], "message": "IP {{ source_ip }} blocked for 60 minutes due to alert: {{ alert_title }}"},
            },
            {
                "id": _uuid(),
                "order": 3,
                "action_type": "wait",
                "name": "Wait for Block Duration",
                "config": {"duration_minutes": 60},
            },
            {
                "id": _uuid(),
                "order": 4,
                "action_type": "firewall_unblock",
                "name": "Remove IP Block",
                "config": {"ip": "{{ source_ip }}"},
            },
            {
                "id": _uuid(),
                "order": 5,
                "action_type": "update_alert",
                "name": "Update Alert Notes",
                "config": {"alert_id": "{{ alert_id }}", "note": "IP {{ source_ip }} was blocked and unblocked automatically by playbook."},
            },
        ],
    },
    {
        "id": _uuid(),
        "name": "Isolate Host from Network",
        "description": "Performs network isolation of a compromised host by moving it to a quarantine VLAN and collecting forensic data.",
        "trigger_type": "manual",
        "enabled": True,
        "created_at": _ago(days=12),
        "created_by": ADMIN_ID,
        "actions": [
            {
                "id": _uuid(),
                "order": 1,
                "action_type": "network_isolate",
                "name": "Move to Quarantine VLAN",
                "config": {"hostname": "{{ hostname }}", "quarantine_vlan": 999},
            },
            {
                "id": _uuid(),
                "order": 2,
                "action_type": "snapshot",
                "name": "Create Forensic Snapshot",
                "config": {"hostname": "{{ hostname }}", "snapshot_type": "memory_and_disk", "storage": "forensics-bucket"},
            },
            {
                "id": _uuid(),
                "order": 3,
                "action_type": "notification",
                "name": "Notify IC and Team",
                "config": {"channel": "slack", "recipients": ["#incident-response"], "message": "Host {{ hostname }} isolated and snapshot created for incident {{ incident_id }}"},
            },
            {
                "id": _uuid(),
                "order": 4,
                "action_type": "update_asset",
                "name": "Mark Asset as Quarantined",
                "config": {"hostname": "{{ hostname }}", "status": "quarantined", "quarantine_reason": "Incident {{ incident_id }}"},
            },
        ],
    },
    {
        "id": _uuid(),
        "name": "Disable Compromised Account",
        "description": "Disables a compromised user account across all systems, forces password reset, and reviews recent access patterns.",
        "trigger_type": "manual",
        "enabled": True,
        "created_at": _ago(days=8),
        "created_by": ANALYST1_ID,
        "actions": [
            {
                "id": _uuid(),
                "order": 1,
                "action_type": "account_disable",
                "name": "Disable User Account",
                "config": {"username": "{{ username }}", "disable_all_systems": True},
            },
            {
                "id": _uuid(),
                "order": 2,
                "action_type": "session_revoke",
                "name": "Revoke All Active Sessions",
                "config": {"username": "{{ username }}"},
            },
            {
                "id": _uuid(),
                "order": 3,
                "action_type": "access_review",
                "name": "Generate Access Review Report",
                "config": {"username": "{{ username }}", "time_range_hours": 168, "output_format": "csv"},
            },
            {
                "id": _uuid(),
                "order": 4,
                "action_type": "notification",
                "name": "Notify Account Owner and Manager",
                "config": {"channel": "email", "recipients": ["{{ username }}@company.com", "{{ username }}_manager@company.com"], "message": "Your account has been disabled due to suspected compromise. Please contact the security team."},
            },
        ],
    },
    {
        "id": _uuid(),
        "name": "Ransomware Containment",
        "description": "Automated ransomware containment playbook: isolate host, kill suspicious processes, block lateral movement paths, and preserve evidence.",
        "trigger_type": "auto",
        "auto_trigger_condition": "severity == 'critical' AND category == 'malware_execution' AND tags CONTAINS 'ransomware'",
        "enabled": True,
        "created_at": _ago(days=5),
        "created_by": ADMIN_ID,
        "actions": [
            {
                "id": _uuid(),
                "order": 1,
                "action_type": "network_isolate",
                "name": "Immediate Network Isolation",
                "config": {"hostname": "{{ hostname }}", "quarantine_vlan": 999, "priority": "critical"},
            },
            {
                "id": _uuid(),
                "order": 2,
                "action_type": "process_kill",
                "name": "Kill Suspicious Processes",
                "config": {"hostname": "{{ hostname }}", "process_patterns": ["*.encrypt", "*.locked", "vssadmin.exe", "bcdedit.exe"]},
            },
            {
                "id": _uuid(),
                "order": 3,
                "action_type": "snapshot",
                "name": "Memory and Disk Snapshot",
                "config": {"hostname": "{{ hostname }}", "snapshot_type": "memory_and_disk"},
            },
            {
                "id": _uuid(),
                "order": 4,
                "action_type": "create_incident",
                "name": "Auto-Create Incident",
                "config": {"title": "Ransomware Containment - {{ hostname }}", "severity": "critical", "assign_to": "on-call-ic"},
            },
            {
                "id": _uuid(),
                "order": 5,
                "action_type": "notification",
                "name": "Escalation Notification",
                "config": {"channel": "all", "recipients": ["#security-incident", "security-leadership@company.com"], "message": "RANSOMWARE CONTAINMENT ACTIVATED for {{ hostname }}. Incident auto-created."},
            },
        ],
    },
    {
        "id": _uuid(),
        "name": "Threat Intel IOC Sweep",
        "description": "Sweeps all monitored hosts for indicators of compromise (IOCs) from a specified threat intelligence feed or IOC list.",
        "trigger_type": "manual",
        "enabled": True,
        "created_at": _ago(days=3),
        "created_by": ANALYST2_ID,
        "actions": [
            {
                "id": _uuid(),
                "order": 1,
                "action_type": "ioc_search",
                "name": "Search for IOCs Across Hosts",
                "config": {"ioc_list": "{{ ioc_list }}", "search_scope": "all_agents", "timeout_minutes": 30},
            },
            {
                "id": _uuid(),
                "order": 2,
                "action_type": "report_generate",
                "name": "Generate IOC Sweep Report",
                "config": {"report_type": "ioc_sweep", "format": "pdf", "include_recommendations": True},
            },
            {
                "id": _uuid(),
                "order": 3,
                "action_type": "notification",
                "name": "Send Sweep Results",
                "config": {"channel": "email", "recipients": ["#threat-intel", "security@litesoc.local"], "message": "IOC sweep complete. Report attached."},
            },
        ],
    },
]

PLAYBOOK_ACTIONS = []
for pb in PLAYBOOKS:
    for action in pb["actions"]:
        PLAYBOOK_ACTIONS.append({
            "id": action["id"],
            "playbook_id": pb["id"],
            "order": action["order"],
            "action_type": action["action_type"],
            "name": action["name"],
            "config": action["config"],
            "created_at": pb["created_at"],
        })

# ---------------------------------------------------------------------------
# Threat intelligence feeds
# ---------------------------------------------------------------------------

THREAT_FEEDS = [
    {
        "id": _uuid(),
        "name": "Abuse.ch URLhaus",
        "url": "https://urlhaus.abuse.ch/downloads/csv/",
        "feed_type": "urlhaus",
        "enabled": True,
        "refresh_interval_minutes": 30,
        "last_fetched": _ago(minutes=15),
        "ioc_count": 15847,
        "description": "Malicious URL feed from abuse.ch tracking malware distribution sites.",
        "created_at": _ago(days=30),
    },
    {
        "id": _uuid(),
        "name": "AlienVault OTX - Pulse of the Week",
        "url": "https://otx.alienvault.com/otxapi/pulses/subscribed",
        "feed_type": "otx_pulse",
        "enabled": True,
        "refresh_interval_minutes": 60,
        "last_fetched": _ago(minutes=42),
        "ioc_count": 3291,
        "description": "Weekly curated threat intelligence pulses from AlienVault Open Threat Exchange.",
        "created_at": _ago(days=20),
    },
    {
        "id": _uuid(),
        "name": "MISP - Internal Feeds",
        "url": "https://misp.internal.company.com/feeds/default",
        "feed_type": "misp",
        "enabled": True,
        "refresh_interval_minutes": 15,
        "last_fetched": _ago(minutes=5),
        "ioc_count": 892,
        "description": "Internal MISP instance feeds containing organization-specific IOCs.",
        "created_at": _ago(days=45),
    },
    {
        "id": _uuid(),
        "name": "CISA Known Exploited Vulnerabilities",
        "url": "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json",
        "feed_type": "cisa_kev",
        "enabled": True,
        "refresh_interval_minutes": 1440,
        "last_fetched": _ago(hours=6),
        "ioc_count": 1142,
        "description": "CISA catalog of known exploited vulnerabilities requiring immediate remediation.",
        "created_at": _ago(days=60),
    },
]

# ---------------------------------------------------------------------------
# Audit log entries
# ---------------------------------------------------------------------------

AUDIT_ACTIONS = [
    {"action": "user.login", "resource_type": "auth", "details": {"ip": "192.168.1.10", "user_agent": "Mozilla/5.0 Firefox/120.0"}},
    {"action": "user.login", "resource_type": "auth", "details": {"ip": "192.168.1.11", "user_agent": "Mozilla/5.0 Chrome/120.0"}},
    {"action": "alert.create", "resource_type": "alert", "details": {"severity": "high", "title": "SSH Brute Force"}},
    {"action": "alert.assign", "resource_type": "alert", "details": {"assigned_to": "analyst1"}},
    {"action": "alert.update_status", "resource_type": "alert", "details": {"old_status": "open", "new_status": "in_progress"}},
    {"action": "incident.create", "resource_type": "incident", "details": {"severity": "critical", "title": "APT29 C2 Activity"}},
    {"action": "incident.escalate", "resource_type": "incident", "details": {"escalated_to": "admin"}},
    {"action": "playbook.execute", "resource_type": "playbook", "details": {"playbook": "Block IP Temporarily", "triggered_by": "analyst1"}},
    {"action": "detection.create", "resource_type": "detection_rule", "details": {"rule_name": "SSH Brute Force Detection"}},
    {"action": "detection.update", "resource_type": "detection_rule", "details": {"rule_name": "Malware Indicators", "field_changed": "enabled"}},
    {"action": "asset.create", "resource_type": "asset", "details": {"hostname": "new-server-01", "os_type": "linux"}},
    {"action": "agent.register", "resource_type": "agent", "details": {"hostname": "webserver-01", "agent_version": "1.2.0"}},
    {"action": "user.create", "resource_type": "user", "details": {"new_user": "analyst2", "role": "analyst"}},
    {"action": "user.update_role", "resource_type": "user", "details": {"user": "readonly", "old_role": "viewer", "new_role": "readonly"}},
    {"action": "settings.update", "resource_type": "system", "details": {"setting": "alert_retention_days", "old_value": 30, "new_value": 90}},
    {"action": "report.generate", "resource_type": "report", "details": {"report_type": "weekly_summary", "format": "pdf"}},
    {"action": "threat_feed.add", "resource_type": "threat_intel", "details": {"feed_name": "Abuse.ch URLhaus"}},
    {"action": "user.login_failed", "resource_type": "auth", "details": {"ip": "203.0.113.42", "reason": "invalid_password"}},
    {"action": "alert.acknowledge", "resource_type": "alert", "details": {"acknowledged_by": "analyst2"}},
    {"action": "incident.resolve", "resource_type": "incident", "details": {"resolution": "Contained and eradicated"}},
]

AUDIT_LOGS = []
for day_offset in range(7):
    num_entries = random.randint(5, 12)
    for _ in range(num_entries):
        action_def = random.choice(AUDIT_ACTIONS)
        actor = random.choice(USERS)
        ts = _ago(days=day_offset, hours=random.randint(0, 23), minutes=random.randint(0, 59))
        AUDIT_LOGS.append({
            "id": _uuid(),
            "user_id": actor["id"],
            "username": actor["username"],
            "action": action_def["action"],
            "resource_type": action_def["resource_type"],
            "resource_id": _uuid(),
            "details": action_def["details"],
            "ip_address": _random_ip_private(),
            "user_agent": "Mozilla/5.0 LiteSOC-Web/1.0",
            "timestamp": ts,
        })

AUDIT_LOGS.sort(key=lambda a: a["timestamp"], reverse=True)

# ---------------------------------------------------------------------------
# Database seeding
# ---------------------------------------------------------------------------

async def _check_table_exists(session: AsyncSession, table_name: str) -> bool:
    result = await session.execute(
        text("SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = :name)")
    , {"name": table_name})
    return result.scalar()

async def _count_rows(session: AsyncSession, table_name: str) -> int:
    result = await session.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
    return result.scalar()

async def seed_users(session: AsyncSession) -> None:
    existing = await _count_rows(session, "users")
    if existing > 0:
        print(f"  [skip] users table already has {existing} rows")
        return
    for u in USERS:
        session.execute(text(
            """INSERT INTO users (id, username, email, full_name, hashed_password, role, is_active, created_at)
               VALUES (:id, :username, :email, :full_name, :hashed_password, :role, :is_active, :created_at)"""
        ), u)
    await session.commit()
    print(f"  [done] seeded {len(USERS)} users")

async def seed_assets(session: AsyncSession) -> None:
    existing = await _count_rows(session, "assets")
    if existing > 0:
        print(f"  [skip] assets table already has {existing} rows")
        return
    for a in ASSETS:
        session.execute(text(
            """INSERT INTO assets (id, hostname, ip_address, mac_address, os_type, os_version, asset_type,
                   department, location, criticality, is_online, last_seen, created_at)
               VALUES (:id, :hostname, :ip_address, :mac_address, :os_type, :os_version, :asset_type,
                   :department, :location, :criticality, :is_online, :last_seen, :created_at)"""
        ), a)
    await session.commit()
    print(f"  [done] seeded {len(ASSETS)} assets")

async def seed_agents(session: AsyncSession) -> None:
    existing = await _count_rows(session, "agents")
    if existing > 0:
        print(f"  [skip] agents table already has {existing} rows")
        return
    for ag in AGENTS:
        session.execute(text(
            """INSERT INTO agents (id, hostname, asset_id, api_key, os_type, agent_version, ip_address,
                   is_online, last_heartbeat, registered_at, metadata)
               VALUES (:id, :hostname, :asset_id, :api_key, :os_type, :agent_version, :ip_address,
                   :is_online, :last_heartbeat, :registered_at, CAST(:metadata AS jsonb))"""
        ), {**ag, "metadata": str(ag["metadata"]).replace("'", '"')})
    await session.commit()
    print(f"  [done] seeded {len(AGENTS)} agents")

async def seed_events(session: AsyncSession) -> None:
    existing = await _count_rows(session, "security_events")
    if existing > 0:
        print(f"  [skip] security_events table already has {existing} rows")
        return
    batch_size = 100
    total = 0
    for i in range(0, len(EVENTS), batch_size):
        batch = EVENTS[i : i + batch_size]
        for ev in batch:
            session.execute(text(
                """INSERT INTO security_events (id, event_type, action, severity, source_ip, destination_ip,
                       hostname, asset_id, user, protocol, description, raw_log, agent_id, timestamp,
                       ingested_at, processed)
                   VALUES (:id, :event_type, :action, :severity, :source_ip, :destination_ip,
                       :hostname, :asset_id, :user, :protocol, :description, :raw_log, :agent_id, :timestamp,
                       :ingested_at, :processed)"""
            ), ev)
        await session.commit()
        total += len(batch)
    print(f"  [done] seeded {total} security events")

async def seed_alerts(session: AsyncSession) -> None:
    existing = await _count_rows(session, "alerts")
    if existing > 0:
        print(f"  [skip] alerts table already has {existing} rows")
        return
    for al in ALERTS:
        session.execute(text(
            """INSERT INTO alerts (id, title, description, severity, status, category, assigned_to,
                   mitre_tactic, mitre_technique, source_event_count, created_at, updated_at, resolved_at,
                   tags, notes)
               VALUES (:id, :title, :description, :severity, :status, :category, :assigned_to,
                   :mitre_tactic, :mitre_technique, :source_event_count, :created_at, :updated_at, :resolved_at,
                   ARRAY[:tags]::text[], :notes)"""
        ), {**al, "tags": al["tags"] if al["tags"] else ""})
    await session.commit()
    print(f"  [done] seeded {len(ALERTS)} alerts")

async def seed_incidents(session: AsyncSession) -> None:
    existing = await _count_rows(session, "incidents")
    if existing > 0:
        print(f"  [skip] incidents table already has {existing} rows")
        return
    for inc in INCIDENTS:
        related_ids = inc["related_alert_ids"] if inc["related_alert_ids"] else []
        timeline_json = str(inc["timeline"]).replace("'", '"')
        session.execute(text(
            """INSERT INTO incidents (id, title, description, severity, status, incident_commander,
                   related_alert_ids, created_at, updated_at, resolved_at, timeline)
               VALUES (:id, :title, :description, :severity, :status, :incident_commander,
                   ARRAY[:related_alert_ids]::uuid[], :created_at, :updated_at, :resolved_at,
                   CAST(:timeline AS jsonb))"""
        ), {**inc, "related_alert_ids": related_ids, "timeline": timeline_json})
    await session.commit()
    print(f"  [done] seeded {len(INCIDENTS)} incidents")

async def seed_playbooks(session: AsyncSession) -> None:
    existing = await _count_rows(session, "playbooks")
    if existing > 0:
        print(f"  [skip] playbooks table already has {existing} rows")
        return
    for pb in PLAYBOOKS:
        session.execute(text(
            """INSERT INTO playbooks (id, name, description, trigger_type, enabled, auto_trigger_condition,
                   created_at, created_by)
               VALUES (:id, :name, :description, :trigger_type, :enabled, :auto_trigger_condition,
                   :created_at, :created_by)"""
        ), pb)
    for pa in PLAYBOOK_ACTIONS:
        config_json = str(pa["config"]).replace("'", '"')
        session.execute(text(
            """INSERT INTO playbook_actions (id, playbook_id, "order", action_type, name, config, created_at)
               VALUES (:id, :playbook_id, :order, :action_type, :name, CAST(:config AS jsonb), :created_at)"""
        ), {**pa, "config": config_json})
    await session.commit()
    print(f"  [done] seeded {len(PLAYBOOKS)} playbooks with {len(PLAYBOOK_ACTIONS)} actions")

async def seed_threat_feeds(session: AsyncSession) -> None:
    existing = await _count_rows(session, "threat_feeds")
    if existing > 0:
        print(f"  [skip] threat_feeds table already has {existing} rows")
        return
    for tf in THREAT_FEEDS:
        session.execute(text(
            """INSERT INTO threat_feeds (id, name, url, feed_type, enabled, refresh_interval_minutes,
                   last_fetched, ioc_count, description, created_at)
               VALUES (:id, :name, :url, :feed_type, :enabled, :refresh_interval_minutes,
                   :last_fetched, :ioc_count, :description, :created_at)"""
        ), tf)
    await session.commit()
    print(f"  [done] seeded {len(THREAT_FEEDS)} threat intel feeds")

async def seed_audit_logs(session: AsyncSession) -> None:
    existing = await _count_rows(session, "audit_logs")
    if existing > 0:
        print(f"  [skip] audit_logs table already has {existing} rows")
        return
    for log in AUDIT_LOGS:
        details_json = str(log["details"]).replace("'", '"')
        session.execute(text(
            """INSERT INTO audit_logs (id, user_id, username, action, resource_type, resource_id,
                   details, ip_address, user_agent, timestamp)
               VALUES (:id, :user_id, :username, :action, :resource_type, :resource_id,
                   CAST(:details AS jsonb), :ip_address, :user_agent, :timestamp)"""
        ), {**log, "details": details_json})
    await session.commit()
    print(f"  [done] seeded {len(AUDIT_LOGS)} audit log entries")

# ---------------------------------------------------------------------------
# Main entrypoint
# ---------------------------------------------------------------------------

async def main() -> None:
    print("=" * 60)
    print("  LiteSOC Seed Script")
    print("=" * 60)
    print()

    async with SESSION_FACTORY() as session:
        print("[1/8] Seeding users...")
        await seed_users(session)

        print("[2/8] Seeding assets...")
        await seed_assets(session)

        print("[3/8] Seeding agents...")
        await seed_agents(session)

        print("[4/8] Seeding security events...")
        await seed_events(session)

        print("[5/8] Seeding alerts...")
        await seed_alerts(session)

        print("[6/8] Seeding incidents...")
        await seed_incidents(session)

        print("[7/8] Seeding playbooks...")
        await seed_playbooks(session)

        print("[8/8] Seeding threat intel feeds...")
        await seed_threat_feeds(session)

        print()
        print("[+] Seeding audit logs...")
        await seed_audit_logs(session)

    print()
    print("=" * 60)
    print("  Seed complete!")
    print(f"  Users:      {len(USERS)}")
    print(f"  Assets:     {len(ASSETS)}")
    print(f"  Agents:     {len(AGENTS)}")
    print(f"  Events:     {len(EVENTS)}")
    print(f"  Alerts:     {len(ALERTS)}")
    print(f"  Incidents:  {len(INCIDENTS)}")
    print(f"  Playbooks:  {len(PLAYBOOKS)}")
    print(f"  Feeds:      {len(THREAT_FEEDS)}")
    print(f"  Audit logs: {len(AUDIT_LOGS)}")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
