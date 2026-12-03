"""MCP server: Harbor wrappers. [VERIFY] commands once the official Harbor spec is shared."""
from __future__ import annotations

from pathlib import Path

from mcp.server.fastmcp import FastMCP

from pipeline.evaluation.agent_runner import harbor_available, run_agent

mcp = FastMCP("harbor-tools")


@mcp.tool()
def harbor_status() -> dict:
    """Is the Harbor CLI installed?"""
    return {"harbor_installed": harbor_available()}


@mcp.tool()
def run_oracle(task_dir: str) -> dict:
    """Run Harbor's oracle agent (applies solution/solve.sh) on a packaged task."""
    return run_agent(Path(task_dir), "oracle", None, Path(task_dir).parent.parent / "agent_runs")


if __name__ == "__main__":
    mcp.run()
