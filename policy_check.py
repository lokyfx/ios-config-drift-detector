import re
import sys
from pathlib import Path
import yaml

policy_path = Path("policy.yaml")
drifts_dir = Path("drifts")

DRIFT_FILE_RE = re.compile(r"^drift_\d{4}-\d{2}-\d{2}_\d{2}-\d{2}\s*-\s*(\d+)\.txt$")

#Load policy file
def load_policy(path:Path) -> tuple[int, dict[int, list[str]]]:
    with path.open("r", encoding="utf-8") as f:
        policy = yaml.safe_load(f)

    fail_on_severity = int(policy["fail_on_severity"])
    severities = policy.get("severities") or {}
    return fail_on_severity, severities


#Getting the latest drift log file
def get_latest_drift_file(directory: Path) -> Path:
    candidates: list[tuple[int, float, Path]] = []
    for p in directory.glob("*.txt"):
        m = DRIFT_FILE_RE.match(p.name)
        if m:
            ts = int(m.group(1))
            candidates.append((ts, p.stat().st_mtime, p))

    if not candidates:
        raise FileNotFoundError(f"No drift file found: {directory.resolve()}")

    _, _, latest = max(candidates, key=lambda item: (item[0], item[1]))
    return latest

#Loading the drift file and parsing to remove unnecessary "ADDED|REMOVED"
def load_drifts(path: Path) -> list[str]:
    raw_lines = path.read_text(encoding="utf-8").splitlines()

    lines: list[str] = []
    for line in raw_lines:
        line = line.strip()
        if not line:
            continue
        cleaned = re.sub(r"^(ADDED|REMOVED):\s*-\s*", "", line).strip()
        if cleaned:
            lines.append(cleaned)
    return lines

#Check for violations based on parsed drift data and severities YAML file
def check_violation(data: list[str], severities: dict[int, list[str]]) -> list[tuple[int,str,str]]:
    violations: list[tuple[int, str, str]] = []

    rules: list[tuple[int,str,re.Pattern[str]]]=[]
    for level, patterns in severities.items():
        level_int = int(level)
        if not patterns:
            continue
        for pattern in patterns:
            rules.append((level_int, pattern, re.compile(pattern)))

    for line in data:
        for level_int, pattern, regex in rules:
            if regex.search(line):
                violations.append((level_int, pattern, line))

    return violations

def get_blocking(violations: list[tuple[int, str, str]], threshold: int) -> list[tuple[int, str, str]]:
    blocking: list[tuple[int, str, str]] = []
    for level, pattern, line in violations:
        if level <= threshold:
            blocking.append((level, pattern, line))
    return blocking

if __name__ == "__main__":
    fail_on_severity, severities = load_policy(policy_path)
    latest_drift_path = get_latest_drift_file(drifts_dir)
    drifts = load_drifts(latest_drift_path)
    violations = check_violation(drifts, severities)
    blocking = get_blocking(violations, fail_on_severity)

    print(f"Violations", violations)
    print(f"BLOCKING: <=THRESHOLD: {fail_on_severity}=>")
    for level, pattern, line in blocking:
        print(f"{level}: {line} (rule: {pattern})")
