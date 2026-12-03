"""C-16: aggregate evidence into metrics.json + REPORT.md + static offline index.html."""
from __future__ import annotations

import html
import json
import re
from collections import Counter
from pathlib import Path

from ..models import Evidence, GateStatus

GATES = [
    "G0_structure", "G1_starting_state", "G2_reference", "G3_mutation",
    "G4_partial", "G5_clarity", "G5b_harbor", "G6_agents",
]
ICON = {GateStatus.PASS: "PASS", GateStatus.FAIL: "FAIL", GateStatus.SKIPPED: "skip"}


def load_evidence(evidence_dir: Path) -> list[Evidence]:
    return [Evidence(**json.loads(p.read_text(encoding="utf-8"))) for p in sorted(evidence_dir.glob("*.json"))]


def _tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9_]+", text.lower()) if len(t) > 2}


def compute_diversity(run_dir: Path, shipped: list[Evidence]) -> dict[str, float | int | None]:
    """Mean pairwise Jaccard distance (0..1, higher = more diverse) across shipped instructions."""
    if len(shipped) < 2:
        return {"mean_instruction_distance": None, "unique_categories": len({e.category for e in shipped})}
    tok_sets: list[set[str]] = []
    for e in shipped:
        inst_path = run_dir / "tasks" / e.task_id / "instruction.md"
        text = inst_path.read_text(encoding="utf-8") if inst_path.exists() else e.title
        tok_sets.append(_tokens(text))
    dists: list[float] = []
    for i in range(len(tok_sets)):
        for j in range(i + 1, len(tok_sets)):
            a, b = tok_sets[i], tok_sets[j]
            sim = len(a & b) / max(1, len(a | b))
            dists.append(1.0 - sim)
    return {
        "mean_instruction_distance": round(sum(dists) / len(dists), 3) if dists else None,
        "min_instruction_distance": round(min(dists), 3) if dists else None,
        "unique_categories": len({e.category for e in shipped}),
        "unique_strategies": len({e.strategy for e in shipped}),
    }


def compute_agent_eval(shipped: list[Evidence]) -> dict | None:
    """Aggregate G6 Harbor agent evaluation runs across shipped tasks."""
    by_model: dict[str, list[tuple[Evidence, dict]]] = {}
    evaluated_task_ids: set[str] = set()
    for e in shipped:
        g6 = next((g for g in e.gates if g.gate == "G6_agents"), None)
        if not g6 or not isinstance(g6.details.get("runs"), list):
            continue
        for run in g6.details["runs"]:
            label = f"{run.get('agent', '?')} ({run.get('model')})" if run.get("model") else str(run.get("agent", "?"))
            by_model.setdefault(label, []).append((e, run))
            evaluated_task_ids.add(e.task_id)
    if not by_model:
        return None

    model_summaries: dict[str, dict] = {}
    for label, entries in sorted(by_model.items()):
        rewards = [r["reward"] for _, r in entries if r.get("reward") is not None]
        solved = sum(1 for rv in rewards if rv >= 1.0 - 1e-6)
        partial = sum(1 for rv in rewards if 0.0 < rv < 1.0 - 1e-6)
        failed = sum(1 for rv in rewards if rv <= 0.0)
        crashed = len(entries) - len(rewards)
        by_diff: dict[str, dict] = {}
        for diff in ("easy", "medium", "hard"):
            d_entries = [(e, r) for e, r in entries if e.difficulty.value == diff]
            if not d_entries:
                continue
            d_rewards = [r["reward"] for _, r in d_entries if r.get("reward") is not None]
            d_solved = sum(1 for rv in d_rewards if rv >= 1.0 - 1e-6)
            by_diff[diff] = {
                "evaluated": len(d_entries),
                "solved": d_solved,
                "pass_at_1": round(d_solved / len(d_entries), 3),
                "mean_reward": round(sum(d_rewards) / len(d_rewards), 3) if d_rewards else None,
            }
        model_summaries[label] = {
            "evaluated": len(entries),
            "solved": solved,
            "partial": partial,
            "failed": failed,
            "crashed": crashed,
            "pass_at_1": round(solved / len(entries), 3) if entries else 0.0,
            "mean_reward": round(sum(rewards) / len(rewards), 3) if rewards else None,
            "mean_duration_s": round(sum(r.get("duration_s", 0.0) for _, r in entries) / len(entries), 1),
            "by_difficulty": by_diff,
            "per_task": {
                e.task_id: {
                    "difficulty": e.difficulty.value,
                    "category": e.category.value,
                    "reward": r.get("reward"),
                    "duration_s": r.get("duration_s"),
                }
                for e, r in entries
            },
        }
    return {"evaluated_tasks": len(evaluated_task_ids), "by_model": model_summaries}


