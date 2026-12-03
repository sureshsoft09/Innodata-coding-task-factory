"""Unit tests for G6 Harbor agent evaluation recording and report integration."""
from __future__ import annotations

import json
from pathlib import Path

from pipeline.evaluation.agent_runner import import_harbor_job, record_g6_results
from pipeline.models import Category, Difficulty, Evidence, GateResult, GateStatus, Strategy
from pipeline.reporting import build_report


def _write_ev(ev_dir: Path, task_id: str, diff: Difficulty, shipped: bool = True) -> None:
    ev = Evidence(
        task_id=task_id,
        repo="pallets_click",
        base_commit="cf19179e8e2fd54c601378cec9e0d21bb12b6fb1",
        title=f"Title for {task_id}",
        strategy=Strategy.RULE_MUTATION,
        category=Category.VALIDATION,
        difficulty=diff,
        rules=3,
        gates=[
            GateResult(gate="G0_structure", status=GateStatus.PASS, summary="ok"),
            GateResult(gate="G3_mutation", status=GateStatus.PASS, summary="90%", details={"kill_rate": 0.9}),
            GateResult(gate="G5b_harbor", status=GateStatus.PASS, summary="nop=0.0, oracle=1.0"),
            GateResult(gate="G6_agents", status=GateStatus.SKIPPED, summary="not run yet"),
        ],
        shipped=shipped,
    )
    (ev_dir / f"{task_id}.json").write_text(ev.model_dump_json(indent=2), encoding="utf-8")


def test_record_g6_results_and_report(tmp_path: Path):
    run_dir = tmp_path / "pallets_click"
    ev_dir = run_dir / "evidence"
    ev_dir.mkdir(parents=True)
    for tid in ("t-easy", "t-med", "t-hard"):
        (run_dir / "tasks" / tid).mkdir(parents=True)
        (run_dir / "tasks" / tid / "instruction.md").write_text(f"Task {tid} unique spec words", encoding="utf-8")

    _write_ev(ev_dir, "t-easy", Difficulty.EASY)
    _write_ev(ev_dir, "t-med", Difficulty.MEDIUM)
    _write_ev(ev_dir, "t-hard", Difficulty.HARD)

    results = [
        {"task": "t-easy", "agent": "terminus-2", "model": "vertex_ai/gemini-3.8-flash", "reward": 1.0, "returncode": 0, "timed_out": False, "duration_s": 42.0},
        {"task": "t-med", "agent": "terminus-2", "model": "vertex_ai/gemini-3.8-flash", "reward": 0.5, "returncode": 0, "timed_out": False, "duration_s": 85.0},
        {"task": "t-hard", "agent": "terminus-2", "model": "vertex_ai/gemini-3.8-flash", "reward": 0.0, "returncode": 0, "timed_out": False, "duration_s": 110.0},
    ]
    assert record_g6_results(run_dir, results) == 3

    ev_med = json.loads((ev_dir / "t-med.json").read_text(encoding="utf-8"))
    g6 = next(g for g in ev_med["gates"] if g["gate"] == "G6_agents")
    assert g6["status"] == "pass"
    assert "0.50 [PARTIAL]" in g6["summary"]

    metrics = build_report(run_dir, "pallets_click")
    ae = metrics["agent_eval"]
    assert ae["evaluated_tasks"] == 3
    m = ae["by_model"]["terminus-2 (vertex_ai/gemini-3.8-flash)"]
    assert m["solved"] == 1
    assert m["partial"] == 1
    assert m["failed"] == 1
    assert m["pass_at_1"] == 0.333
    assert m["mean_reward"] == 0.5
    assert m["by_difficulty"]["easy"]["pass_at_1"] == 1.0
    assert m["by_difficulty"]["hard"]["pass_at_1"] == 0.0

    md = (run_dir / "report" / "REPORT.md").read_text(encoding="utf-8")
    assert "G6 Coding Agent Evaluation" in md
    assert "terminus-2 (vertex_ai/gemini-3.8-flash)" in md
    html_out = (run_dir / "report" / "index.html").read_text(encoding="utf-8")
    assert "G6 Coding Agent Evaluation" in html_out


def test_import_harbor_job_handles_32char_truncated_trial_names(tmp_path: Path):
    run_dir = tmp_path / "pallets_click"
    ev_dir = run_dir / "evidence"
    ev_dir.mkdir(parents=True)
    long_id = "add-memoization-decorato-c10-0017"
    _write_ev(ev_dir, long_id, Difficulty.MEDIUM)

    job_dir = tmp_path / "hb_job" / "2026-12-03__16-00-00"
    trial_dir = job_dir / f"{long_id[:32]}__AbCdEfG"
    (trial_dir / "verifier").mkdir(parents=True)
    (trial_dir / "config.json").write_text(
        json.dumps({"task": {"path": f"/app/output/pallets_click/tasks/{long_id}"}}),
        encoding="utf-8",
    )
    (trial_dir / "verifier" / "reward.txt").write_text("0.75\n", encoding="utf-8")
    (trial_dir / "result.json").write_text(
        json.dumps({
            "started_at": "2026-12-03T16:00:00Z",
            "finished_at": "2026-12-03T16:02:00Z",
            "agent_result": {"cost_usd": 0.14, "n_input_tokens": 10000, "n_output_tokens": 500},
        }),
        encoding="utf-8",
    )

    imported = import_harbor_job(tmp_path / "hb_job", run_dir, "terminus-2", "vertex_ai/gemini-3.8-flash")
    assert len(imported) == 1
    assert imported[0]["task"] == long_id
    assert imported[0]["reward"] == 0.75
    assert imported[0]["duration_s"] == 120.0
    assert imported[0]["cost_usd"] == 0.14
