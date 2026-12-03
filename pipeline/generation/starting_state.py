"""C-07: build the starting repository state the agent will see."""
from __future__ import annotations

from pathlib import Path

from ..models import TaskDraft
from ..utils.workspace import new_workspace, remove_files, write_files


def build_starting_state(repo_dir: Path, draft: TaskDraft, work_dir: Path) -> Path:
    """Copy of the repo with removed files deleted and overrides applied. Contains NO solution or tests."""
    ws = new_workspace(repo_dir, work_dir, f"start_{draft.candidate.task_id}")
    remove_files(ws, draft.removed_files)
    write_files(ws, draft.starting_overrides)
    return ws
