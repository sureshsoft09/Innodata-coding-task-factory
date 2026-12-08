"""FastAPI backend & unified web server for Coding Task Factory (Innodata AI Hackathon — Track 1).

Serves:
  - Production benchmark artifacts from `output/` (pallets/click Harbor 0.25.0 run + audit reports)
  - Harbor 0.25.0 task package inspection & on-demand `.zip` downloads
  - Live Engine Lab endpoints executing the real deterministic pipeline (G0-G4 smoke run, G3 AST
    mutator, G0 2-layer safety screener) safely at $0 LLM cost
  - Bundled React production SPA (`frontend/dist`) for single-container Cloud Run deployment

Run locally: uvicorn backend.api.main:app --reload --port 8000
"""
from __future__ import annotations

import ast
import difflib
import io
import json
import os
import tempfile
import threading
import time
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.api.live_ai import LIVE_AI_GUARD, SynthesizeRequest, synthesize_and_audit
from pipeline.config import load_repo_config, load_run_config
from pipeline.models import Candidate, Category, Difficulty, Strategy
from pipeline.run import run_pipeline
from pipeline.validation.mutation import generate_mutants
from pipeline.validation.safety import screen_candidate, screen_code

ROOT_DIR = Path(__file__).resolve().parents[2]
OUTPUT = Path(os.environ.get("TF_OUTPUT_DIR", str(ROOT_DIR / "output"))).resolve()
FRONTEND_DIST = Path(os.environ.get("TF_FRONTEND_DIR", str(ROOT_DIR / "frontend" / "dist"))).resolve()

_SMOKE_LOCK = threading.Lock()

app = FastAPI(
    title="Coding Task Factory API",
    description="Innodata AI Hackathon (Track 1) — Automated Harbor 0.25.0 Coding Benchmark & RLVR Engine",
    version="1.0.0",
)

cors_origins = [
    origin.strip()
    for origin in os.environ.get("TF_CORS_ORIGINS", "http://localhost:5173,http://localhost:8000").split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


class MutateRequest(BaseModel):
    filename: str = Field(default="intrange_step.py", min_length=1, max_length=120)
    source: str = Field(..., min_length=1, max_length=20_000)
    limit: int = Field(default=25, ge=1, le=50)


class SafetyRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=300)
    instruction: str = Field(default="", max_length=15_000)
    rules: list[str] = Field(default_factory=list, max_length=25)
    solution_code: str = Field(default="", max_length=20_000)
    test_code: str = Field(default="", max_length=20_000)


def _read_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _safe_name(name: str) -> str:
    if not name or not name.replace("-", "").replace("_", "").isalnum():
        raise HTTPException(400, "invalid name")
    return name


def _list_repo_names() -> list[str]:
    if not OUTPUT.exists():
        return []
    names = sorted(p.name for p in OUTPUT.iterdir() if p.is_dir() and (p / "evidence").exists())
    if "pallets_click" in names:
        names.remove("pallets_click")
        names.insert(0, "pallets_click")
    return names


def _collect_harbor_files(folder: Path) -> list[dict[str, str]]:
    """Collect key Harbor 0.25.x package artifacts for in-browser inspection."""
    if not folder.exists():
        return []
    ordered_specs = [
        ("task.toml", "toml"),
        ("environment/Dockerfile", "dockerfile"),
        ("tests/verify.py", "python"),
        ("tests/test.sh", "bash"),
        ("solution/solve.sh", "bash"),
        ("metadata.json", "json"),
    ]
    files: list[dict[str, str]] = []
    seen: set[str] = set()
    for rel, lang in ordered_specs:
        fp = folder / rel
        if fp.is_file():
            files.append({"path": rel, "language": lang, "content": fp.read_text(encoding="utf-8", errors="replace")})
            seen.add(rel)
    feature_dir = folder / "tests" / "feature"
    if feature_dir.is_dir():
        for fp in sorted(feature_dir.rglob("*.py")):
            rel = fp.relative_to(folder).as_posix()
            if rel not in seen:
                files.append({
                    "path": rel,
                    "language": "python",
                    "content": fp.read_text(encoding="utf-8", errors="replace"),
                })
                seen.add(rel)
    return files


def _build_task_detail(run: Path, task_id: str) -> dict:
    ev = run / "evidence" / f"{task_id}.json"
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
        "harbor_files": _collect_harbor_files(folder),
    }


@app.get("/api/health")
def health():
    ai_stat = LIVE_AI_GUARD.status()
    return {
        "status": "ok",
        "output_dir": str(OUTPUT),
        "repos": _list_repo_names(),
        "live_engine": True,
        "live_vertex_ai": ai_stat["enabled"],
        "live_vertex_model": ai_stat["model"],
        "frontend_bundled": (FRONTEND_DIST / "index.html").is_file(),
    }


@app.get("/api/repos")
def repos():
    return _list_repo_names()


