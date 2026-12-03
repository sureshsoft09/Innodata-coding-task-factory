"""MCP server: write files and run tests in the task workspace - ALWAYS inside Docker.

Env: TF_WORKSPACE=<workspace dir>, TF_IMAGE=<docker image built by ingestion>, TF_TEST_FRAMEWORK=pytest.
Set TF_EXECUTOR=local only for trusted fixture repos during development.
"""
from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP

from mcp_servers.common import safe_path, workspace_root
from pipeline.adapters import get_adapter
from pipeline.utils.executor import make_executor

mcp = FastMCP("sandbox-exec")


def _executor():
    return make_executor(os.environ.get("TF_EXECUTOR", "docker"), os.environ.get("TF_IMAGE"))


@mcp.tool()
def write_file(path: str, content: str) -> str:
    """Create or overwrite a file in the workspace."""
    p = safe_path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8", newline="\n")
    return f"wrote {path} ({len(content)} chars)"


@mcp.tool()
def run_tests(selectors: list[str] | None = None, timeout_s: int = 300) -> dict:
    """Run tests (files/dirs/node ids) in the sandbox. Returns per-case status and an output tail."""
    adapter = get_adapter(os.environ.get("TF_TEST_FRAMEWORK", "pytest"))
    rep = adapter.run(_executor(), workspace_root(), selectors or ["tests"], timeout_s)
    return {"counts": rep.counts(), "failing": sorted(rep.not_passed), "timed_out": rep.timed_out,
            "output_tail": rep.raw_output[-3000:]}


if __name__ == "__main__":
    mcp.run()
