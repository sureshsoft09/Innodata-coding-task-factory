"""C-12: end-to-end run for one repository.

ingest -> baseline -> analyse -> drafts -> validate (+ repair loop) -> package -> report

Drafts come from either
  * a folder of prepared drafts (`--drafts`, no model needed), or
  * AI generation (`--llm vertex|litellm`): plan candidates (S1-S4) -> safety screen -> generate draft ->
    gates -> repair failed gates (max N iterations) -> ship or reject.
Generated output is never trusted: every draft passes through the same deterministic gates.
"""
from __future__ import annotations

import json
import shutil
import time
from collections.abc import Iterator
from pathlib import Path

from .adapters import get_adapter
from .analysis import analyze_repo
from .generation import build_starting_state, load_drafts
from .generation.context import repo_context
from .generation.llm_generator import generate_draft, generate_s1_draft, save_draft
from .generation.repair import repair_draft
from .ingestion import prepare_repo, run_baseline
from .ingestion.repo import build_image
from .llm.client import BudgetExceeded, LLMClient
from .models import Candidate, Evidence, GateStatus, RepoConfig, RunConfig, Strategy, TaskDraft
from .packaging import package_rejected, package_task
from .planning import plan_candidates
from .reporting import build_report
from .utils.executor import make_executor
from .utils.logging import get_logger
from .utils.workspace import diff_stats, read_tree
from .validation import Validator
from .validation.reviewer import make_reviewer

log = get_logger()


def _ai_drafts(cands: list[Candidate], repo_dir: Path, client: LLMClient,
               errors: dict[str, tuple[Candidate, str]]) -> Iterator[TaskDraft]:
    for c in cands:
        try:
            if c.strategy == Strategy.FEATURE_REMOVAL:
                yield generate_s1_draft(c, repo_dir, client)
            else:
                yield generate_draft(c, repo_dir, client)
        except BudgetExceeded:
            raise
        except Exception as exc:  # model/parse failure -> record and move on
            msg = f"generation failed: {type(exc).__name__}: {exc}"[:500]
            errors[c.task_id] = (c, msg)
            log.warning("  generation failed for %s: %s", c.task_id, msg)


def run_pipeline(cfg: RunConfig, repo_cfg: RepoConfig, drafts_dir: Path | None = None,
                 client: LLMClient | None = None, strategies: tuple[str, ...] = ("S1", "S2", "S3", "S4")) -> dict:
    work_dir = Path(cfg.work_dir).resolve()
    run_dir = Path(cfg.output_dir).resolve() / repo_cfg.name
    if run_dir.exists():
        shutil.rmtree(run_dir)  # generated output for this repo only
    for sub in ("tasks", "rejected", "evidence", "drafts"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)

    # 1. ingestion + environment
    repo_dir, commit = prepare_repo(repo_cfg, work_dir)
    image = build_image(repo_cfg, repo_dir) if cfg.executor == "docker" else None
    executor = make_executor(cfg.executor, image)
    if cfg.executor == "local":
        log.warning("LOCAL executor: running repo code on the host. Use only with trusted fixture repos.")
    adapter = get_adapter(repo_cfg.test_framework)

    # 2. baseline
    log.info("Running baseline tests x%d", cfg.baseline_runs)
    baseline = run_baseline(adapter, executor, repo_dir, repo_cfg.regression_tests, cfg.baseline_runs,
                            cfg.test_timeout_s)
    baseline.save(run_dir / "baseline.json")
    log.info("Baseline: %d passing, %d failing, %d flaky", len(baseline.stable_passing),
             len(baseline.stable_failing), len(baseline.flaky))

    # 3. analysis
    profile = analyze_repo(repo_dir, run_dir / "repo_profile.json")
    log.info("Profile: %s", profile["totals"])

    # 4. drafts
    gen_errors: dict[str, tuple[Candidate, str]] = {}
    if drafts_dir is not None:
        drafts: Iterator[TaskDraft] = iter(load_drafts(drafts_dir, repo_dir))
        log.info("Validating prepared drafts from %s", drafts_dir)
    elif client is not None:
        cands, stats = plan_candidates(profile, cfg, client, repo_context(repo_dir, budget_chars=30_000), strategies)
        (run_dir / "planning.json").write_text(json.dumps(
            {**stats, "candidates": [c.model_dump(mode="json") for c in cands]}, indent=2), encoding="utf-8")
        log.info("Planned %d candidates (%d proposed, %d unsafe, %d duplicates)", len(cands), stats["proposed"],
                 len(stats["unsafe_rejected"]), len(stats["duplicates_rejected"]))
        drafts = _ai_drafts(cands, repo_dir, client, gen_errors)
    else:
        raise ValueError("Provide --drafts <folder> or --llm <backend> (vertex | litellm).")

    # 5-6. validate (+ repair) + package
    reviewer = make_reviewer(client) if client is not None else None
    validator = Validator(cfg, repo_cfg, adapter, executor, baseline, work_dir, reviewer=reviewer)
    shipped_count = 0
    budget_hit = False
    try:
        for draft in drafts:
            if shipped_count >= cfg.num_tasks:
                break
            shipped_count += _process(draft, cfg, repo_cfg, repo_dir, commit, validator, client, run_dir, work_dir)
    except BudgetExceeded as exc:
        budget_hit = True
        log.warning("Stopping: %s", exc)

    for task_id, (c, err) in gen_errors.items():  # keep failed generations visible in the report
        usage = client.tracker.per_task.get(task_id, {}) if client is not None else {}
        (run_dir / "evidence" / f"{task_id}.json").write_text(Evidence(
            task_id=task_id, repo=repo_cfg.name, base_commit=commit, title=c.title, strategy=c.strategy,
            category=c.category, difficulty=c.difficulty, rules=len(c.rules), gates=[], shipped=False,
            reasons=[err], cost_usd=round(usage.get("cost_usd", 0.0), 5), tokens=int(usage.get("tokens", 0)),
        ).model_dump_json(indent=2), encoding="utf-8")

    # 8. report
    metrics = build_report(run_dir, repo_cfg.name)
    if client is not None:
        metrics["llm"] = {"total_cost_usd": round(client.tracker.spent_usd, 4), "tokens": client.tracker.tokens,
                          "budget_usd": cfg.budget_usd, "budget_exhausted": budget_hit}
        (run_dir / "report" / "llm_usage.json").write_text(json.dumps(metrics["llm"], indent=2), encoding="utf-8")
    log.info("Report: %s", run_dir / "report" / "REPORT.md")
    log.info("Metrics: %s", json.dumps({k: metrics[k] for k in ("candidates", "shipped", "rejected", "yield")}))
    return metrics


