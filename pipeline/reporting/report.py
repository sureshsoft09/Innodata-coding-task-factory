"""C-16: aggregate evidence into metrics.json + REPORT.md (judges can read without running anything).

TODO(P4-3): HTML report with charts (Plotly), agent results section, diversity score.
"""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from ..models import Evidence, GateStatus

GATES = ["G0_structure", "G1_starting_state", "G2_reference", "G3_mutation", "G4_partial", "G5_clarity", "G6_agents"]
ICON = {GateStatus.PASS: "PASS", GateStatus.FAIL: "FAIL", GateStatus.SKIPPED: "skip"}


def load_evidence(evidence_dir: Path) -> list[Evidence]:
    return [Evidence(**json.loads(p.read_text(encoding="utf-8"))) for p in sorted(evidence_dir.glob("*.json"))]


def compute_metrics(evs: list[Evidence]) -> dict:
    shipped = [e for e in evs if e.shipped]
    rejected_at = Counter()
    for e in evs:
        if not e.shipped:
            default = "generation_error" if not e.gates else "other"
            first_fail = next((g.gate for g in e.gates if g.status == GateStatus.FAIL), default)
            rejected_at[first_fail] += 1
    kill_rates = [g.details.get("kill_rate") for e in shipped for g in e.gates
                  if g.gate == "G3_mutation" and g.details.get("kill_rate") is not None]
    return {
        "candidates": len(evs),
        "shipped": len(shipped),
        "rejected": len(evs) - len(shipped),
        "yield": round(len(shipped) / len(evs), 3) if evs else 0.0,
        "rejected_at_gate": dict(rejected_at),
        "shipped_by_category": dict(Counter(e.category.value for e in shipped)),
        "shipped_by_difficulty": dict(Counter(e.difficulty.value for e in shipped)),
        "shipped_by_strategy": dict(Counter(e.strategy.value for e in shipped)),
        "mutation_kill_rate_mean": round(sum(kill_rates) / len(kill_rates), 3) if kill_rates else None,
        "mutation_kill_rate_min": min(kill_rates) if kill_rates else None,
        "total_cost_usd": round(sum(e.cost_usd for e in evs), 4),
        "cost_per_shipped_task_usd": round(sum(e.cost_usd for e in evs) / len(shipped), 4) if shipped else None,
        "total_duration_s": round(sum(e.duration_s for e in evs), 1),
    }


def build_report(run_dir: Path, repo_name: str) -> dict:
    evs = load_evidence(run_dir / "evidence")
    metrics = compute_metrics(evs)
    report_dir = run_dir / "report"
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    lines = [f"# Task Factory report: `{repo_name}`", "",
             f"**Candidates:** {metrics['candidates']} | **Shipped:** {metrics['shipped']} | "
             f"**Rejected:** {metrics['rejected']} | **Yield:** {metrics['yield']:.0%}", "",
             f"Mean mutation kill rate (shipped): {metrics['mutation_kill_rate_mean']}", "",
             "## Gate results", "",
             "| Task | Category | Strategy | " + " | ".join(g.split("_")[0] for g in GATES) + " | Shipped |",
             "|---|---|---|" + "---|" * len(GATES) + "---|"]
    for e in evs:
        by = {g.gate: g for g in e.gates}
        cells = [ICON[by[g].status] if g in by else "-" for g in GATES]
        lines.append(f"| {e.task_id} | {e.category.value} | {e.strategy.value} | " + " | ".join(cells)
                     + f" | {'YES' if e.shipped else 'no'} |")
    lines += ["", "## Details", ""]
    for e in evs:
        lines.append(f"### {e.task_id}: {e.title} ({'SHIPPED' if e.shipped else 'REJECTED'})")
        for g in e.gates:
            lines.append(f"- **{g.gate}** [{ICON[g.status]}] {g.summary}")
            if g.gate == "G3_mutation" and g.details.get("survivors"):
                for s in g.details["survivors"][:8]:
                    lines.append(f"  - surviving mutant line {s['line']}: {s['change']}")
        if e.reasons:
            lines.append(f"- Rejection reasons: {'; '.join(e.reasons)}")
        lines.append("")
    (report_dir / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    return metrics
