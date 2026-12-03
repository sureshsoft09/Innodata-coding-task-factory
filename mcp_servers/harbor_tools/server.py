"""MCP server: Harbor 0.25.x wrappers (lint, nop, oracle, agent evaluation)."""
from __future__ import annotations

from pathlib import Path

from mcp.server.fastmcp import FastMCP

from pipeline.evaluation.agent_runner import harbor_available, run_agent, verify_task_with_harbor

mcp = FastMCP("harbor-tools")


@mcp.tool()
def harbor_status() -> dict:
    """Is the Harbor CLI installed?"""
    return {"harbor_installed": harbor_available()}


@mcp.tool()
def verify_task(task_dir: str) -> dict:
    """Run Harbor 0.25.x lint + nop (expect 0.0) + oracle (expect 1.0) checks on a packaged task."""
    p = Path(task_dir)
    res = verify_task_with_harbor(p, p.parent.parent / "harbor_checks")
    return res.model_dump(mode="json")


@mcp.tool()
def run_oracle(task_dir: str) -> dict:
    """Run Harbor's oracle agent (applies solution/solve.sh) on a packaged task."""
    p = Path(task_dir)
    return run_agent(p, "oracle", None, p.parent.parent / "agent_runs")


if __name__ == "__main__":
    mcp.run()
