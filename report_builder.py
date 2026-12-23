import json
import re
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from policy_check import check_violation, get_blocking, load_policy

BASE_DIR = Path(__file__).resolve().parent
POLICY_FILE = BASE_DIR / "policy.yaml"
REPORT_FILE = BASE_DIR / "report.json"

SECRET_PATTERNS = (
    re.compile(r"(?i)^enable secret(?:\s+\d+)?\s+"),
    re.compile(r"(?i)^username\s+\S+.*?\b(?:secret|password)(?:\s+\d+)?\s+"),
    re.compile(r"(?i)^.*\bpassword\s+"),
    re.compile(r"(?i)^snmp-server community\s+\S+"),
)
SECRET_REDACTIONS = (
    re.compile(r"(?i)^(enable secret(?:\s+\d+)?\s+).+$"),
    re.compile(r"(?i)^(username\s+\S+.*?\b(?:secret|password)(?:\s+\d+)?\s+).+$"),
    re.compile(r"(?i)^(.*\bpassword\s+).+$"),
    re.compile(r"(?i)^(snmp-server community\s+)\S+(.*)$"),
)


def is_secret(line: str) -> bool:
    return any(pattern.search(line.strip()) for pattern in SECRET_PATTERNS)


def redact_secret(line: str) -> str:
    cleaned = line.strip()
    for pattern in SECRET_REDACTIONS:
        if pattern.match(cleaned):
            if pattern.groups == 2:
                return pattern.sub(r"\1<REDACTED>\2", cleaned)
            return pattern.sub(r"\1<REDACTED>", cleaned)
    return cleaned


def categorize(line: str) -> str:
    normalized = line.strip().lower()
    if any(token in normalized for token in ("secret", "password", "username", "login local")):
        return "auth"
    if normalized.startswith("ip address"):
        return "ip_address"
    if normalized.startswith(("router ", "ip ospf", "ip route", "neighbor ")):
        return "routing_protocol"
    if "access-list" in normalized or "access-group" in normalized:
        return "acl"
    return "configuration"


def _relative_path(path: str | Path) -> str:
    resolved = Path(path).resolve()
    try:
        return resolved.relative_to(BASE_DIR).as_posix()
    except ValueError:
        return str(path)


def _make_item(device: str, index: int, operation: str, line: str, interface: str | None,
               protected_interfaces: set[str]) -> dict[str, Any]:
    secret = is_secret(line)
    return {
        "id": f"{device}-{index:03d}",
        "op": operation,
        "category": categorize(line),
        "protected": interface in protected_interfaces if interface else False,
        "secret": secret,
        "text": redact_secret(line),
    }


def build_json_report(device_results: list[dict[str, Any]]) -> dict[str, Any]:
    fail_on_severity, severities, protected = load_policy(POLICY_FILE)
    protected_interfaces = set().union(*protected.values()) if protected else set()
    devices: list[dict[str, Any]] = []

    for result in device_results:
        device = result["device"]
        added = result.get("added", [])
        removed = result.get("removed", [])
        changed_lines = [(line, interface) for line, interface in [*added, *removed]]
        violations = check_violation(changed_lines, severities, protected)
        blocking = get_blocking(violations, fail_on_severity)

        if blocking:
            status = "POLICY_FAIL"
            severity = "high"
        elif added or removed:
            status = "DRIFT"
            severity = "medium" if violations else "low"
        else:
            status = "OK"
            severity = "none"

        section_items: dict[str, list[dict[str, Any]]] = defaultdict(list)
        item_index = 1
        for operation, entries in (("removed", removed), ("added", added)):
            for line, interface in entries:
                section_id = interface or "global"
                section_items[section_id].append(
                    _make_item(device, item_index, operation, line, interface, protected_interfaces)
                )
                item_index += 1

        sections = []
        ordered_sections = sorted(section_items, key=lambda section: (section != "global", section))
        for section_id in ordered_sections:
            items = section_items[section_id]
            sections.append({
                "id": section_id,
                "label": "Global" if section_id == "global" else section_id.removeprefix("interface "),
                "protected": section_id in protected_interfaces,
                "added": sum(item["op"] == "added" for item in items),
                "removed": sum(item["op"] == "removed" for item in items),
                "items": items,
            })

        devices.append({
            "device": device,
            "status": status,
            "severity": severity,
            "snapshot": Path(_relative_path(result["snapshot"])).stem,
            "golden": Path(_relative_path(result["golden"])).stem,
            "counts": {
                "added": len(added),
                "removed": len(removed),
                "protected_hits": sum(
                    interface in protected_interfaces for _, interface in changed_lines
                ),
                "secrets": sum(is_secret(line) for line, _ in changed_lines),
            },
            "sections": sections,
        })

    now = datetime.now().astimezone()
    return {
        "run_id": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "generated_at": now.isoformat(timespec="seconds"),
        "totals": {
            "devices": len(devices),
            "ok": sum(device["status"] == "OK" for device in devices),
            "drift": sum(device["status"] == "DRIFT" for device in devices),
            "policy_fail": sum(device["status"] == "POLICY_FAIL" for device in devices),
            "added": sum(device["counts"]["added"] for device in devices),
            "removed": sum(device["counts"]["removed"] for device in devices),
        },
        "devices": devices,
    }


def write_json_report(device_results: list[dict[str, Any]], path: Path | None = None) -> Path:
    report = build_json_report(device_results)
    if path is None:
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        reports_dir = BASE_DIR / "reports"
        reports_dir.mkdir(parents=True, exist_ok=True)
        path = reports_dir / f"report_{stamp}.json"
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path