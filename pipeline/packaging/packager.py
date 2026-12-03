"""C-10: write validated tasks as Harbor 0.25.x task folders.

Harbor 0.25.x layout written:
    <task_id>/
      task.toml                  # schema_version = "1.4", repo details, 40-char base_commit, license
      instruction.md             # complete requirement (only file visible to agent)
      environment/Dockerfile     # builds repo at recorded base_commit (or copies fixture repo/)
      solution/solve.sh          # applies patch.diff (oracle)
      solution/patch.diff        # git-applyable unified diff
      tests/test.sh              # runs verify.py -> /logs/verifier/reward.txt (fractional reward)
      tests/verify.py            # stdlib verifier enforcing regression=0.0, feature=share
      tests/fail_to_pass.json    # SWE-bench-style feature test node IDs
      tests/pass_to_pass.json    # SWE-bench-style regression + guard test node IDs
      tests/feature/<files>      # hidden feature tests
      metadata.json              # Task Factory extra provenance (strategy, rules, gates, cost)
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from ..models import Evidence, RepoConfig, TaskDraft
from ..utils.workspace import IGNORE, unified_diff, write_files

_ENV = Environment(loader=FileSystemLoader(Path(__file__).parent / "templates"),
                   undefined=StrictUndefined, keep_trailing_newline=True)


def _render(name: str, **ctx) -> str:
    return _ENV.get_template(name).render(**ctx)


def _write_exec(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    path.chmod(0o755)


def package_task(draft: TaskDraft, evidence: Evidence, repo_cfg: RepoConfig, starting_dir: Path,
                 starting: dict[str, str], out_root: Path, flaky_tests: list[str] | None = None) -> Path:
    c = draft.candidate
    dest = out_root / c.task_id
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)

    base_commit = evidence.base_commit or "n/a"
    use_git_clone = bool(repo_cfg.url and evidence.base_commit and not draft.removed_files)

    (dest / "task.toml").write_text(_render(
        "task.toml.j2",
        task_id=c.task_id,
        title=c.title,
        difficulty=c.difficulty.value,
        category=c.category.value,
        strategy=c.strategy.value,
        tags=[c.category.value, c.strategy.value, repo_cfg.language],
        repo=repo_cfg.name,
        repo_url=repo_cfg.url,
        base_commit=base_commit,
        license=repo_cfg.license,
        verifier_timeout=600.0,
        agent_timeout=1800.0,
    ), encoding="utf-8", newline="\n")
    (dest / "instruction.md").write_text(draft.instruction, encoding="utf-8", newline="\n")

    env = dest / "environment"
    env.mkdir(parents=True, exist_ok=True)
    if not use_git_clone:
        shutil.copytree(starting_dir, env / "repo", ignore=IGNORE)
    (env / "Dockerfile").write_text(_render(
        "Dockerfile.j2",
        task_id=c.task_id,
        repo=repo_cfg.name,
        repo_url=repo_cfg.url if use_git_clone else None,
        base_commit=base_commit,
        python_version=repo_cfg.python_version,
        install_command=repo_cfg.install_command,
    ), encoding="utf-8", newline="\n")

    sol = dest / "solution"
    sol.mkdir(parents=True, exist_ok=True)
    (sol / "patch.diff").write_text(unified_diff(starting, draft.solution_files), encoding="utf-8", newline="\n")
    if not use_git_clone:
        write_files(sol / "files", draft.solution_files)
    _write_exec(sol / "solve.sh", _render("solve.sh.j2", task_id=c.task_id))

    tests = dest / "tests"
    write_files(tests / "feature", draft.feature_test_files)

    g2 = next((g for g in evidence.gates if g.gate == "G2_reference"), None)
    fail_to_pass = list((g2.details.get("fail_to_pass") or []) if g2 else [])
    pass_to_pass = list((g2.details.get("pass_to_pass") or []) if g2 else [])
    (tests / "fail_to_pass.json").write_text(json.dumps(fail_to_pass, indent=2) + "\n", encoding="utf-8", newline="\n")
    (tests / "pass_to_pass.json").write_text(json.dumps(pass_to_pass, indent=2) + "\n", encoding="utf-8", newline="\n")

    _write_exec(tests / "verify.py", _render(
        "verify.py.j2",
        task_id=c.task_id,
        regression_selectors=list(repo_cfg.regression_tests),
        feature_test_files=sorted(draft.feature_test_files),
        flaky_tests=sorted(flaky_tests or []),
    ))
    _write_exec(tests / "test.sh", _render("test.sh.j2", task_id=c.task_id))

    meta = {
        "task_id": c.task_id,
        "title": c.title,
        "strategy": c.strategy.value,
        "category": c.category.value,
        "difficulty": c.difficulty.value,
        "rules": c.rules,
        "repo": repo_cfg.name,
        "repo_url": repo_cfg.url,
        "base_commit": evidence.base_commit,
        "license": repo_cfg.license,
        "fail_to_pass_count": len(fail_to_pass),
        "pass_to_pass_count": len(pass_to_pass),
        "diff_stats": evidence.diff_stats,
        "gates": {g.gate: g.status.value for g in evidence.gates},
        "generator": "task-factory 0.2.0",
    }
    (dest / "metadata.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8", newline="\n")
    return dest


def package_rejected(draft: TaskDraft, evidence: Evidence, out_root: Path) -> Path:
    """Keep rejected candidates (instruction + reasons) for transparency in the report."""
    dest = out_root / draft.candidate.task_id
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    (dest / "instruction.md").write_text(draft.instruction, encoding="utf-8", newline="\n")
    (dest / "reasons.json").write_text(json.dumps({"task_id": evidence.task_id, "reasons": evidence.reasons},
                                                  indent=2) + "\n", encoding="utf-8", newline="\n")
    write_files(dest / "draft" / "solution", draft.solution_files)
    write_files(dest / "draft" / "feature_tests", draft.feature_test_files)
    return dest