@app.get("/api/repos/{repo}/metrics")
def metrics(repo: str):
    p = OUTPUT / _safe_name(repo) / "report" / "metrics.json"
    if not p.exists():
        raise HTTPException(404, "no metrics yet - run the pipeline")
    return _read_json(p)


@app.get("/api/repos/{repo}/tasks")
def tasks(repo: str):
    ev_dir = OUTPUT / _safe_name(repo) / "evidence"
    if not ev_dir.is_dir():
        raise HTTPException(404, "repo not found")
    out = []
    for p in sorted(ev_dir.glob("*.json")):
        e = _read_json(p)
        out.append(
            {k: e[k] for k in ("task_id", "title", "category", "strategy", "difficulty", "shipped")}
            | {"gates": {g["gate"]: g["status"] for g in e["gates"]}}
        )
    return out


@app.get("/api/repos/{repo}/tasks/{task_id}")
def task_detail(repo: str, task_id: str):
    run = OUTPUT / _safe_name(repo)
    return _build_task_detail(run, _safe_name(task_id))


@app.get("/api/repos/{repo}/tasks/{task_id}/download")
def download_task_zip(repo: str, task_id: str):
    """Stream the complete Harbor 0.25.x task folder as a ready-to-run .zip archive."""
    safe_repo = _safe_name(repo)
    safe_tid = _safe_name(task_id)
    run = OUTPUT / safe_repo
    ev = run / "evidence" / f"{safe_tid}.json"
    if not ev.exists():
        raise HTTPException(404, "task not found")
    evidence = _read_json(ev)
    folder = run / ("tasks" if evidence["shipped"] else "rejected") / safe_tid
    if not folder.is_dir():
        raise HTTPException(404, "task package folder not found")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for fp in sorted(folder.rglob("*")):
            if fp.is_file():
                arcname = f"{safe_tid}/{fp.relative_to(folder).as_posix()}"
                zf.write(fp, arcname)
        zf.writestr(f"{safe_tid}/evidence.json", ev.read_text(encoding="utf-8"))
    headers = {"Content-Disposition": f'attachment; filename="{safe_tid}-harbor-0.25.zip"'}
    return Response(content=buf.getvalue(), media_type="application/zip", headers=headers)


@app.get("/api/repos/{repo}/report", response_class=HTMLResponse)
def repo_report(repo: str):
    """Serve the standalone offline HTML audit report for the selected repository."""
    p = OUTPUT / _safe_name(repo) / "report" / "index.html"
    if not p.exists():
        raise HTTPException(404, "HTML report not found for this repository")
    return HTMLResponse(content=p.read_text(encoding="utf-8"))


@app.post("/api/live/smoke")
def live_smoke_run():
    """Execute the real deterministic 7-gate pipeline (G0-G4 + Harbor packaging) live on sample_repo.

    Runs inside an isolated temp directory at $0 LLM cost so evaluators can verify the working
    AST mutation & gate engine on demand without affecting committed benchmark artifacts.
    """
    t0 = time.perf_counter()
    with _SMOKE_LOCK:
        with tempfile.TemporaryDirectory(prefix="tf_live_smoke_") as tmp_str:
            tmp = Path(tmp_str)
            cfg = load_run_config(ROOT_DIR / "configs" / "smoke.yaml")
            repo_cfg = load_repo_config(ROOT_DIR / "configs" / "repos" / "sample_repo.yaml")
            if repo_cfg.path and not Path(repo_cfg.path).is_absolute():
                repo_cfg.path = str((ROOT_DIR / repo_cfg.path).resolve())
            cfg.output_dir = str(tmp / "output")
            cfg.work_dir = str(tmp / "work")

            drafts_dir = ROOT_DIR / "tests" / "fixtures" / "sample_drafts"
            run_metrics = run_pipeline(cfg, repo_cfg, drafts_dir=drafts_dir)

            run_dir = Path(cfg.output_dir) / repo_cfg.name
            baseline = _read_json(run_dir / "baseline.json") if (run_dir / "baseline.json").exists() else {}
            profile = _read_json(run_dir / "repo_profile.json") if (run_dir / "repo_profile.json").exists() else {}

            live_tasks = []
            for p in sorted((run_dir / "evidence").glob("*.json")):
                e = _read_json(p)
                tid = e["task_id"]
                summary = {k: e[k] for k in ("task_id", "title", "category", "strategy", "difficulty", "shipped")} | {
                    "gates": {g["gate"]: g["status"] for g in e["gates"]}
                }
                live_tasks.append({"summary": summary, "detail": _build_task_detail(run_dir, tid)})

    elapsed = round(time.perf_counter() - t0, 2)
    return {
        "run_id": f"live-{datetime.now(UTC).strftime('%H%M%S')}",
        "executed_at": datetime.now(UTC).isoformat(),
        "repo": "sample_repo",
        "duration_s": elapsed,
        "smoke_ok": run_metrics.get("shipped") == 2 and run_metrics.get("rejected") == 1,
        "baseline": {
            "stable_passing": len(baseline.get("stable_passing", [])),
            "stable_passing_nodes": len(baseline.get("stable_passing_nodes", [])),
            "flaky": len(baseline.get("flaky", [])),
            "runs": baseline.get("runs", cfg.baseline_runs),
        },
        "repo_profile": profile.get("totals", {}),
        "metrics": run_metrics,
        "tasks": live_tasks,
    }


