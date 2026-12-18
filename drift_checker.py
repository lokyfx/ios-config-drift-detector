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


def main() -> None:
    golden_lines = load_clean_lines(GOLDEN_FILE)
    running_lines = load_clean_lines(RUNNING_FILE)
    drift_path = make_drift_path(DRIFT_DIR)


    # Get added lines that were added to the "running-config"
    added = [
        line
        for line in running_lines
        if line not in golden_lines
    ]

    removed = [
        line
        for line in golden_lines
        if line not in running_lines
    ]

    output: list[str] = []


    if not added and not removed:
        output.append("OK: No changes")
        return

    if removed:
        for line in removed:
            output.append(f"REMOVED: -{line}")

    if added:
        for line in added:
            output.append(f"ADDED: -{line}")

    report = "\n".join(output) + "\n"

    print(report, end="")
    drift_path.write_text(report, encoding="utf-8")

if __name__ == "__main__":
    main()