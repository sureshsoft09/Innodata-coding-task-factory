"""Build the repository context shown to the model, within a character budget.

Order of priority:
  1. File tree
  2. Compact AST outline of source modules (classes, methods, functions + line numbers) so large repos
     like pallets/click stay fully navigable even when individual files exceed the character budget
  3. Target files (full content when within budget; otherwise signature-aware head/tail excerpt)
  4. A representative test file (for test framework & helper conventions like CliRunner)
  5. Other source files while budget remains
"""
from __future__ import annotations

import ast
from pathlib import Path

from ..utils.workspace import read_tree

TEXT_SUFFIXES = (".py", ".md", ".toml", ".cfg", ".ini", ".txt", ".json", ".yaml", ".yml", ".js", ".ts")


def _is_test(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return rel.startswith("tests/") or name.startswith("test_") or name.endswith("_test.py")


def _ast_outline(files: dict[str, str], max_chars: int = 18_000) -> str:
    """Compact public API outline (classes + methods + functions) for all Python source files."""
    lines = ["Source API outline (classes, methods, functions):"]
    used = len(lines[0])
    for rel in sorted(files):
        if not rel.endswith(".py") or _is_test(rel):
            continue
        src = files[rel]
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        entries: list[str] = []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if not node.name.startswith("_"):
                    args = [a.arg for a in node.args.args][:6]
                    entries.append(f"  def {node.name}({', '.join(args)}) [L{node.lineno}]")
            elif isinstance(node, ast.ClassDef):
                if not node.name.startswith("_"):
                    methods = [
                        n.name for n in node.body
                        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
                        and (not n.name.startswith("_") or n.name == "__init__")
                    ][:12]
                    mstr = f" -> {', '.join(methods)}" if methods else ""
                    entries.append(f"  class {node.name} [L{node.lineno}-{node.end_lineno or node.lineno}]{mstr}")
        if not entries:
            continue
        block = f"- {rel} ({len(src.splitlines())} lines):\n" + "\n".join(entries)
        if used + len(block) + 1 > max_chars:
            lines.append("... (outline truncated)")
            break
        lines.append(block)
        used += len(block) + 1
    return "\n".join(lines) + "\n" if len(lines) > 1 else ""


def _block(rel: str, src: str, max_file_chars: int | None = None) -> str:
    text = src.rstrip()
    if max_file_chars and len(text) > max_file_chars:
        head = int(max_file_chars * 0.65)
        tail = max_file_chars - head
        text = text[:head] + "\n... [truncated middle of large file] ...\n" + text[-tail:]
    return f"=== FILE: {rel} ===\n{text}\n"


def repo_context(repo_dir: Path, target_files: list[str] | None = None, budget_chars: int = 180_000) -> str:
    files = read_tree(repo_dir, TEXT_SUFFIXES)
    tree = "\n".join(sorted(files))
    parts = [f"Repository file tree:\n{tree}\n"]
    used = len(parts[0])

    outline = _ast_outline(files, max_chars=min(18_000, budget_chars // 3))
    if outline and used + len(outline) <= budget_chars:
        parts.append(outline)
        used += len(outline)

    def add(rel: str, *, allow_truncate: bool = False) -> None:
        nonlocal used
        if rel not in files:
            return
        src = files.pop(rel)
        remaining = budget_chars - used
        if remaining < 500:
            return
        block = _block(rel, src, max_file_chars=remaining - 200 if allow_truncate and len(src) > remaining else None)
        if used + len(block) <= budget_chars:
            parts.append(block)
            used += len(block)

    # 1. Target files always come first (even large ones like src/click/core.py)
    for rel in target_files or []:
        add(rel, allow_truncate=True)

    # 2. Include a representative test file + conftest.py if present so tests match repo fixtures/style
    if "tests/conftest.py" in files:
        add("tests/conftest.py")
    tests = [r for r in files if _is_test(r) and r.endswith(".py") and not r.endswith("conftest.py")]
    if tests:
        # pick a medium-small readable test file (skip tiny empty ones)
        tests_sorted = sorted(tests, key=lambda r: (len(files[r]) < 300, len(files[r])))
        add(tests_sorted[0])

    # 3. Fill remaining budget with source files (prefer non-test Python files)
    for rel in sorted(files, key=lambda r: (_is_test(r), len(files[r]))):
        if rel.endswith(".py") and not _is_test(rel):
            add(rel)
    return "\n".join(parts)
