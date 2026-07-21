import re
import json
import logging
import hashlib
from datetime import datetime, timezone, timedelta
from typing import Any
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)


class ThreatFeed:

    def __init__(
        self,
        feed_id: str,
        name: str,
        feed_type: str,
        url: str,
        enabled: bool = True,
        poll_interval_minutes: int = 60,
        auth_type: str | None = None,
        auth_token: str | None = None,
        auth_header: str = "Authorization",
        tags: list[str] | None = None,
        default_tlp: str = "amber",
    ):
        self.feed_id = feed_id
        self.name = name
        self.feed_type = feed_type
        self.url = url
        self.enabled = enabled
        self.poll_interval_minutes = poll_interval_minutes
        self.auth_type = auth_type
        self.auth_token = auth_token
        self.auth_header = auth_header
        self.tags = tags or []
        self.default_tlp = default_tlp
        self.last_fetched: datetime | None = None
        self.last_error: str | None = None
        self.ioc_count: int = 0


class ThreatIntelService:

    def __init__(self, cache_ttl_seconds: int = 3600):
        self.feeds: dict[str, ThreatFeed] = {}
        self._ioc_cache: dict[str, dict] = {}
        self._cache_ttl = cache_ttl_seconds
        self._last_cache_refresh: datetime | None = None

    def register_feed(self, feed: ThreatFeed) -> None:
        self.feeds[feed.feed_id] = feed
        logger.info("Registered threat intel feed: %s (%s)", feed.name, feed.feed_type)

    def unregister_feed(self, feed_id: str) -> None:
        self.feeds.pop(feed_id, None)

    async def fetch_feed(self, feed: ThreatFeed) -> list[dict]:
        if not feed.enabled:
            logger.info("Feed %s is disabled, skipping", feed.name)
            return []

        headers: dict[str, str] = {
            "User-Agent": "LiteSOC-ThreatIntel/1.0",
            "Accept": "application/json",
        }
        if feed.auth_token:
            if feed.auth_type == "bearer":
                headers[feed.auth_header] = f"Bearer {feed.auth_token}"
            elif feed.auth_type == "api_key":
                headers[feed.auth_header] = feed.auth_token
            else:
                headers[feed.auth_header] = feed.auth_token

        iocs: list[dict] = []

        try:
            async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
                response = await client.get(feed.url, headers=headers)
                response.raise_for_status()

            content_type = response.headers.get("content-type", "")

            if feed.feed_type == "stix" or "stix" in content_type or "stix+json" in content_type:
                iocs = self._parse_stix(response.json(), feed)
            elif feed.feed_type == "taxii":
                iocs = self._parse_stix(response.json(), feed)
            elif feed.feed_type == "csv" or "csv" in content_type:
                iocs = self._parse_csv(response.text, feed)
            elif feed.feed_type == "json" or "json" in content_type:
                iocs = self._parse_json_feed(response.json(), feed)
            else:
                try:
                    data = response.json()
                    iocs = self._parse_json_feed(data, feed)
                except (json.JSONDecodeError, ValueError):
                    iocs = self._parse_csv(response.text, feed)

            feed.last_fetched = datetime.now(timezone.utc)
            feed.last_error = None
            feed.ioc_count = len(iocs)
            logger.info("Fetched %d IOCs from feed %s", len(iocs), feed.name)

        except httpx.HTTPStatusError as e:
            error_msg = f"HTTP {e.response.status_code}: {e.response.text[:200]}"
            feed.last_error = error_msg
            logger.error("Failed to fetch feed %s: %s", feed.name, error_msg)
        except httpx.RequestError as e:
            error_msg = f"Request error: {str(e)}"
            feed.last_error = error_msg
            logger.error("Failed to fetch feed %s: %s", feed.name, error_msg)
        except Exception as e:
            error_msg = f"Unexpected error: {str(e)}"
            feed.last_error = error_msg
            logger.exception("Failed to fetch feed %s", feed.name)

        return iocs

    async def check_ioc(self, ioc_value: str, ioc_type: str | None = None) -> dict:
        cache_key = f"{ioc_type or 'any'}:{ioc_value}"

        if cache_key in self._ioc_cache:
            cached = self._ioc_cache[cache_key]
            if self._is_cache_valid(cached):
                return cached.get("data", {"found": False})

        result: dict[str, Any] = {
            "found": False,
            "value": ioc_value,
            "type": ioc_type,
            "matches": [],
        }

        normalized_value = self._normalize_ioc_value(ioc_value, ioc_type)

        for feed_id, feed in self.feeds.items():
            if not feed.feed_id:
                continue
            for cached_ioc in self._get_feed_iocs(feed_id):
                cached_value = self._normalize_ioc_value(
                    cached_ioc.get("value", ""),
                    cached_ioc.get("type"),
                )
                if cached_value == normalized_value:
                    result["found"] = True
                    result["matches"].append({
                        "feed_id": feed_id,
                        "feed_name": feed.name,
                        "ioc": cached_ioc,
                    })
                elif ioc_type is None and cached_value and normalized_value:
                    if self._is_value_match(normalized_value, cached_value):
                        result["found"] = True
                        result["matches"].append({
                            "feed_id": feed_id,
                            "feed_name": feed.name,
                            "ioc": cached_ioc,
                        })

        if result["found"]:
            first_match = result["matches"][0]["ioc"]
            result["threat_type"] = first_match.get("threat_type", "")
            result["threat_level"] = first_match.get("threat_level", "")
            result["confidence"] = first_match.get("confidence", 0)
            result["tags"] = first_match.get("tags", [])
            result["first_seen"] = first_match.get("first_seen")
            result["last_seen"] = first_match.get("last_seen")

        self._ioc_cache[cache_key] = {
            "data": result,
            "cached_at": datetime.now(timezone.utc).isoformat(),
        }

        return result

    async def enrich_event(self, event_data: dict) -> dict:
        enriched = dict(event_data)
        enrichment: dict[str, Any] = {
            "threat_intel": {
                "checked": True,
                "matches": [],
                "risk_score_delta": 0,
            }
        }

        check_fields = {
            "source_ip": "ip_address",
            "destination_ip": "ip_address",
            "user_name": "username",
        }

        for field, ioc_type in check_fields.items():
            value = event_data.get(field)
            if not value:
                continue
            result = await self.check_ioc(str(value), ioc_type)
            if result.get("found"):
                match_info = {
                    "field": field,
                    "value": value,
                    "ioc_type": ioc_type,
                    "threat_type": result.get("threat_type", ""),
                    "threat_level": result.get("threat_level", ""),
                    "confidence": result.get("confidence", 0),
                    "feed_matches": [
                        {"feed_name": m["feed_name"], "ioc": m["ioc"]}
                        for m in result.get("matches", [])[:5]
                    ],
                }
                enrichment["threat_intel"]["matches"].append(match_info)

                threat_level = result.get("threat_level", "").lower()
                confidence = result.get("confidence", 0)
                if threat_level == "critical":
                    enrichment["threat_intel"]["risk_score_delta"] += 50
                elif threat_level == "high":
                    enrichment["threat_intel"]["risk_score_delta"] += 35
                elif threat_level == "medium":
                    enrichment["threat_intel"]["risk_score_delta"] += 20
                else:
                    enrichment["threat_intel"]["risk_score_delta"] += 10

                if confidence > 80:
                    enrichment["threat_intel"]["risk_score_delta"] += 15

        metadata = enriched.get("metadata", {})
        metadata["threat_intel"] = enrichment["threat_intel"]
        enriched["metadata"] = metadata

        return enriched

    async def get_all_iocs(self) -> list[dict]:
        all_iocs: list[dict] = []
        for feed_id, feed in self.feeds.items():
            if not feed.enabled:
                continue
            feed_iocs = self._get_feed_iocs(feed_id)
            for ioc in feed_iocs:
                ioc["feed_id"] = feed_id
                ioc["feed_name"] = feed.name
            all_iocs.extend(feed_iocs)
        return all_iocs

    async def update_feed(self, feed_id: str) -> list[dict]:
        feed = self.feeds.get(feed_id)
        if not feed:
            logger.warning("Feed %s not found", feed_id)
            return []
        iocs = await self.fetch_feed(feed)
        self._store_feed_iocs(feed_id, iocs)
        return iocs

    async def refresh_all_feeds(self) -> dict[str, int]:
        results: dict[str, int] = {}
        for feed_id, feed in self.feeds.items():
            if not feed.enabled:
                continue
            if feed.last_fetched:
                elapsed = datetime.now(timezone.utc) - feed.last_fetched
                if elapsed < timedelta(minutes=feed.poll_interval_minutes):
                    continue
            try:
                iocs = await self.fetch_feed(feed)
                self._store_feed_iocs(feed_id, iocs)
                results[feed.name] = len(iocs)
            except Exception:
                logger.exception("Failed to refresh feed %s", feed.name)
                results[feed.name] = 0
        return results

    def _parse_stix(self, data: dict | list, feed: ThreatFeed) -> list[dict]:
        iocs: list[dict] = []

        objects = data.get("objects", [])
        if isinstance(data, list):
            objects = data

        for obj in objects:
            obj_type = obj.get("type", "")

            if obj_type == "indicator":
                pattern = obj.get("pattern", "")
                parsed = self._parse_stix_pattern(pattern)
                if parsed:
                    parsed["stix_id"] = obj.get("id", "")
                    parsed["description"] = obj.get("description", "")
                    parsed["labels"] = obj.get("labels", [])
                    parsed["valid_from"] = obj.get("valid_from", "")
                    parsed["confidence"] = obj.get("confidence", 0)
                    parsed["tags"] = feed.tags
                    iocs.append(parsed)

            elif obj_type == "malware":
                name = obj.get("name", "")
                if name:
                    iocs.append({
                        "type": "malware_name",
                        "value": name,
                        "threat_type": "malware",
                        "tags": feed.tags,
                        "stix_id": obj.get("id", ""),
                        "description": obj.get("description", ""),
                        "confidence": 80,
                    })

            elif obj_type == "threat-actor":
                name = obj.get("name", "")
                if name:
                    iocs.append({
                        "type": "threat_actor",
                        "value": name,
                        "threat_type": "threat_actor",
                        "tags": feed.tags,
                        "stix_id": obj.get("id", ""),
                        "description": obj.get("description", ""),
                        "confidence": 70,
                    })

            elif obj_type == "relationship":
                pass

        return iocs

    def _parse_stix_pattern(self, pattern: str) -> dict | None:
        if not pattern:
            return None

        ip_match = re.search(
            r"ipv4-addr:value\s*=\s*'(\d+\.\d+\.\d+\.\d+(?:/\d+)?)'",
            pattern,
        )
        if ip_match:
            return {"type": "ip_address", "value": ip_match.group(1)}

        domain_match = re.search(
            r"domain-name:value\s*=\s*'([^']+)'",
            pattern,
        )
        if domain_match:
            return {"type": "domain", "value": domain_match.group(1)}

        url_match = re.search(
            r"url:value\s*=\s*'([^']+)'",
            pattern,
        )
        if url_match:
            return {"type": "url", "value": url_match.group(1)}

        md5_match = re.search(
            r"file:hashes\.MD5\s*=\s*'([a-fA-F0-9]{32})'",
            pattern,
        )
        if md5_match:
            return {"type": "md5", "value": md5_match.group(1).lower()}

        sha1_match = re.search(
            r"file:hashes\.'SHA-1'\s*=\s*'([a-fA-F0-9]{40})'",
            pattern,
        )
        if sha1_match:
            return {"type": "sha1", "value": sha1_match.group(1).lower()}

        sha256_match = re.search(
            r"file:hashes\.'SHA-256'\s*=\s*'([a-fA-F0-9]{64})'",
            pattern,
        )
        if sha256_match:
            return {"type": "sha256", "value": sha256_match.group(1).lower()}

        email_match = re.search(
            r"email-addr:value\s*=\s*'([^']+)'",
            pattern,
        )
        if email_match:
            return {"type": "email", "value": email_match.group(1).lower()}

        return None

    def _parse_csv(self, text: str, feed: ThreatFeed) -> list[dict]:
        iocs: list[dict] = []
        lines = text.strip().split("\n")
        if not lines:
            return iocs

        header_line = lines[0].strip()
        if not header_line:
            return iocs

        headers = [h.strip().lower().strip('"') for h in header_line.split(",")]

        type_map = {
            "ip": "ip_address",
            "ip_address": "ip_address",
            "ipaddr": "ip_address",
            "address": "ip_address",
            "domain": "domain",
            "domain_name": "domain",
            "hostname": "domain",
            "url": "url",
            "uri": "url",
            "hash": "md5",
            "md5": "md5",
            "sha1": "sha1",
            "sha256": "sha256",
            "sha_256": "sha256",
            "email": "email",
            "email_address": "email",
            "indicator": None,
            "ioc": None,
            "value": None,
            "type": None,
            "threat": "threat_type",
            "threat_type": "threat_type",
            "severity": "threat_level",
            "confidence": "confidence",
            "description": "description",
            "tags": "tags",
            "first_seen": "first_seen",
            "last_seen": "last_seen",
        }

        value_col = None
        type_col = None
        for idx, header in enumerate(headers):
            mapped = type_map.get(header)
            if header in ("indicator", "ioc", "value", "indicator_value"):
                value_col = idx
            elif header == "type":
                type_col = idx

        if value_col is None:
            for idx, header in enumerate(headers):
                if any(kw in header for kw in ("value", "indicator", "ioc", "ip", "domain", "hash", "url")):
                    value_col = idx
                    break
        if value_col is None:
            value_col = 0

        for line in lines[1:]:
            line = line.strip()
            if not line:
                continue
            parts = [p.strip().strip('"') for p in line.split(",")]
            if len(parts) <= value_col:
                continue

            ioc_value = parts[value_col].strip()
            if not ioc_value:
                continue

            ioc_type = None
            if type_col is not None and len(parts) > type_col:
                raw_type = parts[type_col].strip().lower()
                ioc_type = type_map.get(raw_type)
                if ioc_type is None:
                    ioc_type = self._guess_ioc_type(ioc_value)
            else:
                ioc_type = self._guess_ioc_type(ioc_value)

            entry: dict[str, Any] = {
                "type": ioc_type,
                "value": ioc_value,
                "tags": feed.tags,
                "confidence": 70,
            }

            for idx, header in enumerate(headers):
                if idx >= len(parts) or idx == value_col:
                    continue
                mapped = type_map.get(header)
                if mapped and mapped not in ("type",):
                    val = parts[idx]
                    if mapped == "confidence":
                        try:
                            entry[mapped] = int(val)
                        except ValueError:
                            entry[mapped] = 70
                    else:
                        entry[mapped] = val

            iocs.append(entry)

        return iocs

    def _parse_json_feed(self, data: dict | list, feed: ThreatFeed) -> list[dict]:
        iocs: list[dict] = []

        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            items = data.get("data", data.get("iocs", data.get("indicators", data.get("results", []))))
            if not isinstance(items, list):
                items = [items]
        else:
            return iocs

        for item in items:
            if not isinstance(item, dict):
                continue

            value = (
                item.get("value")
                or item.get("indicator")
                or item.get("ioc")
                or item.get("indicator_value")
                or item.get("data")
                or ""
            )
            if not value:
                continue

            ioc_type = item.get("type") or item.get("ioc_type") or item.get("indicator_type")
            if not ioc_type:
                ioc_type = self._guess_ioc_type(str(value))
            else:
                ioc_type = self._normalize_ioc_type(str(ioc_type))

            entry: dict[str, Any] = {
                "type": ioc_type,
                "value": str(value),
                "threat_type": item.get("threat_type", item.get("threat", "")),
                "threat_level": item.get("threat_level", item.get("severity", "")),
                "confidence": item.get("confidence", 70),
                "description": item.get("description", ""),
                "tags": item.get("tags", feed.tags),
                "first_seen": item.get("first_seen", ""),
                "last_seen": item.get("last_seen", item.get("last_updated", "")),
                "source": feed.name,
            }

            if isinstance(entry["tags"], str):
                entry["tags"] = [t.strip() for t in entry["tags"].split(",") if t.strip()]

            iocs.append(entry)

        return iocs

    def _normalize_ioc_value(self, value: str, ioc_type: str | None = None) -> str:
        value = value.strip().lower()

        if ioc_type in ("md5",) or (ioc_type is None and len(value) == 32 and re.match(r"^[a-f0-9]+$", value)):
            return value.lower()
        if ioc_type in ("sha1",) or (ioc_type is None and len(value) == 40 and re.match(r"^[a-f0-9]+$", value)):
            return value.lower()
        if ioc_type in ("sha256",) or (ioc_type is None and len(value) == 64 and re.match(r"^[a-f0-9]+$", value)):
            return value.lower()

        if value.startswith("http://"):
            value = value[7:]
        elif value.startswith("https://"):
            value = value[8:]
        value = value.rstrip("/")

        return value

    def _normalize_ioc_type(self, raw_type: str) -> str:
        mapping = {
            "ip": "ip_address",
            "ip_address": "ip_address",
            "ipv4": "ip_address",
            "ipv4_address": "ip_address",
            "ipv6": "ip_address",
            "domain": "domain",
            "domain_name": "domain",
            "hostname": "domain",
            "fqdn": "domain",
            "url": "url",
            "uri": "url",
            "md5": "md5",
            "sha1": "sha1",
            "sha1_hash": "sha1",
            "sha256": "sha256",
            "sha256_hash": "sha256",
            "hash": "md5",
            "email": "email",
            "email_address": "email",
            "mutex": "mutex",
            "file_path": "file_path",
            "registry": "registry_key",
            "cve": "cve",
        }
        return mapping.get(raw_type.lower().strip(), raw_type.lower())

    def _guess_ioc_type(self, value: str) -> str:
        if re.match(r"^\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}(/\d{1,2})?$", value):
            return "ip_address"
        if re.match(r"^[a-f0-9]{32}$", value):
            return "md5"
        if re.match(r"^[a-f0-9]{40}$", value):
            return "sha1"
        if re.match(r"^[a-f0-9]{64}$", value):
            return "sha256"
        if "://" in value:
            return "url"
        if re.match(r"^[a-zA-Z0-9]([a-zA-Z0-9-]*[a-zA-Z0-9])?(\.[a-zA-Z]{2,})+$", value):
            return "domain"
        if "@" in value and "." in value:
            return "email"
        if re.match(r"^CVE-\d{4}-\d+$", value, re.IGNORECASE):
            return "cve"
        return "unknown"

    def _is_value_match(self, value1: str, value2: str) -> bool:
        if value1 == value2:
            return True
        if value1.startswith(value2) or value2.startswith(value1):
            return True
        return False

    def _store_feed_iocs(self, feed_id: str, iocs: list[dict]) -> None:
        cache_key = f"_feed_iocs:{feed_id}"
        self._ioc_cache[cache_key] = {
            "data": iocs,
            "cached_at": datetime.now(timezone.utc).isoformat(),
        }

    def _get_feed_iocs(self, feed_id: str) -> list[dict]:
        cache_key = f"_feed_iocs:{feed_id}"
        cached = self._ioc_cache.get(cache_key)
        if cached:
            return cached.get("data", [])
        return []

    def _is_cache_valid(self, cached: dict) -> bool:
        cached_at_str = cached.get("cached_at")
        if not cached_at_str:
            return False
        try:
            cached_at = datetime.fromisoformat(cached_at_str)
            if cached_at.tzinfo is None:
                cached_at = cached_at.replace(tzinfo=timezone.utc)
            age = datetime.now(timezone.utc) - cached_at
            return age.total_seconds() < self._cache_ttl
        except ValueError:
            return False
