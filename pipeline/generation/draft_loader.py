"""Load task drafts from disk.

Draft folder layout (same layout the LLM generators write to):

    <task_id>/
      candidate.json            # Candidate schema
      instruction.md
      solution/<repo paths>     # reference solution files (overlay on the starting state)
      feature_tests/<repo paths>
      partial_solutions/<name>/<repo paths>   # optional, used by gate G4

For S1 feature-removal candidates, `solution/` and `feature_tests/` may be omitted: they are filled from
the files listed in `candidate.remove_from_repo` (source files -> solution, test files -> feature tests).
"""
from __future__ import annotations

import json
from pathlib import Path

from ..models import Candidate, Strategy, TaskDraft
from ..utils.workspace import read_tree


def _is_test_path(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return rel.startswith("tests/") or name.startswith("test_")


def load_draft(draft_dir: Path, repo_dir: Path) -> TaskDraft:
    cand = Candidate(**json.loads((draft_dir / "candidate.json").read_text(encoding="utf-8")))
    instruction = (draft_dir / "instruction.md").read_text(encoding="utf-8")
    solution = read_tree(draft_dir / "solution") if (draft_dir / "solution").exists() else {}
    tests = read_tree(draft_dir / "feature_tests") if (draft_dir / "feature_tests").exists() else {}

    if cand.strategy == Strategy.FEATURE_REMOVAL:
        for rel in cand.remove_from_repo:
            src = repo_dir / rel
            if not src.exists():
                raise FileNotFoundError(f"{cand.task_id}: {rel} not found in repo for feature removal")
            content = src.read_text(encoding="utf-8")
            (tests if _is_test_path(rel) else solution).setdefault(rel, content)

    partials: dict[str, dict[str, str]] = {}
    pdir = draft_dir / "partial_solutions"
    if pdir.exists():
        for sub in sorted(p for p in pdir.iterdir() if p.is_dir()):
            partials[sub.name] = read_tree(sub)

    if not solution or not tests:
        raise ValueError(f"{cand.task_id}: draft needs solution files and feature tests")
    return TaskDraft(candidate=cand, instruction=instruction, solution_files=solution,
                     feature_test_files=tests, removed_files=list(cand.remove_from_repo),
                     partial_solutions=partials)


def load_drafts(drafts_root: Path, repo_dir: Path) -> list[TaskDraft]:
    dirs = sorted(p for p in drafts_root.iterdir() if (p / "candidate.json").exists())
    return [load_draft(d, repo_dir) for d in dirs]
