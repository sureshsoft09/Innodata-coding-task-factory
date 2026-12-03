"""MCP server: read-only repository tools. Run: TF_WORKSPACE=<repo> python -m mcp_servers.repo_tools.server"""
from __future__ import annotations

import re

from mcp.server.fastmcp import FastMCP

from mcp_servers.common import safe_path, workspace_root
from pipeline.analysis import analyze_repo

mcp = FastMCP("repo-tools")
SKIP = {".git", "__pycache__", ".pytest_cache", "node_modules", ".venv"}


@mcp.tool()
def list_files(subdir: str = ".", pattern: str = "*") -> list[str]:
    """List files under a sub-directory of the repository (glob pattern, recursive)."""
    root = workspace_root()
    base = safe_path(subdir)
    return sorted(p.relative_to(root).as_posix() for p in base.rglob(pattern)
                  if p.is_file() and not SKIP & set(p.parts))[:500]


@mcp.tool()
def read_file(path: str, start_line: int = 1, end_line: int = 400) -> str:
    """Read a text file (1-based inclusive line range)."""
    lines = safe_path(path).read_text(encoding="utf-8").splitlines()
    return "\n".join(f"{i}: {line}" for i, line in enumerate(lines[start_line - 1:end_line], start=start_line))


@mcp.tool()
def search_code(regex: str, glob: str = "*.py", max_hits: int = 100) -> list[str]:
    """Search files for a regex. Returns 'path:line: text' hits."""
    root = workspace_root()
    rx = re.compile(regex)
    hits: list[str] = []
    for p in root.rglob(glob):
        if not p.is_file() or SKIP & set(p.parts):
            continue
        for n, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if rx.search(line):
                hits.append(f"{p.relative_to(root).as_posix()}:{n}: {line.strip()}")
                if len(hits) >= max_hits:
                    return hits
    return hits


@mcp.tool()
def get_repo_profile() -> dict:
    """Modules, public symbols and which tests mention them."""
    return analyze_repo(workspace_root())


if __name__ == "__main__":
    mcp.run()
