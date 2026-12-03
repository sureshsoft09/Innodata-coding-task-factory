"""Build the repository context shown to the model, within a character budget.

Order of priority: file tree -> target files (full) -> a sample test file (for style) -> other source files.
"""
from __future__ import annotations

from pathlib import Path

from ..utils.workspace import read_tree

TEXT_SUFFIXES = (".py", ".md", ".toml", ".cfg", ".ini", ".txt", ".json", ".yaml", ".yml", ".js", ".ts")


def _block(rel: str, src: str) -> str:
    return f"=== FILE: {rel} ===\n{src.rstrip()}\n"


def repo_context(repo_dir: Path, target_files: list[str] | None = None, budget_chars: int = 60_000) -> str:
    files = read_tree(repo_dir, TEXT_SUFFIXES)
    tree = "\n".join(sorted(files))
    parts = [f"Repository file tree:\n{tree}\n"]
    used = len(parts[0])

    def add(rel: str) -> None:
        nonlocal used
        if rel not in files:
            return
        block = _block(rel, files.pop(rel))
        if used + len(block) <= budget_chars:
            parts.append(block)
            used += len(block)

    for rel in target_files or []:
        add(rel)
    tests = [r for r in files if r.startswith("tests/") and r.endswith(".py")]
    if tests:
        add(sorted(tests, key=lambda r: len(files[r]))[0])
    for rel in sorted(files, key=lambda r: (r.startswith("tests/"), len(files[r]))):
        if rel.endswith(".py"):
            add(rel)
    return "\n".join(parts)
