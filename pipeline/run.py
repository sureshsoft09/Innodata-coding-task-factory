"""C-12: end-to-end run for one repository.

ingest -> baseline -> analyse -> plan -> generate -> validate (+ repair loop) -> package -> Harbor nop/oracle -> report

Drafts come from either
  * a folder of prepared drafts (`--drafts`, no model needed), or
  * AI generation (`--llm vertex|litellm`): plan candidates (S2/S3 official strategies) -> safety screen ->
    generate draft -> gates G0-G5 -> repair failed gates (max N iterations) -> package -> Harbor G5b -> ship or reject.
Generated output is never trusted: every draft passes through the same deterministic gates.
"""
from __future__ import annotations

import json
import shutil
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .adapters import get_adapter
from .analysis import analyze_repo
from .evaluation.agent_runner import harbor_available, verify_task_with_harbor
from .generation import build_starting_state, load_drafts
from .generation.context import repo_context
from .generation.llm_generator import generate_draft, generate_partials, generate_s1_draft, save_draft
from .generation.repair import repair_draft
from .ingestion import prepare_repo, run_baseline
from .ingestion.repo import build_image
from .llm.client import BudgetExceeded, LLMClient
from .models import Candidate, Evidence, GateResult, GateStatus, RepoConfig, RunConfig, Strategy, TaskDraft
from .packaging import package_rejected, package_task
from .planning import plan_candidates
from .reporting import build_report
from .utils.executor import make_executor
from .utils.logging import get_logger
from .utils.workspace import diff_stats, read_tree
from .validation import Validator
from .validation.reviewer import make_reviewer

log = get_logger()


def _generate_one(c: Candidate, repo_dir: Path, client: LLMClient) -> TaskDraft:
    if c.strategy == Strategy.FEATURE_REMOVAL:
        return generate_s1_draft(c, repo_dir, client)
    return generate_draft(c, repo_dir, client)


