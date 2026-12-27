import json
import subprocess
import sys
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE = Path(__file__).parent
reports_dir = BASE / "reports"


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
