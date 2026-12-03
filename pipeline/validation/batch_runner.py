"""Run many variants (mutants / partial solutions) against the feature tests in ONE Python process.

Starting a fresh interpreter per mutant is slow (seconds each on machines with endpoint scanning).
This script is copied into the workspace and run once: for each variant it writes the files, purges the
workspace's modules from sys.modules, runs pytest in-process, records the exit code, then restores the
original files. It only needs the standard library + pytest, so it works inside the task's Docker image.

Usage: python .tf_batch_runner.py spec.json results.jsonl
spec = {"selectors": [...], "restore": {path: content}, "variants": [{"id": str, "files": {path: content}}]}
"""
from __future__ import annotations

import io
import json
import os
import sys
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path


def _purge_workspace_modules(root: str) -> None:
    norm_root = os.path.normcase(os.path.realpath(root))
    for name, mod in list(sys.modules.items()):
        f = getattr(mod, "__file__", None) or ""
        if f and os.path.normcase(os.path.realpath(f)).startswith(norm_root) and ".tf_batch_runner" not in f:
            del sys.modules[name]


def _write(files: dict[str, str]) -> None:
    for rel, content in files.items():
        p = Path(rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(content, encoding="utf-8", newline="\n")


def main(spec_path: str, results_path: str) -> int:
    import pytest

    root = os.path.abspath(os.getcwd())
    src_dir = os.path.join(root, "src")
    if os.path.isdir(src_dir) and src_dir not in sys.path:
        sys.path.insert(0, src_dir)
    if root not in sys.path:
        sys.path.insert(0, root)
    sys.dont_write_bytecode = True
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    done = set()
    if Path(results_path).exists():  # resume after a timeout
        done = {json.loads(line)["id"] for line in Path(results_path).read_text(encoding="utf-8").splitlines() if line}
    with open(results_path, "a", encoding="utf-8") as out:
        for v in spec["variants"]:
            if v["id"] in done:
                continue
            out.write(json.dumps({"id": v["id"], "status": "started"}) + "\n")
            out.flush()
            _write(v["files"])
            _purge_workspace_modules(root)
            buf = io.StringIO()
            with redirect_stdout(buf), redirect_stderr(buf):
                code = pytest.main(["-q", "-p", "no:cacheprovider", "-x", *spec["selectors"]])
            _write({k: spec["restore"][k] for k in v["files"] if k in spec["restore"]})
            out.write(json.dumps({"id": v["id"], "status": "done", "exit_code": int(code)}) + "\n")
            out.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