def compute_metrics(evs: list[Evidence], run_dir: Path | None = None) -> dict:
    shipped = [e for e in evs if e.shipped]
    rejected_at = Counter()
    for e in evs:
        if not e.shipped:
            default = "generation_error" if not e.gates else "other"
            first_fail = next((g.gate for g in e.gates if g.status == GateStatus.FAIL), default)
            rejected_at[first_fail] += 1
    kill_rates = [g.details.get("kill_rate") for e in shipped for g in e.gates
                  if g.gate == "G3_mutation" and g.details.get("kill_rate") is not None]
    harbor_verified = sum(
        1 for e in shipped if any(g.gate == "G5b_harbor" and g.status == GateStatus.PASS for g in e.gates)
    )
    out = {
        "candidates": len(evs),
        "shipped": len(shipped),
        "rejected": len(evs) - len(shipped),
        "yield": round(len(shipped) / len(evs), 3) if evs else 0.0,
        "harbor_verified": harbor_verified,
        "rejected_at_gate": dict(rejected_at),
        "shipped_by_category": dict(Counter(e.category.value for e in shipped)),
        "shipped_by_difficulty": dict(Counter(e.difficulty.value for e in shipped)),
        "shipped_by_strategy": dict(Counter(e.strategy.value for e in shipped)),
        "mutation_kill_rate_mean": round(sum(kill_rates) / len(kill_rates), 3) if kill_rates else None,
        "mutation_kill_rate_min": min(kill_rates) if kill_rates else None,
        "total_cost_usd": round(sum(e.cost_usd for e in evs), 4),
        "cost_per_shipped_task_usd": round(sum(e.cost_usd for e in evs) / len(shipped), 4) if shipped else None,
        "total_tokens": sum(e.tokens for e in evs),
        "total_duration_s": round(sum(e.duration_s for e in evs), 1),
    }
    if run_dir is not None:
        out["diversity"] = compute_diversity(run_dir, shipped)
    agent_eval = compute_agent_eval(shipped)
    if agent_eval is not None:
        out["agent_eval"] = agent_eval
    return out


