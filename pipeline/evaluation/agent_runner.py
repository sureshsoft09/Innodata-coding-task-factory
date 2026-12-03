"""C-11 / Harbor 0.25.x verification & G6 agent evaluation runner.

Implements the exact Harbor 0.25.x grading commands from the official guidelines:
  - Baseline (nop): harbor run -p <task_dir> -a nop -k 1 -o <out_dir> --no-delete -y     (expected reward 0.0)
  - Oracle:         harbor run -p <task_dir> -a oracle -k 1 -o <out_dir> --no-delete -y  (expected reward 1.0)
  - Agent (G6):     harbor run -p <task_dir> -a <agent> -m <model> -k 1 -o <out_dir> --no-delete -y
"""
from __future__ import annotations

import json
import shutil
import subprocess
import time
from pathlib import Path

from ..models import Evidence, GateResult, GateStatus


def harbor_available() -> bool:
    return shutil.which("harbor") is not None


def _find_reward(out_dir: Path) -> float | None:
    """Read numeric reward from Harbor's job output (reward.txt or trial result.json)."""
    reward_files = sorted(out_dir.rglob("reward.txt"), key=lambda p: p.stat().st_mtime, reverse=True)
    for rf in reward_files:
        raw = rf.read_text(encoding="utf-8", errors="ignore").strip()
        if raw:
            try:
                return float(raw.splitlines()[-1].strip())
            except ValueError:
                pass
    result_files = sorted(out_dir.rglob("result.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for jf in result_files:
        try:
            data = json.loads(jf.read_text(encoding="utf-8"))
        except Exception:
            continue
        vr = data.get("verifier_result") or {}
        rewards = vr.get("rewards") or {}
        if isinstance(rewards, dict) and "reward" in rewards and rewards["reward"] is not None:
            return float(rewards["reward"])
    return None


def run_harbor_lint(task_dir: Path) -> list[dict]:
    """Run `harbor lint <task_dir> --json` and return findings (excluding expected shared-verifier note)."""
    if not harbor_available():
        return []
    proc = subprocess.run(["harbor", "lint", str(task_dir), "--json"], capture_output=True, text=True, timeout=60)
    try:
        findings = json.loads(proc.stdout)
        return findings if isinstance(findings, list) else []
    except Exception:
        return []


def run_agent(
    task_dir: Path,
    agent: str,
    model: str | None,
    out_dir: Path,
    timeout_s: int = 900,
    extra_args: list[str] | None = None,
) -> dict:
    if not harbor_available():
        raise RuntimeError("Harbor CLI not found. Install `pip install \"harbor==0.25.*\"` and ensure Docker is running.")
    model_slug = (model or "default").replace("/", "_").replace(":", "_")
    run_key = f"{task_dir.name}__{agent}__{model_slug}" if model else f"{task_dir.name}__{agent}"
    job_dir = out_dir / run_key
    if job_dir.exists():
        shutil.rmtree(job_dir)
    job_dir.mkdir(parents=True, exist_ok=True)
    cmd = ["harbor", "run", "-p", str(task_dir), "-a", agent, "-k", "1", "-o", str(job_dir), "--no-delete", "-y"]
    if model:
        cmd += ["-m", model]
    if extra_args:
        cmd += list(extra_args)
    t0 = time.monotonic()
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
        rc, out, err, timed_out = proc.returncode, proc.stdout, proc.stderr, False
    except subprocess.TimeoutExpired as exc:
        rc, out, err, timed_out = -1, str(exc.stdout or ""), str(exc.stderr or ""), True
    reward = _find_reward(job_dir)
    result = {
        "task": task_dir.name,
        "agent": agent,
        "model": model,
        "reward": reward,
        "returncode": rc,
        "timed_out": timed_out,
        "duration_s": round(time.monotonic() - t0, 2),
        "job_dir": str(job_dir),
        "stdout_tail": out[-3000:],
        "stderr_tail": err[-3000:],
    }
    (out_dir / f"{run_key}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def import_harbor_job(job_dir: Path, run_dir: Path, agent: str, model: str | None) -> list[dict]:
    """Import per-trial results from a Harbor 0.25 dataset job directory into agent_runs/ and evidence/."""
    from datetime import datetime

    out_dir = run_dir / "agent_runs"
    out_dir.mkdir(parents=True, exist_ok=True)
    model_slug = (model or "default").replace("/", "_").replace(":", "_")
    results: list[dict] = []

    # Locate trial directories (each has config.json + verifier/ or result.json)
    trial_dirs = sorted(
        {p.parent for p in job_dir.rglob("trial.log")}
        | {p.parent for p in job_dir.rglob("result.json") if p.parent != job_dir and (p.parent / "config.json").exists()}
    )
    known_tasks = sorted(p.stem for p in (run_dir / "evidence").glob("*.json"))

    for tdir in trial_dirs:
        if "__" not in tdir.name:
            continue
        prefix = tdir.name.rsplit("__", 1)[0]
        task_id: str | None = None
        cfg_file = tdir / "config.json"
        if cfg_file.exists():
            try:
                cfg_data = json.loads(cfg_file.read_text(encoding="utf-8"))
                tpath = ((cfg_data.get("task") or {}).get("path") or "").rstrip("/\\")
                if tpath:
                    cand = Path(tpath).name
                    if cand in known_tasks:
                        task_id = cand
            except Exception:
                pass
        if task_id is None:
            if prefix in known_tasks:
                task_id = prefix
            else:
                matches = [k for k in known_tasks if k.startswith(prefix)]
                if len(matches) == 1:
                    task_id = matches[0]
        if task_id is None:
            continue
        reward = _find_reward(tdir)
        duration_s = 0.0
        cost_usd = None
        in_tok = None
        out_tok = None
        exc_type = None
        t_res = tdir / "result.json"
        if t_res.exists():
            try:
                data = json.loads(t_res.read_text(encoding="utf-8"))
                sa, fa = data.get("started_at"), data.get("finished_at")
                if sa and fa:
                    duration_s = round(
                        (datetime.fromisoformat(fa.replace("Z", "+00:00")) - datetime.fromisoformat(sa.replace("Z", "+00:00"))).total_seconds(),
                        2,
                    )
                ar = data.get("agent_result") or {}
                cost_usd = ar.get("cost_usd")
                in_tok = ar.get("n_input_tokens")
                out_tok = ar.get("n_output_tokens")
                ei = data.get("exception_info") or {}
                exc_type = ei.get("exception_type") if isinstance(ei, dict) else None
            except Exception:
                pass
        res = {
            "task": task_id,
            "agent": agent,
            "model": model,
            "reward": reward,
            "returncode": 0 if exc_type is None else 1,
            "timed_out": exc_type == "AgentTimeoutError",
            "exception": exc_type,
            "duration_s": duration_s,
            "cost_usd": cost_usd,
            "n_input_tokens": in_tok,
            "n_output_tokens": out_tok,
            "trial_dir": tdir.name,
        }
        results.append(res)
        (out_dir / f"{task_id}__{agent}__{model_slug}.json").write_text(json.dumps(res, indent=2), encoding="utf-8")

    if results:
        record_g6_results(run_dir, results)
    return results


def record_g6_results(run_dir: Path, results: list[dict]) -> int:
    """Write G6_agents GateResult entries into output/<repo>/evidence/<task_id>.json."""
    by_task: dict[str, list[dict]] = {}
    for r in results:
        by_task.setdefault(r["task"], []).append(r)

    updated = 0
    ev_dir = run_dir / "evidence"
    for task_id, runs in by_task.items():
        ev_path = ev_dir / f"{task_id}.json"
        if not ev_path.exists():
            continue
        ev = Evidence(**json.loads(ev_path.read_text(encoding="utf-8")))
        clean_runs = [
            {
                "agent": r["agent"],
                "model": r.get("model"),
                "reward": r.get("reward"),
                "timed_out": bool(r.get("timed_out")),
                "returncode": r.get("returncode"),
                "duration_s": r.get("duration_s", 0.0),
                "cost_usd": r.get("cost_usd"),
                "n_input_tokens": r.get("n_input_tokens"),
                "n_output_tokens": r.get("n_output_tokens"),
            }
            for r in runs
        ]
        # Merge with any previously recorded runs for different (agent, model) pairs
        existing_gate = next((g for g in ev.gates if g.gate == "G6_agents"), None)
        merged_runs: dict[tuple[str, str | None], dict] = {}
        if existing_gate and isinstance(existing_gate.details.get("runs"), list):
            for prev in existing_gate.details["runs"]:
                merged_runs[(prev.get("agent", ""), prev.get("model"))] = prev
        for cur in clean_runs:
            merged_runs[(cur["agent"], cur["model"])] = cur
        all_runs = list(merged_runs.values())

        valid_rewards = [r["reward"] for r in all_runs if r["reward"] is not None]
        mean_r = round(sum(valid_rewards) / len(valid_rewards), 3) if valid_rewards else None
        parts = []
        for r in all_runs:
            label = f"{r['agent']}({r['model']})" if r.get("model") else r["agent"]
            rv = r["reward"]
            if rv is None:
                parts.append(f"{label}=crash")
            else:
                tag = "SOLVED" if rv >= 1.0 - 1e-6 else ("PARTIAL" if rv > 0 else "FAILED")
                parts.append(f"{label}={rv:.2f} [{tag}]")

        g6 = GateResult(
            gate="G6_agents",
            status=GateStatus.PASS if valid_rewards else GateStatus.FAIL,
            summary="; ".join(parts),
            details={"runs": all_runs, "mean_reward": mean_r},
            duration_s=round(sum(r.get("duration_s", 0.0) for r in all_runs), 2),
        )
        ev.gates = [g6 if g.gate == "G6_agents" else g for g in ev.gates]
        if not any(g.gate == "G6_agents" for g in ev.gates):
            ev.gates.append(g6)
        ev_path.write_text(ev.model_dump_json(indent=2), encoding="utf-8")
        updated += 1
    return updated


def verify_task_with_harbor(task_dir: Path, out_dir: Path, timeout_s: int = 900) -> GateResult:
    """Gate G5b: official Harbor 0.25.x nop (reward==0.0) and oracle (reward==1.0) container checks."""
    t0 = time.monotonic()
    if not harbor_available():
        return GateResult(gate="G5b_harbor", status=GateStatus.SKIPPED, summary="harbor CLI not installed")

    lint_findings = run_harbor_lint(task_dir)
    blocking_lint = [
        f for f in lint_findings
        if f.get("rule") in ("invalid-task-config", "unknown-config-field", "invalid-task-files")
    ]
    if blocking_lint:
        return GateResult(
            gate="G5b_harbor",
            status=GateStatus.FAIL,
            summary=f"harbor lint failed: {blocking_lint[0].get('message', blocking_lint[0])}",
            details={"lint_findings": lint_findings},
            duration_s=round(time.monotonic() - t0, 2),
        )

    nop = run_agent(task_dir, "nop", None, out_dir, timeout_s=timeout_s)
    oracle = run_agent(task_dir, "oracle", None, out_dir, timeout_s=timeout_s)
    nop_ok = nop["reward"] is not None and abs(nop["reward"] - 0.0) < 1e-6 and not nop["timed_out"]
    oracle_ok = oracle["reward"] is not None and abs(oracle["reward"] - 1.0) < 1e-6 and not oracle["timed_out"]
    ok = nop_ok and oracle_ok
    summary = (
        f"Harbor 0.25 verified: nop={nop['reward']}, oracle={oracle['reward']}"
        if ok else
        f"Harbor 0.25 check failed: nop={nop['reward']} (want 0.0), oracle={oracle['reward']} (want 1.0)"
    )
    return GateResult(
        gate="G5b_harbor",
        status=GateStatus.PASS if ok else GateStatus.FAIL,
        summary=summary,
        details={
            "harbor_nop": {"reward": nop["reward"], "returncode": nop["returncode"], "duration_s": nop["duration_s"]},
            "harbor_oracle": {"reward": oracle["reward"], "returncode": oracle["returncode"], "duration_s": oracle["duration_s"]},
            "lint_warnings": [f.get("rule") for f in lint_findings],
        },
        duration_s=round(time.monotonic() - t0, 2),
    )