def run_pipeline(cfg: RunConfig, repo_cfg: RepoConfig, drafts_dir: Path | None = None,
                 client: LLMClient | None = None, strategies: tuple[str, ...] = ("S2", "S3")) -> dict:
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
    log.info("Baseline: %d passing (%d nodes), %d failing, %d flaky", len(baseline.stable_passing),
             len(baseline.stable_passing_nodes), len(baseline.stable_failing), len(baseline.flaky))

    # 3. analysis
    profile = analyze_repo(repo_dir, run_dir / "repo_profile.json")
    log.info("Profile: %s", profile["totals"])

    # 4. plan / load drafts
    prepared_drafts: list[TaskDraft] | None = None
    planned_cands: list[Candidate] = []
    if drafts_dir is not None:
        prepared_drafts = load_drafts(drafts_dir, repo_dir)
        log.info("Validating %d prepared drafts from %s", len(prepared_drafts), drafts_dir)
    elif client is not None:
        if repo_cfg.url and any(s in ("S1", "S4") for s in strategies):
            log.warning("S1/S4 strategies violate Track 1 unmodified-commit rules; prefer S2,S3 for official runs.")
        cands, stats = plan_candidates(profile, cfg, client, repo_context(repo_dir, budget_chars=45_000), strategies)
        (run_dir / "planning.json").write_text(json.dumps(
            {**stats, "candidates": [c.model_dump(mode="json") for c in cands]}, indent=2), encoding="utf-8")
        log.info("Planned %d candidates (%d proposed, %d unsafe, %d duplicates)", len(cands), stats["proposed"],
                 len(stats["unsafe_rejected"]), len(stats["duplicates_rejected"]))
        planned_cands = cands
    else:
        raise ValueError("Provide --drafts <folder> or --llm <backend> (vertex | litellm).")

    # 5-6. validate (+ repair) + package (+ Harbor G5b verification)
    reviewer = make_reviewer(client) if client is not None else None
    validator = Validator(cfg, repo_cfg, adapter, executor, baseline, work_dir, reviewer=reviewer)
    harbor_lock = threading.Lock()
    state_lock = threading.Lock()
    shipped_count = 0
    budget_hit = False
    gen_errors: dict[str, tuple[Candidate, str]] = {}

    def _run_candidate(item: TaskDraft | Candidate) -> int:
        nonlocal budget_hit
        with state_lock:
            if shipped_count >= cfg.num_tasks or budget_hit:
                return 0
        if isinstance(item, Candidate):
            try:
                draft = _generate_one(item, repo_dir, client)  # type: ignore[arg-type]
            except BudgetExceeded as exc:
                with state_lock:
                    budget_hit = True
                log.warning("Stopping: %s", exc)
                return 0
            except Exception as exc:
                msg = f"generation failed: {type(exc).__name__}: {exc}"[:500]
                with state_lock:
                    gen_errors[item.task_id] = (item, msg)
                log.warning("  generation failed for %s: %s", item.task_id, msg)
                return 0
        else:
            draft = item
        try:
            return _process(draft, cfg, repo_cfg, repo_dir, commit, validator, client, run_dir, work_dir,
                            baseline.flaky, harbor_lock)
        except BudgetExceeded as exc:
            with state_lock:
                budget_hit = True
            log.warning("Stopping: %s", exc)
            return 0

    items: list[TaskDraft | Candidate] = list(prepared_drafts) if prepared_drafts is not None else list(planned_cands)
    workers = max(1, cfg.max_parallel) if client is not None else 1
    if workers == 1:
        for item in items:
            if shipped_count >= cfg.num_tasks or budget_hit:
                break
            shipped_count += _run_candidate(item)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            idx = 0
            inflight = {}
            while (idx < len(items) or inflight) and not budget_hit:
                while idx < len(items) and len(inflight) < workers and shipped_count < cfg.num_tasks and not budget_hit:
                    fut = pool.submit(_run_candidate, items[idx])
                    inflight[fut] = items[idx]
                    idx += 1
                if not inflight:
                    break
                for fut in as_completed(list(inflight)):
                    inflight.pop(fut, None)
                    res = fut.result()
                    with state_lock:
                        shipped_count += res
                    break
                if shipped_count >= cfg.num_tasks:
                    break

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
             validator: Validator, client: LLMClient | None, run_dir: Path, work_dir: Path,
             flaky_tests: list[str], harbor_lock: threading.Lock) -> int:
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
            draft, action = repair_draft(draft, gates, client, starting=starting)
            repairs += 1
            history.append({"iteration": repairs, "failed_gates": failed, "action": action})
            log.info("  repair %d: failed %s -> %s", repairs, failed, action)
            if action == "reject":
                break
            if action == "solution" and c.strategy != Strategy.FEATURE_REMOVAL:
                # Refresh partial solutions whenever solution changes so G4 tests the updated reference
                try:
                    draft.partial_solutions = generate_partials(c, draft.solution_files, starting, client)
                except BudgetExceeded:
                    raise
                except Exception as exc:
                    log.warning("  partial refresh failed for %s: %s", c.task_id, exc)
            gates, shipped, reasons = validator.validate(draft, starting_dir)

        usage = client.tracker.per_task.get(c.task_id, {}) if client is not None else {}
        ev = Evidence(
            task_id=c.task_id, repo=repo_cfg.name, base_commit=commit, title=c.title, strategy=c.strategy,
            category=c.category, difficulty=c.difficulty, rules=len(c.rules), gates=gates, shipped=shipped,
            reasons=reasons, diff_stats=diff_stats(starting, draft.solution_files), repair_iterations=repairs,
            cost_usd=round(usage.get("cost_usd", 0.0), 5), tokens=int(usage.get("tokens", 0)),
            duration_s=round(time.monotonic() - t0, 2),
        )

        # Package & optionally run official Harbor 0.25.x nop=0.0 / oracle=1.0 gate (G5b)
        if shipped:
            task_dir = package_task(draft, ev, repo_cfg, starting_dir, starting, run_dir / "tasks", flaky_tests)
            run_harbor = cfg.require_harbor or (cfg.executor == "docker" and harbor_available())
            if run_harbor:
                with harbor_lock:
                    hb_gate = verify_task_with_harbor(task_dir, run_dir / "harbor_checks", cfg.harbor_timeout_s)
                ev.gates.insert(-1, hb_gate)  # right before G6_agents
                if hb_gate.status == GateStatus.FAIL or (cfg.require_harbor and hb_gate.status != GateStatus.PASS):
                    ev.shipped = False
                    ev.reasons.append(f"G5b_harbor: {hb_gate.summary}")
                    shutil.rmtree(task_dir, ignore_errors=True)
                    package_rejected(draft, ev, run_dir / "rejected")
                    log.info("  REJECTED (Harbor) %s: %s", c.task_id, hb_gate.summary)
                else:
                    # Update metadata.json with G5b_harbor result
                    meta_path = task_dir / "metadata.json"
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                    meta["gates"] = {g.gate: g.status.value for g in ev.gates}
                    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
                    log.info("  SHIPPED (Harbor verified) %s", c.task_id)
            else:
                ev.gates.insert(-1, GateResult(gate="G5b_harbor", status=GateStatus.SKIPPED,
                                               summary="local mode or harbor not enabled"))
                log.info("  SHIPPED %s", c.task_id)
        else:
            ev.gates.insert(-1, GateResult(gate="G5b_harbor", status=GateStatus.SKIPPED,
                                           summary="not run: an earlier gate failed"))
            package_rejected(draft, ev, run_dir / "rejected")
            log.info("  REJECTED %s: %s", c.task_id, "; ".join(ev.reasons))

        ev.duration_s = round(time.monotonic() - t0, 2)
        (run_dir / "evidence" / f"{c.task_id}.json").write_text(ev.model_dump_json(indent=2), encoding="utf-8")
        if client is not None:
            d = save_draft(draft, run_dir / "drafts")
            (d / "repair_history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
        return 1 if ev.shipped else 0
    finally:
        shutil.rmtree(starting_dir, ignore_errors=True)
