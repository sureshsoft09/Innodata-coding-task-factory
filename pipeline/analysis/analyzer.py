"""C-02: static analysis of a Python repo -> repo_profile.json.

Current version: AST symbols + name-based test-to-code mapping.
TODO(P2-4): coverage-based mapping (coverage.py contexts), dependency graph, tree-sitter for other languages,
LLM architecture summary.
"""
from __future__ import annotations

import ast
import json
import re
from pathlib import Path

from ..utils.workspace import read_tree


def _is_test_file(rel: str) -> bool:
    name = rel.rsplit("/", 1)[-1]
    return rel.startswith("tests/") or name.startswith("test_") or name.endswith("_test.py")


def analyze_repo(repo_dir: Path, out_path: Path | None = None) -> dict:
    files = read_tree(repo_dir, (".py",))
    modules: dict[str, dict] = {}
    test_files: dict[str, str] = {}
    for rel, src in files.items():
        if _is_test_file(rel):
            test_files[rel] = src
            continue
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        symbols = []
        for node in tree.body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                symbols.append({
                    "name": node.name,
                    "kind": "class" if isinstance(node, ast.ClassDef) else "function",
                    "lines": (node.end_lineno or node.lineno) - node.lineno + 1,
                    "public": not node.name.startswith("_"),
                })
        modules[rel] = {"lines": len(src.splitlines()), "symbols": symbols}

    # name-based test mapping: which test files mention each public symbol
    for info in modules.values():
        for sym in info["symbols"]:
            pattern = re.compile(rf"\b{re.escape(sym['name'])}\b")
            sym["tested_by"] = sorted(t for t, src in test_files.items() if pattern.search(src))

    profile = {
        "root": str(repo_dir),
        "modules": modules,
        "test_files": sorted(test_files),
        "totals": {
            "source_files": len(modules),
            "test_files": len(test_files),
            "public_symbols": sum(1 for m in modules.values() for s in m["symbols"] if s["public"]),
        },
    }
    if out_path:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(profile, indent=2), encoding="utf-8")
    return profile
