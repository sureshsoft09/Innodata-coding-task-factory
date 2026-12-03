"""C-04..C-06: AI generation of a task draft from a candidate.

Steps (one model call each, all JSON):
  1. spec_writer  -> instruction.md
  2. coder        -> reference solution files (full files for new/small files, OR search-and-replace edits for large files)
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
from ..utils.workspace import read_tree, write_files
from .context import repo_context

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"


def prompt(name: str) -> str:
    return (PROMPTS / f"{name}.md").read_text(encoding="utf-8")


def _sanitize_rel(rel: object, *, tests: bool) -> str | None:
    rel_s = str(rel).replace("\\", "/")
    if rel_s.startswith("/") or ":" in rel_s or ".." in rel_s.split("/"):
        return None  # absolute, drive-letter or parent-escaping paths are never allowed
    while rel_s.startswith("./"):
        rel_s = rel_s[2:]
    if not rel_s:
        return None
    is_test = rel_s.startswith("tests/") or rel_s.rsplit("/", 1)[-1].startswith("test_")
    return rel_s if is_test == tests else None


def _clean_files(files: object, *, tests: bool) -> dict[str, str]:
    """Keep only safe, repo-relative text files of the right kind."""
    if not isinstance(files, dict):
        return {}
    out: dict[str, str] = {}
    for rel, content in files.items():
        if not isinstance(content, str):
            continue
        clean = _sanitize_rel(rel, tests=tests)
        if clean is not None:
            out[clean] = content if content.endswith("\n") else content + "\n"
    return out


def _replace_snippet(content: str, old: str, new: str, rel: str) -> str:
    """Apply one exact search-and-replace edit; falls back to rstrip-normalized line match."""
    if not old:
        raise ValueError(f"empty 'old' snippet for edit in {rel}")
    hits = content.count(old)
    if hits == 1:
        return content.replace(old, new, 1)
    if hits > 1:
        raise ValueError(f"ambiguous edit in {rel}: snippet matched {hits} times")
    # Fallback: match line-by-line ignoring trailing spaces
    src_lines = content.splitlines(keepends=True)
    old_norm = [ln.rstrip() for ln in old.splitlines()]
    if not old_norm:
        raise ValueError(f"edit target not found in {rel}")
    src_norm = [ln.rstrip() for ln in src_lines]
    n = len(old_norm)
    matches = [i for i in range(len(src_norm) - n + 1) if src_norm[i:i + n] == old_norm]
    if len(matches) == 1:
        idx = matches[0]
        rep = new if (not new or new.endswith("\n")) else new + "\n"
        return "".join(src_lines[:idx]) + rep + "".join(src_lines[idx + n:])
    if len(matches) > 1:
        raise ValueError(f"ambiguous edit in {rel}: line-normalized snippet matched {len(matches)} times")
    raise ValueError(f"edit target not found in {rel}: {old[:80]!r}")


def apply_model_changes(payload: dict, base_files: dict[str, str], *, tests: bool) -> dict[str, str]:
    """Materialize a model JSON response supporting both `files` (full content) and `edits` (search/replace)."""
    out = _clean_files(payload.get("files"), tests=tests)
    edits = payload.get("edits")
    if isinstance(edits, list):
        for item in edits:
            if not isinstance(item, dict):
                continue
            raw_path = item.get("path") or item.get("file")
            old = item.get("old") if "old" in item else item.get("search")
            new = item.get("new") if "new" in item else item.get("replace")
            if raw_path is None or not isinstance(old, str) or not isinstance(new, str):
                continue
            rel = _sanitize_rel(raw_path, tests=tests)
            if rel is None:
                continue
            cur = out.get(rel) if rel in out else base_files.get(rel)
            if cur is None:
                raise ValueError(f"cannot apply edit to missing file: {rel}")
            updated = _replace_snippet(cur, old, new, rel)
            out[rel] = updated if updated.endswith("\n") else updated + "\n"
    return out


def _cand_text(c: Candidate) -> str:
    return json.dumps(c.model_dump(mode="json"), indent=2)


def _solution_summary(solution: dict[str, str], base_files: dict[str, str]) -> str:
    """Show full content for small solution files, or rich-context unified diffs for huge modified files."""
    from ..utils.workspace import unified_diff

    parts: list[str] = []
    for k, v in solution.items():
        if len(v) <= 25_000 or k not in base_files:
            parts.append(f"=== FILE: {k} ===\n{v}")
        else:
            diff = unified_diff({k: base_files[k]}, {k: v}, context=10)
            parts.append(f"=== DIFF FOR LARGE FILE: {k} ===\n{diff}")
    return "\n".join(parts)


def generate_partials(candidate: Candidate, solution: dict[str, str], base_files: dict[str, str],
                      client: LLMClient, max_partials: int = 3) -> dict[str, dict[str, str]]:
    """Generate deliberately incomplete solutions (each dropping ONE rule) for gate G4."""
    partials: dict[str, dict[str, str]] = {}
    if not max_partials or len(candidate.rules) <= 1 or not solution:
        return partials
    sol_view = _solution_summary(solution, base_files)
    par = client.complete_json(
        "coder", prompt("partial_writer"),
        f"Rules:\n{json.dumps(candidate.rules[:max_partials], indent=2)}\n\nReference solution:\n"
        + sol_view
        + "\n\nReturn JSON: {\"partials\": {\"<short_name>\": {\"files\": {\"<repo path>\": \"<FULL content>\"}, "
          "\"edits\": [{\"path\": \"<repo path>\", \"old\": \"...\", \"new\": \"...\"}]}}} "
          "(or shorthand {\"partials\": {\"<short_name>\": {\"<repo path>\": \"<FULL content>\"}}}). "
          "For large existing files (>100 lines), prefer `edits` against the reference solution.",
        task_id=candidate.task_id, stage="partial_writer")
    for name, spec in (par.get("partials") or {}).items():
        if not isinstance(spec, dict):
            continue
        try:
            if "files" in spec or "edits" in spec:
                cleaned = {k: v for k, v in apply_model_changes(spec, solution, tests=False).items() if k in solution}
            else:
                cleaned = {k: v for k, v in _clean_files(spec, tests=False).items() if k in solution}
        except ValueError:
            continue
        if cleaned:
            partials[str(name)[:40]] = cleaned
    return partials


def generate_draft(candidate: Candidate, repo_dir: Path, client: LLMClient, max_partials: int = 3) -> TaskDraft:
    base_files = read_tree(repo_dir)
    ctx = repo_context(repo_dir, candidate.target_files, budget_chars=180_000)
    tid = candidate.task_id

    spec = client.complete_json(
        "spec_writer", prompt("spec_writer"),
        f"Candidate task:\n{_cand_text(candidate)}\n\n{ctx}\n\nReturn JSON: {{\"instruction\": \"<markdown>\"}}",
        task_id=tid, stage="spec_writer")
    instruction = str(spec.get("instruction", "")).strip() + "\n"

    sol_user = (
        f"Task instruction:\n{instruction}\n\nRules:\n{_cand_text(candidate)}\n\n{ctx}\n\n"
        "Return JSON with `files` (full content for NEW or small files) and/or `edits` "
        "(list of {\"path\": \"...\", \"old\": \"<exact existing lines>\", \"new\": \"<replacement>\"} for "
        "modifying existing large files >100 lines), plus `notes`.\n"
        "Example: {\"files\": {}, \"edits\": [{\"path\": \"src/pkg/mod.py\", \"old\": \"...\", \"new\": \"...\"}], \"notes\": \"...\"}.\n"
        "Source files only - no tests."
    )
    sol = client.complete_json("coder", prompt("solution_builder"), sol_user, task_id=tid, stage="solution_builder")
    try:
        solution = apply_model_changes(sol, base_files, tests=False)
    except ValueError as exc:
        sol_retry = client.complete_json(
            "coder", prompt("solution_builder"),
            sol_user + f"\n\nYour previous edit failed to apply: {exc}. Fix the exact `old` snippet and retry.",
            task_id=tid, stage="solution_builder")
        solution = apply_model_changes(sol_retry, base_files, tests=False)

    tst = client.complete_json(
        "test_writer", prompt("test_writer"),
        f"Task instruction:\n{instruction}\n\nReference solution (hidden from the agent):\n"
        + _solution_summary(solution, base_files)
        + f"\n\n{ctx}\n\nReturn JSON: {{\"files\": {{\"tests/test_<name>.py\": \"<content>\"}}}}",
        task_id=tid, stage="test_writer")
    tests = _clean_files(tst.get("files"), tests=True)

    partials = generate_partials(candidate, solution, base_files, client, max_partials=max_partials)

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
