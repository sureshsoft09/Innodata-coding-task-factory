"""C-04..C-06: AI generation of a task draft from a candidate.

Steps (one model call each, all JSON):
  1. spec_writer  -> instruction.md
  2. coder        -> reference solution files
  3. test_writer  -> hidden feature tests
  4. coder        -> partial solutions (each drops ONE rule) for gate G4
The draft is written to disk in the draft_loader layout, so it is validated by exactly the same gates as
hand-written drafts. Nothing generated here is trusted until it passes validation.
"""
from __future__ import annotations

import json
from pathlib import Path

from ..llm.client import LLMClient
from ..models import Candidate, TaskDraft
from ..utils.workspace import write_files
from .context import repo_context

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"


def prompt(name: str) -> str:
    return (PROMPTS / f"{name}.md").read_text(encoding="utf-8")


def _clean_files(files: object, *, tests: bool) -> dict[str, str]:
    """Keep only safe, repo-relative text files of the right kind."""
    if not isinstance(files, dict):
        return {}
    out: dict[str, str] = {}
    for rel, content in files.items():
        rel = str(rel).replace("\\", "/")
        if rel.startswith("/") or ":" in rel or ".." in rel.split("/") or not isinstance(content, str):
            continue  # absolute, drive-letter or parent-escaping paths are never allowed
        while rel.startswith("./"):
            rel = rel[2:]
        if not rel:
            continue
        is_test = rel.startswith("tests/") or rel.rsplit("/", 1)[-1].startswith("test_")
        if is_test == tests:
            out[rel] = content if content.endswith("\n") else content + "\n"
    return out


def _cand_text(c: Candidate) -> str:
    return json.dumps(c.model_dump(mode="json"), indent=2)


def generate_draft(candidate: Candidate, repo_dir: Path, client: LLMClient, max_partials: int = 3) -> TaskDraft:
    ctx = repo_context(repo_dir, candidate.target_files)
    tid = candidate.task_id

    spec = client.complete_json(
        "spec_writer", prompt("spec_writer"),
        f"Candidate task:\n{_cand_text(candidate)}\n\n{ctx}\n\nReturn JSON: {{\"instruction\": \"<markdown>\"}}",
        task_id=tid, stage="spec_writer")
    instruction = str(spec.get("instruction", "")).strip() + "\n"

    sol = client.complete_json(
        "coder", prompt("solution_builder"),
        f"Task instruction:\n{instruction}\n\nRules:\n{_cand_text(candidate)}\n\n{ctx}\n\n"
        "Return JSON: {\"files\": {\"<repo path>\": \"<FULL new file content>\"}, \"notes\": \"...\"}. "
        "Source files only - no tests.",
        task_id=tid, stage="solution_builder")
    solution = _clean_files(sol.get("files"), tests=False)

    tst = client.complete_json(
        "test_writer", prompt("test_writer"),
        f"Task instruction:\n{instruction}\n\nReference solution (hidden from the agent):\n"
        + "\n".join(f"=== FILE: {k} ===\n{v}" for k, v in solution.items())
        + f"\n\n{ctx}\n\nReturn JSON: {{\"files\": {{\"tests/test_<name>.py\": \"<content>\"}}}}",
        task_id=tid, stage="test_writer")
    tests = _clean_files(tst.get("files"), tests=True)

    partials: dict[str, dict[str, str]] = {}
    if max_partials and len(candidate.rules) > 1:
        par = client.complete_json(
            "coder", prompt("partial_writer"),
            f"Rules:\n{json.dumps(candidate.rules[:max_partials], indent=2)}\n\nReference solution:\n"
            + "\n".join(f"=== FILE: {k} ===\n{v}" for k, v in solution.items())
            + "\n\nReturn JSON: {\"partials\": {\"<short_name>\": {\"<repo path>\": \"<FULL file content>\"}}}",
            task_id=tid, stage="partial_writer")
        for name, files in (par.get("partials") or {}).items():
            cleaned = {k: v for k, v in _clean_files(files, tests=False).items() if k in solution}
            if cleaned:
                partials[str(name)[:40]] = cleaned

    return TaskDraft(candidate=candidate, instruction=instruction, solution_files=solution,
                     feature_test_files=tests, removed_files=list(candidate.remove_from_repo),
                     partial_solutions=partials)


def generate_s1_draft(candidate: Candidate, repo_dir: Path, client: LLMClient) -> TaskDraft:
    """S1 feature removal: solution and tests are the ORIGINAL code; only the instruction is generated."""
    solution: dict[str, str] = {}
    tests: dict[str, str] = {}
    for rel in candidate.remove_from_repo:
        content = (repo_dir / rel).read_text(encoding="utf-8")
        is_test = rel.startswith("tests/") or rel.rsplit("/", 1)[-1].startswith("test_")
        (tests if is_test else solution)[rel] = content
    ctx = repo_context(repo_dir, [], budget_chars=30_000)
    spec = client.complete_json(
        "spec_writer", prompt("spec_writer"),
        "This module will be REMOVED from the repository and the agent must rebuild it. Describe the required "
        "behaviour precisely enough that its tests can pass, without copying the code.\n\n"
        + "\n".join(f"=== REMOVED FILE: {k} ===\n{v}" for k, v in {**solution, **tests}.items())
        + f"\n\n{ctx}\n\nReturn JSON: {{\"instruction\": \"<markdown>\"}}",
        task_id=candidate.task_id, stage="spec_writer")
    return TaskDraft(candidate=candidate, instruction=str(spec.get("instruction", "")).strip() + "\n",
                     solution_files=solution, feature_test_files=tests,
                     removed_files=list(candidate.remove_from_repo))


def save_draft(draft: TaskDraft, root: Path) -> Path:
    """Write a draft in the draft_loader layout (for inspection, reruns and the manual-intervention log)."""
    d = root / draft.candidate.task_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "candidate.json").write_text(draft.candidate.model_dump_json(indent=2), encoding="utf-8")
    (d / "instruction.md").write_text(draft.instruction, encoding="utf-8")
    write_files(d / "solution", draft.solution_files)
    write_files(d / "feature_tests", draft.feature_test_files)
    for name, files in draft.partial_solutions.items():
        write_files(d / "partial_solutions" / name, files)
    return d
