"""Command line interface: `taskfactory <command>` (or `python -m pipeline.cli <command>`)."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import load_repo_config, load_run_config


def _load_env(path: str = ".env") -> None:
    """Minimal .env loader (KEY=VALUE lines). Real environment variables win, EXCEPT our own TASKFACTORY_*
    keys: the project .env is the source of truth for those."""
    import os

    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = (s.strip() for s in line.split("=", 1))
            v = v.strip('"').strip("'")
            if k.startswith("TASKFACTORY_"):
                os.environ[k] = v
            else:
                os.environ.setdefault(k, v)


def _make_client(kind: str, cfg, run_name: str):
    import yaml

    from .config import load_models
    from .llm.client import make_client
    from .llm.gateway import CostTracker

    prices = {}
    if Path("configs/pricing.yaml").exists():
        prices = yaml.safe_load(Path("configs/pricing.yaml").read_text(encoding="utf-8")) or {}
    tracker = CostTracker(Path(cfg.work_dir) / f"llm_calls_{run_name}.jsonl", cfg.budget_usd, cfg.max_tokens)
    return make_client(kind, load_models(), tracker, prices)


def cmd_run(args) -> int:
    from .run import run_pipeline

    _load_env()
    cfg = load_run_config(args.config)
    if args.executor:
        cfg.executor = args.executor
    if args.tasks:
        cfg.num_tasks = args.tasks
    if args.budget is not None:
        cfg.budget_usd = args.budget
    if args.harbor:
        cfg.require_harbor = True
    repo_cfg = load_repo_config(args.repo)
    client = _make_client(args.llm, cfg, repo_cfg.name) if args.llm and not args.drafts else None
    strategies = tuple(s.strip().upper() for s in args.strategies.split(","))
    metrics = run_pipeline(cfg, repo_cfg, Path(args.drafts) if args.drafts else None, client, strategies)
    print(json.dumps(metrics, indent=2))
    return 0


def cmd_llm_check(args) -> int:
    """One tiny model call to confirm credentials and model ids work (costs a fraction of a cent)."""
    _load_env()
    cfg = load_run_config(args.config)
    client = _make_client(args.llm, cfg, "llm_check")
    out = client.complete_json(args.alias, "You are a health check. Reply with JSON only.",
                               'Return {"ok": true, "model": "<your model name>"}', stage="llm_check")
    print(json.dumps({"alias": args.alias, "model": client.model_for(args.alias),
                      "project": getattr(client, "project", None), "location": getattr(client, "location", None),
                      "reply": out,
                      "tokens": client.tracker.tokens, "est_cost_usd": round(client.tracker.spent_usd, 6)}, indent=2))
    return 0


def cmd_smoke(args) -> int:
    from .run import run_pipeline

    metrics = run_pipeline(load_run_config("configs/smoke.yaml"), load_repo_config("configs/repos/sample_repo.yaml"),
                           Path("tests/fixtures/sample_drafts"))
    expected = {"shipped": 2, "rejected": 1}
    ok = all(metrics[k] == v for k, v in expected.items())
    print(json.dumps(metrics, indent=2))
    print("SMOKE OK" if ok else f"SMOKE UNEXPECTED RESULT (expected {expected})")
    return 0 if ok else 1


def cmd_analyze(args) -> int:
    from .analysis import analyze_repo

    repo_cfg = load_repo_config(args.repo)
    profile = analyze_repo(Path(repo_cfg.path or "."))
    print(json.dumps(profile["totals"], indent=2))
    return 0


def cmd_report(args) -> int:
    from .reporting import build_report

    run_dir = Path(args.output) / args.name
    print(json.dumps(build_report(run_dir, args.name), indent=2))
    return 0


def cmd_evaluate(args) -> int:
    from .evaluation.agent_runner import record_g6_results, run_agent
    from .reporting import build_report

    _load_env()
    run_dir = Path(args.output) / args.name
    tasks_dir = run_dir / "tasks"
    out_dir = run_dir / "agent_runs"
    out_dir.mkdir(parents=True, exist_ok=True)
    task_dirs = sorted(p for p in tasks_dir.iterdir() if p.is_dir())
    if args.task:
        want = set(args.task)
        task_dirs = [p for p in task_dirs if p.name in want]
    task_dirs = task_dirs[: args.limit]
    results = []
    for task_dir in task_dirs:
        res = run_agent(
            task_dir,
            args.agent,
            args.model,
            out_dir,
            timeout_s=args.timeout,
            extra_args=args.extra_arg,
        )
        results.append(res)
        print(json.dumps(
            {k: res[k] for k in ("task", "agent", "model", "reward", "returncode", "timed_out", "duration_s")},
            indent=2,
        ), flush=True)
    if results and args.agent not in ("nop", "oracle"):
        updated = record_g6_results(run_dir, results)
        metrics = build_report(run_dir, args.name)
        print(json.dumps({"updated_evidence": updated, "agent_eval": metrics.get("agent_eval")}, indent=2), flush=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="taskfactory", description="Generate validated Harbor coding tasks.")
    sub = p.add_subparsers(dest="command", required=True)

    r = sub.add_parser("run", help="run the pipeline on a repository")
    r.add_argument("--config", default="configs/default.yaml")
    r.add_argument("--repo", required=True, help="repo config yaml, e.g. configs/repos/official_repo.yaml")
    r.add_argument("--drafts", help="folder of prepared drafts to validate (skips LLM generation)")
    r.add_argument("--executor", choices=["local", "docker"])
    r.add_argument("--llm", choices=["vertex", "litellm"], help="AI generation backend (omit with --drafts)")
    r.add_argument("--strategies", default="S2,S3", help="comma list of S1..S4 (official Track 1 uses S2,S3)")
    r.add_argument("--tasks", type=int, help="target number of shipped tasks (overrides config)")
    r.add_argument("--budget", type=float, help="LLM budget in USD (overrides config)")
    r.add_argument("--harbor", action="store_true", help="require Harbor 0.25.x nop=0.0 and oracle=1.0 verification")
    r.set_defaults(func=cmd_run)

    lc = sub.add_parser("llm-check", help="one tiny model call to verify credentials and model ids")
    lc.add_argument("--llm", choices=["vertex", "litellm"], default="vertex")
    lc.add_argument("--alias", default="cheap_dev")
    lc.add_argument("--config", default="configs/default.yaml")
    lc.set_defaults(func=cmd_llm_check)

    s = sub.add_parser("smoke", help="deterministic end-to-end check on the bundled fixture repo")
    s.set_defaults(func=cmd_smoke)

    a = sub.add_parser("analyze", help="print repo profile totals")
    a.add_argument("--repo", required=True)
    a.set_defaults(func=cmd_analyze)

    rep = sub.add_parser("report", help="rebuild the report from evidence files")
    rep.add_argument("--name", required=True, help="repo name (output/<name>)")
    rep.add_argument("--output", default="output")
    rep.set_defaults(func=cmd_report)

    e = sub.add_parser("evaluate", help="run an AI agent on shipped tasks via Harbor (gate G6)")
    e.add_argument("--name", required=True)
    e.add_argument("--agent", default="terminus-2")
    e.add_argument("--model")
    e.add_argument("--task", action="append", help="specific task_id to evaluate (repeatable)")
    e.add_argument("--limit", type=int, default=10)
    e.add_argument("--timeout", type=int, default=600)
    e.add_argument("--extra-arg", action="append", help="extra CLI arg forwarded to `harbor run` (repeatable)")
    e.add_argument("--output", default="output")
    e.set_defaults(func=cmd_evaluate)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