def _render_html(repo_name: str, metrics: dict, evs: list[Evidence]) -> str:
    def esc(v: object) -> str:
        return html.escape(str(v))

    def bars(title: str, mapping: dict[str, int]) -> str:
        if not mapping:
            return f"<div class='panel'><h3>{esc(title)}</h3><p class='muted'>None</p></div>"
        mx = max(mapping.values()) or 1
        rows = "".join(
            f"<div class='bar-row'><span class='bar-label'>{esc(k)}</span>"
            f"<div class='bar-track'><div class='bar-fill' style='width:{int(100 * v / mx)}%'></div></div>"
            f"<span class='bar-val'>{v}</span></div>"
            for k, v in sorted(mapping.items())
        )
        return f"<div class='panel'><h3>{esc(title)}</h3>{rows}</div>"

    div = (metrics.get("diversity") or {}).get("mean_instruction_distance")
    cards = [
        ("Candidates", metrics["candidates"]),
        ("Shipped", metrics["shipped"]),
        ("Rejected", metrics["rejected"]),
        ("Yield", f"{metrics['yield']:.0%}"),
        ("Harbor Verified", f"{metrics['harbor_verified']}/{metrics['shipped']}"),
        ("Mean Kill Rate", f"{metrics['mutation_kill_rate_mean']:.1%}" if metrics["mutation_kill_rate_mean"] is not None else "-"),
        ("Diversity Dist", f"{div:.2f}" if div is not None else "-"),
        ("Est. Cost (USD)", f"${metrics['total_cost_usd']:.3f}"),
    ]
    cards_html = "".join(
        f"<div class='card'><div class='lbl'>{esc(k)}</div><div class='val'>{esc(v)}</div></div>"
        for k, v in cards
    )

    head_gates = "".join(f"<th>{esc(g.split('_')[0])}</th>" for g in GATES)
    rows_html = []
    details_html = []
    for e in evs:
        by = {g.gate: g for g in e.gates}
        cells = "".join(
            f"<td><span class='b b-{by[g].status.value if g in by else 'none'}'>"
            f"{ICON[by[g].status] if g in by else '-'}</span></td>"
            for g in GATES
        )
        rows_html.append(
            f"<tr><td><b>{esc(e.task_id)}</b><div class='muted'>{esc(e.title)}</div></td>"
            f"<td>{esc(e.category.value)}</td><td>{esc(e.strategy.value)}</td><td>{esc(e.difficulty.value)}</td>"
            f"{cells}<td><span class='b {'b-pass' if e.shipped else 'b-fail'}'>{'SHIPPED' if e.shipped else 'REJECTED'}</span></td></tr>"
        )
        gitems = "".join(
            f"<li><span class='b b-{g.status.value}'>{ICON[g.status]}</span> <b>{esc(g.gate)}</b>: {esc(g.summary)}</li>"
            for g in e.gates
        )
        reasons = f"<p class='err'><b>Rejection reasons:</b> {esc('; '.join(e.reasons))}</p>" if e.reasons else ""
        details_html.append(
            f"<details><summary><b>{esc(e.task_id)}</b> — {esc(e.title)} "
            f"({'SHIPPED' if e.shipped else 'REJECTED'}, {e.tokens:,} tok, ${e.cost_usd:.4f}, {e.duration_s}s)</summary>"
            f"<ul>{gitems}</ul>{reasons}</details>"
        )

    agent_section = ""
    agent_eval = metrics.get("agent_eval") or {}
    if agent_eval.get("by_model"):
        a_rows = []
        for label, s in agent_eval["by_model"].items():
            diff_str = ", ".join(
                f"{d}: {v['solved']}/{v['evaluated']}" for d, v in (s.get("by_difficulty") or {}).items()
            )
            mr = f"{s['mean_reward']:.3f}" if s.get("mean_reward") is not None else "-"
            a_rows.append(
                f"<tr><td><b>{esc(label)}</b></td><td>{s['evaluated']}</td>"
                f"<td>{s['solved']}</td><td>{s['partial']}</td><td>{s['failed']}</td>"
                f"<td><b>{s['pass_at_1']:.0%}</b></td><td>{mr}</td><td>{esc(diff_str)}</td></tr>"
            )
        agent_section = (
            "<h2>G6 Coding Agent Evaluation (Harbor 0.25)</h2>"
            "<table><thead><tr><th>Agent / Model</th><th>Evaluated</th><th>Solved (1.0)</th>"
            "<th>Partial</th><th>Failed (0.0)</th><th>Pass@1</th><th>Mean Reward</th>"
            "<th>By Difficulty</th></tr></thead>"
            f"<tbody>{''.join(a_rows)}</tbody></table>"
        )

    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Task Factory Report — {esc(repo_name)}</title>
