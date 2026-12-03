"""Workspace helpers: copy a repo, overlay files, compute diffs."""
from __future__ import annotations

import difflib
import shutil
import tempfile
from pathlib import Path

IGNORE = shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "*.pyc", ".tf_report*.xml")


def read_tree(root: Path, suffixes: tuple[str, ...] | None = None) -> dict[str, str]:
    """Return {posix relative path: text} for all files under root (skipping caches/.git)."""
    files: dict[str, str] = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root)
        if any(part in {".git", "__pycache__", ".pytest_cache"} for part in rel.parts):
            continue
        if suffixes and p.suffix not in suffixes:
            continue
        try:
            files[rel.as_posix()] = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
    return files


def write_files(root: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        target = (root / rel).resolve()
        if not str(target).startswith(str(root.resolve())):
            raise ValueError(f"Refusing to write outside workspace: {rel}")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")


def remove_files(root: Path, paths: list[str]) -> None:
    for rel in paths:
        target = root / rel
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()


def new_workspace(src: Path, work_dir: Path, prefix: str) -> Path:
    work_dir.mkdir(parents=True, exist_ok=True)
    ws = Path(tempfile.mkdtemp(prefix=f"{prefix}_", dir=work_dir))
    shutil.copytree(src, ws, dirs_exist_ok=True, ignore=IGNORE)
    return ws


def unified_diff(before: dict[str, str], after: dict[str, str], *, context: int = 3) -> str:
    """git-apply compatible unified diff for the files in `after` (new files diff against /dev/null)."""
    chunks: list[str] = []
    for rel in sorted(after):
        old = before.get(rel)
        new = after[rel]
        if old == new:
            continue
        old_txt = "" if old is None else (old if old.endswith("\n") else old + "\n")
        new_txt = new if new.endswith("\n") else new + "\n"
        diff_lines = list(difflib.unified_diff(
            old_txt.splitlines(keepends=True),
            new_txt.splitlines(keepends=True),
            fromfile="/dev/null" if old is None else f"a/{rel}",
            tofile=f"b/{rel}",
            n=context,
        ))
        if not diff_lines:
            continue
        chunks.append(f"diff --git a/{rel} b/{rel}\n")
        if old is None:
            chunks.append("new file mode 100644\n")
        chunks.extend(diff_lines)
    return "".join(chunks)


def diff_stats(before: dict[str, str], after: dict[str, str]) -> dict[str, int]:
    added = removed = files = 0
    for rel, new in after.items():
        old = before.get(rel, "")
        if old == new:
            continue
        files += 1
        for line in difflib.ndiff(old.splitlines(), new.splitlines()):
            if line.startswith("+ "):
                added += 1
            elif line.startswith("- "):
                removed += 1
    return {"files_changed": files, "lines_added": added, "lines_removed": removed}