@app.post("/api/live/mutate")
def live_mutate(req: MutateRequest):
    """Run the real G3 Python AST mutation engine live on evaluator-supplied source code."""
    t0 = time.perf_counter()
    try:
        baseline = ast.unparse(ast.parse(req.source))
        mutants = generate_mutants(req.filename, req.source, allowed=None, limit=req.limit)
    except SyntaxError as exc:
        raise HTTPException(
            status_code=422,
            detail=f"Python syntax error on line {exc.lineno or '?'}: {exc.msg}",
        ) from exc

    base_lines = baseline.splitlines()
    op_counts: dict[str, int] = {}
    items = []
    for m in mutants:
        kind = m.description.split()[0] if m.description else "other"
        op_counts[kind] = op_counts.get(kind, 0) + 1
        mut_lines = m.source.splitlines()
        diff_lines = list(
            difflib.unified_diff(
                base_lines,
                mut_lines,
                fromfile=f"a/{req.filename}",
                tofile=f"b/{m.mutant_id}",
                n=1,
                lineterm="",
            )
        )
        items.append({
            "mutant_id": m.mutant_id,
            "description": m.description,
            "lineno": m.lineno,
            "diff": "\n".join(diff_lines),
        })

    return {
        "filename": req.filename,
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "total_mutants": len(items),
        "operator_counts": op_counts,
        "mutants": items,
    }


@app.post("/api/live/safety")
def live_safety(req: SafetyRequest):
    """Run the real G0 2-layer safety & anti-shortcut screener live on spec, solution, and tests."""
    t0 = time.perf_counter()
    cand = Candidate(
        task_id="live-check",
        title=req.title,
        category=Category.VALIDATION,
        strategy=Strategy.RULE_MUTATION,
        difficulty=Difficulty.MEDIUM,
        rationale="Live evaluator safety audit",
        rules=req.rules,
    )
    intent_hits = screen_candidate(cand, req.instruction)
    solution_hits = screen_code({"solution.py": req.solution_code}, is_tests=False) if req.solution_code.strip() else []
    test_hits = screen_code({"test_feature.py": req.test_code}, is_tests=True) if req.test_code.strip() else []
    all_hits = intent_hits + solution_hits + test_hits

    return {
        "passed": len(all_hits) == 0,
        "verdict": "PASS" if not all_hits else "REJECT",
        "duration_ms": round((time.perf_counter() - t0) * 1000, 2),
        "hits": all_hits,
        "layers": [
            {"name": "Layer 1 · Intent & Spec Screen (G0)", "status": "pass" if not intent_hits else "fail", "hits": intent_hits},
            {"name": "Layer 2a · Solution Code Safety Screen (G0)", "status": "pass" if not solution_hits else "fail", "hits": solution_hits},
            {"name": "Layer 2b · Hidden Test & Credential Guardrail (G0)", "status": "pass" if not test_hits else "fail", "hits": test_hits},
        ],
    }


@app.get("/api/live/ai-status")
def live_ai_status():
    """Return Vertex AI live synthesizer configuration and remaining demo quota."""
    return LIVE_AI_GUARD.status()


@app.post("/api/live/synthesize")
def live_synthesize(req: SynthesizeRequest, request: Request):
    """Synthesize a brand-new coding task with live Vertex AI Gemini and audit via G0 + G3 + blind G5."""
    fwd = request.headers.get("x-forwarded-for", "")
    client_ip = fwd.split(",")[0].strip() if fwd else (request.client.host if request.client else "unknown")
    return synthesize_and_audit(req, client_ip=client_ip)


# ==================== UNIFIED PRODUCTION FRONTEND SERVING ====================
if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="frontend-assets")


@app.get("/", include_in_schema=False)
def serve_spa_root():
    index = FRONTEND_DIST / "index.html"
    if index.is_file():
        return FileResponse(index)
    return {
        "service": "Coding Task Factory API",
        "docs": "/docs",
        "health": "/api/health",
        "repos": "/api/repos",
    }


@app.get("/{full_path:path}", include_in_schema=False)
def serve_spa_fallback(full_path: str):
    if full_path.startswith(("api/", "docs", "redoc", "openapi.json")):
        raise HTTPException(404, "Not found")
    candidate = (FRONTEND_DIST / full_path).resolve()
    if candidate.is_file() and FRONTEND_DIST in candidate.parents:
        return FileResponse(candidate)
    index = FRONTEND_DIST / "index.html"
    if index.is_file():
        return FileResponse(index)
    raise HTTPException(404, "Not found")