<style>
body{{font-family:system-ui,-apple-system,sans-serif;margin:2rem auto;max-width:1200px;color:#111827;background:#f8fafc;padding:0 1rem}}
h1{{margin:0 0 .25rem}} .muted{{color:#64748b;font-size:.85rem}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:.75rem;margin:1.25rem 0}}
.card{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:.85rem 1rem}}
.card .lbl{{font-size:.75rem;text-transform:uppercase;color:#64748b}} .card .val{{font-size:1.35rem;font-weight:700;margin-top:.2rem}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:1rem;margin:1.25rem 0}}
.panel{{background:#fff;border:1px solid #e2e8f0;border-radius:10px;padding:1rem}}
.panel h3{{margin:0 0 .75rem;font-size:.95rem}}
.bar-row{{display:flex;align-items:center;gap:.5rem;margin:.35rem 0;font-size:.85rem}}
.bar-label{{width:165px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
.bar-track{{flex:1;height:10px;background:#e2e8f0;border-radius:5px;overflow:hidden}}
.bar-fill{{height:100%;background:#2563eb}} .bar-val{{width:24px;text-align:right;font-weight:600}}
table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e2e8f0;border-radius:10px;overflow:hidden;font-size:.88rem;margin-bottom:1.25rem}}
th,td{{padding:.55rem .6rem;border-bottom:1px solid #e2e8f0;text-align:left}} th{{background:#f1f5f9}}
.b{{display:inline-block;padding:.15rem .45rem;border-radius:6px;font-size:.75rem;font-weight:600}}
.b-pass{{background:#dcfce7;color:#166534}} .b-fail{{background:#fee2e2;color:#991b1b}}
.b-skipped,.b-none{{background:#f1f5f9;color:#64748b}}
details{{background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:.6rem .9rem;margin:.5rem 0}}
summary{{cursor:pointer}} .err{{color:#991b1b}}
</style></head><body>
<h1>Task Factory Validation Report: <code>{esc(repo_name)}</code></h1>
<p class="muted">Offline static report generated by Task Factory (Innodata AI Hackathon — Track 1).</p>
<div class="cards">{cards_html}</div>
<div class="grid">
  {bars("Shipped by Category", metrics["shipped_by_category"])}
  {bars("Shipped by Strategy", metrics["shipped_by_strategy"])}
  {bars("Shipped by Difficulty", metrics["shipped_by_difficulty"])}
  {bars("Rejected at Gate", metrics["rejected_at_gate"])}
</div>
{agent_section}
<h2>Task Gate Matrix</h2>
<table><thead><tr><th>Task</th><th>Category</th><th>Strategy</th><th>Difficulty</th>{head_gates}<th>Status</th></tr></thead>
<tbody>{''.join(rows_html)}</tbody></table>
<h2>Per-Task Evidence</h2>
{''.join(details_html)}
</body></html>
"""


def build_report(run_dir: Path, repo_name: str) -> dict:
    evs = load_evidence(run_dir / "evidence")
    metrics = compute_metrics(evs, run_dir)
    report_dir = run_dir / "report"
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    div = (metrics.get("diversity") or {}).get("mean_instruction_distance")
    lines = [
        f"# Task Factory report: `{repo_name}`", "",
        f"**Candidates:** {metrics['candidates']} | **Shipped:** {metrics['shipped']} | "
        f"**Rejected:** {metrics['rejected']} | **Yield:** {metrics['yield']:.0%} | "
        f"**Harbor Verified:** {metrics['harbor_verified']}/{metrics['shipped']}", "",
        f"Mean mutation kill rate (shipped): {metrics['mutation_kill_rate_mean']} | "
        f"Mean instruction diversity distance: {div} | "
        f"Est. cost: ${metrics['total_cost_usd']:.4f} ({metrics['total_tokens']:,} tokens)", "",
        "## Gate results", "",
        "| Task | Category | Strategy | " + " | ".join(g.split("_")[0] for g in GATES) + " | Shipped |",
        "|---|---|---|" + "---|" * len(GATES) + "---|",
    ]
    for e in evs:
        by = {g.gate: g for g in e.gates}
        cells = [ICON[by[g].status] if g in by else "-" for g in GATES]
        lines.append(f"| {e.task_id} | {e.category.value} | {e.strategy.value} | " + " | ".join(cells)
                     + f" | {'YES' if e.shipped else 'no'} |")

    agent_eval = metrics.get("agent_eval") or {}
    if agent_eval.get("by_model"):
        lines += [
            "", "## G6 Coding Agent Evaluation (Harbor 0.25)", "",
            "| Agent / Model | Evaluated | Solved (1.0) | Partial | Failed (0.0) | Pass@1 | Mean Reward | By Difficulty |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for label, s in agent_eval["by_model"].items():
            diff_str = ", ".join(
                f"{d}: {v['solved']}/{v['evaluated']}" for d, v in (s.get("by_difficulty") or {}).items()
            )
            mr = f"{s['mean_reward']:.3f}" if s.get("mean_reward") is not None else "-"
            lines.append(
                f"| {label} | {s['evaluated']} | {s['solved']} | {s['partial']} | "
                f"{s['failed']} | {s['pass_at_1']:.0%} | {mr} | {diff_str} |"
            )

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
    (report_dir / "index.html").write_text(_render_html(repo_name, metrics, evs), encoding="utf-8")
    return metrics
