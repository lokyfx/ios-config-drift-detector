from pathlib import Path
import time
from datetime import datetime

GOLDEN_FILE = Path("golden_config.cfg")
RUNNING_FILE = Path("r1_running_config.cfg")
DRIFT_DIR = "drifts"

def make_drift_path(output_dir: str = "drifts") -> Path:
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    date = datetime.now().strftime("%Y-%m-%d_%H-%M")
    timestamp = int(time.time())
    return out_dir / f"drift_{date} - {timestamp}.txt"


# Parses unnecessary lines and removes characters
def load_clean_lines(path:Path) -> list[str]:
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    lines = path.read_text(encoding="utf-8").splitlines()
    clean = []

    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("!"):
            continue
        if stripped.startswith("Current configuration"):
            continue
        clean.append(line)

    return clean


def get_drift_entries(source: list[str], reference: list[str]) -> list[tuple[str, str | None]]:
    entries: list[tuple[str, str | None]] = []
    current_interface: str | None = None

    for line in source:
        stripped = line.strip()
        if line and not line[0].isspace():
            current_interface = stripped if stripped.startswith("interface ") else None
        if stripped.startswith("interface "):
            current_interface = stripped
        if line not in reference:
            entries.append((line, current_interface))

    return entries


def main() -> None:
    golden_lines = load_clean_lines(GOLDEN_FILE)
    running_lines = load_clean_lines(RUNNING_FILE)
    drift_path = make_drift_path(DRIFT_DIR)


    # Get added lines that were added to the "running-config"
    added = get_drift_entries(running_lines, golden_lines)
    removed = get_drift_entries(golden_lines, running_lines)

    output: list[str] = []


    if not added and not removed:
        output.append("OK: No changes")
        return

    if removed:
        for line, interface in removed:
            if interface:
                output.append(f"CONTEXT: {interface}")
            output.append(f"REMOVED: -{line}")

    if added:
        for line, interface in added:
            if interface:
                output.append(f"CONTEXT: {interface}")
            output.append(f"ADDED: -{line}")

    report = "\n".join(output) + "\n"

    print(report, end="")
    drift_path.write_text(report, encoding="utf-8")

if __name__ == "__main__":
    main()