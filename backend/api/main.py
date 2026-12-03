"""C-13: FastAPI backend. Reads generated artefacts from output/ (works offline for the demo).

Run: uvicorn backend.api.main:app --reload --port 8000
TODO(P4-1): POST /runs with background execution + SSE progress, SQLite run history.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

OUTPUT = Path(os.environ.get("TF_OUTPUT_DIR", "output")).resolve()

app = FastAPI(title="Task Factory API", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])


def _read_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _safe_name(name: str) -> str:
    if not name.replace("-", "").replace("_", "").isalnum():
        raise HTTPException(400, "invalid name")
    return name


@app.get("/api/health")
def health():
    return {"status": "ok", "output_dir": str(OUTPUT)}


@app.get("/api/repos")
def repos():
    return sorted(p.name for p in OUTPUT.iterdir() if (p / "evidence").exists()) if OUTPUT.exists() else []


@app.get("/api/repos/{repo}/metrics")
def metrics(repo: str):
    p = OUTPUT / _safe_name(repo) / "report" / "metrics.json"
    if not p.exists():
        raise HTTPException(404, "no metrics yet - run the pipeline")
    return _read_json(p)


@app.get("/api/repos/{repo}/tasks")
def tasks(repo: str):
    ev_dir = OUTPUT / _safe_name(repo) / "evidence"
    out = []
    for p in sorted(ev_dir.glob("*.json")):
        e = _read_json(p)
        out.append({k: e[k] for k in ("task_id", "title", "category", "strategy", "difficulty", "shipped")}
                   | {"gates": {g["gate"]: g["status"] for g in e["gates"]}})
    return out


@app.get("/api/repos/{repo}/tasks/{task_id}")
def task_detail(repo: str, task_id: str):
    run = OUTPUT / _safe_name(repo)
    ev = run / "evidence" / f"{_safe_name(task_id)}.json"
    if not ev.exists():
        raise HTTPException(404, "task not found")
    evidence = _read_json(ev)
    folder = run / ("tasks" if evidence["shipped"] else "rejected") / task_id
    instruction = (folder / "instruction.md").read_text(encoding="utf-8") if (folder / "instruction.md").exists() else ""
    patch = folder / "solution" / "patch.diff"
    f2p = folder / "tests" / "fail_to_pass.json"
    p2p = folder / "tests" / "pass_to_pass.json"
    return {
        "evidence": evidence,
        "instruction": instruction,
        "patch": patch.read_text(encoding="utf-8") if patch.exists() else None,
        "fail_to_pass": _read_json(f2p) if f2p.exists() else [],
        "pass_to_pass_count": len(_read_json(p2p)) if p2p.exists() else 0,
    }
