"""C-10: write validated tasks as Harbor task folders.

Layout written (adjust templates only if the official spec differs):
    <task_id>/task.toml, instruction.md, environment/Dockerfile + repo/, solution/solve.sh + files/ + patch.diff,
    tests/test.sh + feature/, metadata.json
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
                 starting: dict[str, str], out_root: Path) -> Path:
    c = draft.candidate
    dest = out_root / c.task_id
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)

    (dest / "task.toml").write_text(_render(
        "task.toml.j2", difficulty=c.difficulty.value, category=c.category.value, strategy=c.strategy.value,
        tags=[c.category.value, c.strategy.value, repo_cfg.language], repo=repo_cfg.name,
        base_commit=evidence.base_commit or "n/a", verifier_timeout=600.0, agent_timeout=1800.0,
    ), encoding="utf-8")
    (dest / "instruction.md").write_text(draft.instruction, encoding="utf-8")

    env = dest / "environment"
    shutil.copytree(starting_dir, env / "repo", ignore=IGNORE)
    (env / "Dockerfile").write_text(_render(
        "Dockerfile.j2", task_id=c.task_id, repo=repo_cfg.name, base_commit=evidence.base_commit or "n/a",
        python_version=repo_cfg.python_version, install_command=repo_cfg.install_command,
    ), encoding="utf-8")

    sol = dest / "solution"
    write_files(sol / "files", draft.solution_files)
    (sol / "patch.diff").write_text(unified_diff(starting, draft.solution_files), encoding="utf-8")
    _write_exec(sol / "solve.sh", _render("solve.sh.j2", task_id=c.task_id))

    tests = dest / "tests"
    write_files(tests / "feature", draft.feature_test_files)
    selectors = " ".join([*repo_cfg.regression_tests, *draft.feature_test_files])
    _write_exec(tests / "test.sh", _render("test.sh.j2", task_id=c.task_id, selectors=selectors))

    meta = {
        "task_id": c.task_id, "title": c.title, "strategy": c.strategy.value, "category": c.category.value,
        "difficulty": c.difficulty.value, "rules": c.rules, "repo": repo_cfg.name,
        "base_commit": evidence.base_commit, "diff_stats": evidence.diff_stats,
        "gates": {g.gate: g.status.value for g in evidence.gates},
        "generator": "task-factory 0.1.0",
    }
    (dest / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return dest


def package_rejected(draft: TaskDraft, evidence: Evidence, out_root: Path) -> Path:
    """Keep rejected candidates (instruction + reasons) for transparency in the report."""
    dest = out_root / draft.candidate.task_id
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    (dest / "instruction.md").write_text(draft.instruction, encoding="utf-8")
    (dest / "reasons.json").write_text(json.dumps({"task_id": evidence.task_id, "reasons": evidence.reasons},
                                                  indent=2), encoding="utf-8")
    write_files(dest / "draft" / "solution", draft.solution_files)
    write_files(dest / "draft" / "feature_tests", draft.feature_test_files)
    return dest