def _process(draft: TaskDraft, cfg: RunConfig, repo_cfg: RepoConfig, repo_dir: Path, commit: str | None,
             validator: Validator, client: LLMClient | None, run_dir: Path, work_dir: Path) -> int:
    c = draft.candidate
    t0 = time.monotonic()
    log.info("Validating %s (%s, %s)", c.task_id, c.strategy.value, c.category.value)
    starting_dir = build_starting_state(repo_dir, draft, work_dir)
    try:
        starting = read_tree(starting_dir)
        gates, shipped, reasons = validator.validate(draft, starting_dir)
        repairs, history = 0, []
        while not shipped and client is not None and repairs < cfg.max_repair_iterations:
            failed = [g.gate for g in gates if g.status == GateStatus.FAIL]
            draft, action = repair_draft(draft, gates, client)
            repairs += 1
            history.append({"iteration": repairs, "failed_gates": failed, "action": action})
            log.info("  repair %d: failed %s -> %s", repairs, failed, action)
            if action == "reject":
                break
            gates, shipped, reasons = validator.validate(draft, starting_dir)
        usage = client.tracker.per_task.get(c.task_id, {}) if client is not None else {}
        ev = Evidence(
            task_id=c.task_id, repo=repo_cfg.name, base_commit=commit, title=c.title, strategy=c.strategy,
            category=c.category, difficulty=c.difficulty, rules=len(c.rules), gates=gates, shipped=shipped,
            reasons=reasons, diff_stats=diff_stats(starting, draft.solution_files), repair_iterations=repairs,
            cost_usd=round(usage.get("cost_usd", 0.0), 5), tokens=int(usage.get("tokens", 0)),
            duration_s=round(time.monotonic() - t0, 2),
        )
        (run_dir / "evidence" / f"{c.task_id}.json").write_text(ev.model_dump_json(indent=2), encoding="utf-8")
        if client is not None:
            d = save_draft(draft, run_dir / "drafts")
            (d / "repair_history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
        if shipped:
            package_task(draft, ev, repo_cfg, starting_dir, starting, run_dir / "tasks")
            log.info("  SHIPPED %s", c.task_id)
            return 1
        package_rejected(draft, ev, run_dir / "rejected")
        log.info("  REJECTED %s: %s", c.task_id, "; ".join(reasons))
        return 0
    finally:
        shutil.rmtree(starting_dir, ignore_errors=True)
