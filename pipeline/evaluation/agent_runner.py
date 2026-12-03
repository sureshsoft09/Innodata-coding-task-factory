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

from ..models import GateResult, GateStatus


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


def run_agent(task_dir: Path, agent: str, model: str | None, out_dir: Path, timeout_s: int = 900) -> dict:
    if not harbor_available():
        raise RuntimeError("Harbor CLI not found. Install `pip install \"harbor==0.25.*\"` and ensure Docker is running.")
    job_dir = out_dir / f"{task_dir.name}__{agent}"
    if job_dir.exists():
        shutil.rmtree(job_dir)
    job_dir.mkdir(parents=True, exist_ok=True)
    cmd = ["harbor", "run", "-p", str(task_dir), "-a", agent, "-k", "1", "-o", str(job_dir), "--no-delete", "-y"]
    if model:
        cmd += ["-m", model]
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
    (out_dir / f"{task_dir.name}__{agent}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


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
