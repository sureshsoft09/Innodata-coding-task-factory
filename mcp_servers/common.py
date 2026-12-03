"""Shared helpers for MCP servers: resolve the workspace root and keep every path inside it."""
from __future__ import annotations

import os
from pathlib import Path


def workspace_root() -> Path:
    root = os.environ.get("TF_WORKSPACE")
    if not root:
        raise RuntimeError("Set TF_WORKSPACE to the task workspace directory.")
    return Path(root).resolve()


def safe_path(rel: str) -> Path:
    root = workspace_root()
    p = (root / rel).resolve()
    if p != root and root not in p.parents:
        raise ValueError(f"Path escapes workspace: {rel}")
    return p
