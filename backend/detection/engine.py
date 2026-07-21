import re
import copy
import logging
import uuid
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Any

import yaml

logger = logging.getLogger(__name__)


class DetectionEngine:

    def __init__(self, rules_path: str = "rules/"):
        self.rules: list[dict] = []
        self.rules_path = Path(rules_path)
        self._correlation_windows: dict[str, list[dict]] = {}
        self._threshold_windows: dict[str, list[datetime]] = {}

    def load_rules(self) -> int:
        if not self.rules_path.exists():
            logger.warning("Rules directory does not exist: %s", self.rules_path)
            return 0

        loaded: list[dict] = []
        for rule_file in sorted(self.rules_path.glob("*.yaml")):
            try:
                with open(rule_file, "r") as f:
                    data = yaml.safe_load(f)
                if data is None:
                    continue
                rules_in_file = data if isinstance(data, list) else [data]
                for rule in rules_in_file:
                    if self._validate_rule(rule):
                        rule["_source_file"] = str(rule_file)
                        loaded.append(rule)
            except Exception:
                logger.exception("Failed to load rule file: %s", rule_file)

        for rule_file in sorted(self.rules_path.glob("*.yml")):
            try:
                with open(rule_file, "r") as f:
                    data = yaml.safe_load(f)
                if data is None:
                    continue
                rules_in_file = data if isinstance(data, list) else [data]
                for rule in rules_in_file:
                    if self._validate_rule(rule):
                        rule["_source_file"] = str(rule_file)
                        loaded.append(rule)
            except Exception:
                logger.exception("Failed to load rule file: %s", rule_file)

        self.rules = loaded
        logger.info("Loaded %d detection rules", len(self.rules))
        return len(self.rules)

    def reload_rules(self) -> int:
        self._correlation_windows.clear()
        self._threshold_windows.clear()
        return self.load_rules()

    def _validate_rule(self, rule: dict) -> bool:
        required_fields = {"id", "name", "severity", "conditions"}
        if not required_fields.issubset(rule.keys()):
            logger.warning(
                "Rule missing required fields %s: %s",
                required_fields - rule.keys(),
                rule.get("id", "<unknown>"),
            )
            return False
        if rule["severity"] not in ("critical", "high", "medium", "low", "info"):
            logger.warning("Rule %s has invalid severity: %s", rule["id"], rule["severity"])
            return False
        return True

    def evaluate_event(self, event: dict) -> list[dict]:
        alerts: list[dict] = []
        for rule in self.rules:
            if not rule.get("enabled", True):
                continue
            if not self._event_matches_scope(rule, event):
                continue
            matched_data = self._evaluate_rule(rule, event)
            if matched_data is not None:
                alert = self._create_alert_from_rule(rule, event, matched_data)
                alerts.append(alert)
        return alerts

    def evaluate_events_batch(self, events: list[dict]) -> list[dict]:
        alerts: list[dict] = []
        threshold_rule_events: dict[str, list[dict]] = {}
        correlation_rule_events: dict[str, list[dict]] = {}

        for event in events:
            single_alerts = self.evaluate_event(event)
            alerts.extend(single_alerts)

            for rule in self.rules:
                if not rule.get("enabled", True):
                    continue
                if rule.get("type") == "threshold":
                    rule_id = rule["id"]
                    threshold_rule_events.setdefault(rule_id, []).append(event)
                elif rule.get("type") == "correlation":
                    rule_id = rule["id"]
                    correlation_rule_events.setdefault(rule_id, []).append(event)

        for rule_id, rule_events in threshold_rule_events.items():
            rule = self._find_rule(rule_id)
            if rule is None:
                continue
            threshold_config = rule.get("threshold", {})
            if self._check_threshold(rule_events, threshold_config):
                last_event = max(rule_events, key=lambda e: e.get("timestamp", ""))
                alert = self._create_alert_from_rule(rule, last_event, {
                    "matched": True,
                    "count": len(rule_events),
                    "threshold": threshold_config,
                })
                alerts.append(alert)

        for rule_id, rule_events in correlation_rule_events.items():
            rule = self._find_rule(rule_id)
            if rule is None:
                continue
            correlation_config = rule.get("correlation", {})
            correlated = self._evaluate_correlation(rule, rule_events, correlation_config)
            if correlated is not None:
                alerts.append(correlated)

        return alerts

    def _event_matches_scope(self, rule: dict, event: dict) -> bool:
        scope = rule.get("scope", {})
        if "source" in scope:
            if event.get("source") != scope["source"]:
                return False
        if "hostname" in scope:
            if event.get("hostname") != scope["hostname"]:
                return False
        if "event_type" in scope:
            allowed = scope["event_type"]
            if isinstance(allowed, str):
                allowed = [allowed]
            if event.get("event_type") not in allowed:
                return False
        return True

    def _evaluate_rule(self, rule: dict, event: dict) -> dict | None:
        rule_type = rule.get("type", "simple")
        conditions = rule.get("conditions", [])

        if isinstance(conditions, dict):
            return self._evaluate_logical_block(event, conditions)
        if isinstance(conditions, list):
            all_matched = True
            matched_fields: dict[str, Any] = {}
            for condition in conditions:
                if not self._match_condition(event, condition):
                    all_matched = False
                    break
                field_name = condition.get("field", "")
                if field_name:
                    matched_fields[field_name] = self._get_field_value(event, field_name)
            if all_matched:
                return {"matched": True, "fields": matched_fields}

        return None

    def _evaluate_logical_block(self, event: dict, block: dict) -> dict | None:
        if "all" in block:
            results = []
            for sub in block["all"]:
                result = self._evaluate_logical_block(event, sub)
                if result is None:
                    return None
                results.append(result)
            merged_fields: dict[str, Any] = {}
            for r in results:
                merged_fields.update(r.get("fields", {}))
            return {"matched": True, "fields": merged_fields}

        if "any" in block:
            for sub in block["any"]:
                result = self._evaluate_logical_block(event, sub)
                if result is not None:
                    return result
            return None

        if "not" in block:
            result = self._evaluate_logical_block(event, block["not"])
            if result is None:
                return {"matched": True, "fields": {}}
            return None

        return self._match_condition(event, block) and {"matched": True, "fields": {}} or None

    def _match_condition(self, event: dict, condition: dict) -> bool:
        field = condition.get("field", "")
        value = self._get_field_value(event, field)
        if value is None and "operator" not in condition:
            return condition.get("value") is None

        operator = condition.get("operator", "equals")
        expected = condition.get("value")

        match operator:
            case "equals":
                return str(value).lower() == str(expected).lower()
            case "not_equals":
                return str(value).lower() != str(expected).lower()
            case "contains":
                return str(expected).lower() in str(value).lower()
            case "not_contains":
                return str(expected).lower() not in str(value).lower()
            case "starts_with":
                return str(value).lower().startswith(str(expected).lower())
            case "ends_with":
                return str(value).lower().endswith(str(expected).lower())
            case "regex":
                try:
                    return bool(re.search(str(expected), str(value)))
                except re.error:
                    logger.warning("Invalid regex pattern: %s", expected)
                    return False
            case "gt":
                return self._compare_numeric(value, expected, lambda a, b: a > b)
            case "lt":
                return self._compare_numeric(value, expected, lambda a, b: a < b)
            case "gte":
                return self._compare_numeric(value, expected, lambda a, b: a >= b)
            case "lte":
                return self._compare_numeric(value, expected, lambda a, b: a <= b)
            case "in_list":
                if isinstance(expected, list):
                    return str(value).lower() in [str(v).lower() for v in expected]
                return False
            case "not_in_list":
                if isinstance(expected, list):
                    return str(value).lower() not in [str(v).lower() for v in expected]
                return True
            case "exists":
                return value is not None
            case "not_exists":
                return value is None
            case "cidr_match":
                return self._cidr_match(str(value), str(expected))
            case _:
                logger.warning("Unknown operator: %s", operator)
                return False

    def _compare_numeric(self, actual: Any, expected: Any, cmp_fn) -> bool:
        try:
            return cmp_fn(float(actual), float(expected))
        except (TypeError, ValueError):
            return False

    def _cidr_match(self, ip_str: str, cidr_str: str) -> bool:
        import ipaddress
        try:
            ip = ipaddress.ip_address(ip_str)
            network = ipaddress.ip_network(cidr_str, strict=False)
            return ip in network
        except ValueError:
            return False

    def _get_field_value(self, event: dict, field_path: str) -> Any:
        parts = field_path.split(".")
        current: Any = event
        for part in parts:
            if isinstance(current, dict):
                current = current.get(part)
            elif isinstance(current, list):
                try:
                    idx = int(part)
                    current = current[idx]
                except (ValueError, IndexError):
                    return None
            else:
                return None
            if current is None:
                return None
        return current

    def _check_threshold(self, events: list[dict], threshold_config: dict) -> bool:
        count = threshold_config.get("count", 1)
        window_seconds = threshold_config.get("window_seconds", 300)
        field_group = threshold_config.get("group_by")

        if field_group:
            groups: dict[str, list[dict]] = {}
            for event in events:
                group_val = str(self._get_field_value(event, field_group) or "default")
                groups.setdefault(group_val, []).append(event)
            for group_events in groups.values():
                if self._count_in_window(group_events, window_seconds) >= count:
                    return True
            return False

        return self._count_in_window(events, window_seconds) >= count

    def _count_in_window(self, events: list[dict], window_seconds: int) -> int:
        if not events:
            return 0

        timestamps: list[datetime] = []
        for event in events:
            ts_raw = event.get("timestamp")
            if ts_raw is None:
                continue
            if isinstance(ts_raw, datetime):
                timestamps.append(ts_raw)
            elif isinstance(ts_raw, str):
                try:
                    timestamps.append(datetime.fromisoformat(ts_raw.replace("Z", "+00:00")))
                except ValueError:
                    continue

        if not timestamps:
            return 0

        timestamps.sort()
        window = timedelta(seconds=window_seconds)
        max_count = 0
        for i, ts in enumerate(timestamps):
            window_start = ts - window
            count = 0
            for j in range(i, len(timestamps)):
                if timestamps[j] <= ts and timestamps[j] >= window_start:
                    count += 1
            max_count = max(max_count, count)
        return max_count

    def _evaluate_correlation(
        self, rule: dict, events: list[dict], correlation_config: dict
    ) -> dict | None:
        link_field = correlation_config.get("link_field", "source_ip")
        min_events = correlation_config.get("min_events", 2)
        time_window_seconds = correlation_config.get("window_seconds", 600)
        required_types = correlation_config.get("required_event_types", [])
        sub_conditions = correlation_config.get("conditions", [])

        groups: dict[str, list[dict]] = {}
        for event in events:
            link_val = str(self._get_field_value(event, link_field) or "")
            if link_val:
                groups.setdefault(link_val, []).append(event)

        for link_val, group_events in groups.items():
            if len(group_events) < min_events:
                continue

            sorted_events = sorted(
                group_events,
                key=lambda e: e.get("timestamp", ""),
            )
            window = timedelta(seconds=time_window_seconds)

            for i in range(len(sorted_events)):
                window_events = [sorted_events[i]]
                for j in range(i + 1, len(sorted_events)):
                    ts_i = self._parse_timestamp(sorted_events[i].get("timestamp"))
                    ts_j = self._parse_timestamp(sorted_events[j].get("timestamp"))
                    if ts_i is None or ts_j is None:
                        continue
                    if ts_j - ts_i <= window:
                        window_events.append(sorted_events[j])

                if len(window_events) < min_events:
                    continue

                if required_types:
                    found_types = {e.get("event_type") for e in window_events}
                    if not set(required_types).issubset(found_types):
                        continue

                if sub_conditions:
                    all_sub_match = True
                    matched_events: dict[str, dict] = {}
                    for sub in sub_conditions:
                        sub_event_type = sub.get("event_type")
                        sub_conditions_list = sub.get("conditions", [])
                        matching = [
                            e for e in window_events
                            if e.get("event_type") == sub_event_type
                        ]
                        if not matching:
                            all_sub_match = False
                            break
                        found_match = False
                        for me in matching:
                            if all(self._match_condition(me, c) for c in sub_conditions_list):
                                found_match = True
                                matched_events[sub_event_type] = me
                                break
                        if not found_match:
                            all_sub_match = False
                            break
                    if not all_sub_match:
                        continue

                return self._create_alert_from_rule(
                    rule,
                    window_events[-1],
                    {
                        "matched": True,
                        "correlation_link": link_field,
                        "correlation_value": link_val,
                        "event_count": len(window_events),
                        "events": window_events,
                    },
                )

        return None

    def _parse_timestamp(self, ts_raw: Any) -> datetime | None:
        if ts_raw is None:
            return None
        if isinstance(ts_raw, datetime):
            return ts_raw
        if isinstance(ts_raw, str):
            try:
                return datetime.fromisoformat(ts_raw.replace("Z", "+00:00"))
            except ValueError:
                return None
        return None

    def _find_rule(self, rule_id: str) -> dict | None:
        for rule in self.rules:
            if rule.get("id") == rule_id:
                return rule
        return None

    def _create_alert_from_rule(self, rule: dict, event: dict, matched_data: dict) -> dict:
        mitre = rule.get("mitre", {})
        severity = rule.get("severity", "medium")
        if matched_data.get("count"):
            threshold = rule.get("threshold", {})
            escalated = threshold.get("escalate_severity")
            if escalated:
                severity_order = ["info", "low", "medium", "high", "critical"]
                try:
                    current_idx = severity_order.index(severity)
                    escalated_idx = severity_order.index(escalated)
                    if escalated_idx > current_idx:
                        severity = escalated
                except ValueError:
                    pass

        return {
            "alert_id": str(uuid.uuid4()),
            "rule_id": rule.get("id"),
            "rule_name": rule.get("name"),
            "severity": severity,
            "title": rule.get("name", "Detection triggered"),
            "description": rule.get("description", ""),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source_event": event,
            "hostname": event.get("hostname"),
            "source_ip": event.get("source_ip"),
            "destination_ip": event.get("destination_ip"),
            "mitre_tactic": mitre.get("tactic"),
            "mitre_technique": mitre.get("technique"),
            "mitre_technique_id": mitre.get("technique_id"),
            "matched_data": matched_data,
            "references": rule.get("references", []),
            "false_positive_guidance": rule.get("false_positive", ""),
            "recommended_actions": rule.get("actions", []),
        }
