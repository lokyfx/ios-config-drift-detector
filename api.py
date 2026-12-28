import json
import subprocess
import sys
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import yaml

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE = Path(__file__).parent
reports_dir = BASE / "reports"
inventory_dir = BASE / "inventory"


def latest_report():
    if not reports_dir.exists():
        return None
    files = sorted(
        reports_dir.glob("report_*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not files:
        return None
    f = files[0]
    return {"file": f.name, "data": json.loads(f.read_text(encoding="utf-8"))}


@app.post("/api/run")
def run_script():
    p = subprocess.run(
        [sys.executable, "run.py"],
        cwd=BASE,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    return {
        "ok": p.returncode == 0,
        "output": p.stdout,
        "error": p.stderr,
        "report": latest_report(),
    }


@app.get("/api/report")
def get_report():
    return latest_report() or {"error": "No report_*.json!"}

@app.get("/api/inventory")
def get_inventory():
    files = sorted(inventory_dir.glob("*.yaml"))
    if not files:
        raise HTTPException(status_code = 404, detail="No inventory YAML found")
    data = yaml.safe_load(files[0].read_text(encoding="utf-8")) or {}
    return data

@app.post("/api/inventory")
def update_inventory(payload: dict):
    files = sorted(inventory_dir.glob("*.yaml"))
    if not files:
        raise HTTPException(status_code = 404, detail="No inventory YAML found")
    files[0].write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    return {"status": "OK"}