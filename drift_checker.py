from pathlib import Path
import time
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent
GOLDEN_FILE = BASE_DIR / "configs"
RUNNING_FILE = BASE_DIR / "snapshots"
DRIFT_DIR = BASE_DIR / "drifts"

#Create separate directories/files for devices drifts if not exist
def make_drift_path(output_dir: str = "drifts") -> Path:
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    date = datetime.now().strftime("%Y-%m-%d_%H-%M")
    timestamp = int(time.time())
    return out_dir / f"drift_{date} - {timestamp}.txt"

#Extract device name from snapshot file name
def extract_device_name(snapshot_path: Path) -> str:
    stem = snapshot_path.stem
    if "_RUNNING_" in stem:
        return stem.split("_RUNNING_", 1)[0]
    return stem.split("_",1)[0]

#Return the latest running configs/snapshots
def get_running_configs(snapshots_dir: Path = RUNNING_FILE, pattern: str = "*.cfg") -> list[Path]:
    if not snapshots_dir.exists():
        raise FileNotFoundError(f"Snapshots directory not found: {snapshots_dir}")

    #return the latest snapshot/running file.
    files = [p for p in snapshots_dir.glob(pattern) if p.is_file()]
    return sorted(files, key=lambda p: (extract_device_name(p).lower(), -p.stat().st_mtime))

#Return path of golden config for specific device
def resolve_golden_file(device_name: str, golden_dir: Path = GOLDEN_FILE) -> Path:
    candidates = [
        golden_dir / f"{device_name}.cfg",
        golden_dir / f"{device_name.lower()}.cfg",
        golden_dir / f"{device_name.upper()}.cfg",
        golden_dir / f"{device_name}_GOLDEN.cfg",
        golden_dir / f"{device_name.lower()}_GOLDEN.cfg",
        golden_dir / f"{device_name.upper()}_GOLDEN.cfg",
        Path(f"{device_name.lower()}_golden.cfg"),
    ]

    for candidate in candidates:
        if candidate.exists():
            return candidate
    raise FileNotFoundError(f"No golden config found for {device_name} in {golden_dir}")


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

#Pairs command with previous interface (where it does not start with " ") and returns entries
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

#Build drift file and return report params
def check_device_drifts(running_file: Path, golden_file: Path) -> dict[str, object]:
    device_name = extract_device_name(running_file)
    golden_lines = load_clean_lines(golden_file)
    running_lines = load_clean_lines(running_file)
    drift_path = make_drift_path(str(DRIFT_DIR / device_name))

    # Get added lines that were added to the "running-config"
    added = get_drift_entries(running_lines, golden_lines)
    removed = get_drift_entries(golden_lines, running_lines)

    output: list[str] = [f"DEVICE: {device_name}", f"SNAPSHOT: {running_file}", f"GOLDEN: {golden_file}"]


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

    if not added and not removed:
        output.append("OK: No changes")

    report = "\n".join(output) + "\n"
    drift_path.write_text(report, encoding="utf-8")
    return {
        "device": device_name,
        "snapshot": running_file,
        "golden": golden_file,
        "added": added,
        "removed": removed,
    }

#Run drift check on multiple devices
def run_drift_checks(snapshots: list[Path] | None = None) -> list[dict[str, object]]:
    if snapshots is None:
        snapshots = get_running_configs()
    if not snapshots:
        print(f"No snapshot files found in {RUNNING_FILE}")
        return []

    results: list[dict[str, object]] = []
    for snapshot in snapshots:
        device_name = extract_device_name(snapshot)
        try:
            golden_file = resolve_golden_file(device_name)
            results.append(check_device_drifts(snapshot, golden_file))
        except FileNotFoundError as e:
            print(f"[SKIP] {device_name}: {e}")
    return results


if __name__ == "__main__":
    run_drift_checks()