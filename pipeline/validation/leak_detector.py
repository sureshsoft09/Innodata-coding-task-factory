"""Gate G0 helpers: make sure the starting state does not leak the solution, and the instruction
states every new public interface the tests rely on."""
from __future__ import annotations

import ast
import re

from ..models import TaskDraft


def _defined_names(files: dict[str, str], top_level_only: bool = False) -> set[str]:
    names: set[str] = set()
    for rel, src in files.items():
        if not rel.endswith(".py"):
            continue
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        nodes = tree.body if top_level_only else list(ast.walk(tree))
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(node.name)
    return names


def new_public_names(starting: dict[str, str], draft: TaskDraft) -> set[str]:
    """Top-level public functions/classes added by the solution."""
    new = _defined_names(draft.solution_files, top_level_only=True) - _defined_names(starting)
    return {n for n in new if not n.startswith("_")}


def detect_leaks(starting: dict[str, str], draft: TaskDraft) -> list[str]:
    leaks: list[str] = []
    for rel in draft.feature_test_files:
        if rel in starting:
            leaks.append(f"feature test file already present in starting state: {rel}")
    for rel, content in draft.solution_files.items():
        if starting.get(rel) == content:
            leaks.append(f"solution file identical to starting state (feature already exists?): {rel}")
    new_names = _defined_names(draft.solution_files) - _defined_names(starting)
    for name in sorted(new_names):
        pattern = re.compile(rf"\b{re.escape(name)}\b")
        for rel, src in starting.items():
            if pattern.search(src):
                leaks.append(f"solution identifier `{name}` appears in starting state file {rel}")
                break
    return leaks


def missing_interfaces(starting: dict[str, str], draft: TaskDraft) -> list[str]:
    """New public names used by tests but not mentioned in the instruction (unfair task)."""
    tests_text = "\n".join(draft.feature_test_files.values())
    missing = []
    for name in sorted(new_public_names(starting, draft)):
        if re.search(rf"\b{re.escape(name)}\b", tests_text) and name not in draft.instruction:
            missing.append(name)
    return missing
