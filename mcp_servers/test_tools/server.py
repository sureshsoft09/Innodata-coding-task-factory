"""MCP server: test-strength tools for the test writer / repair agents."""
from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from mcp_servers.common import safe_path
from pipeline.validation.mutation import generate_mutants

mcp = FastMCP("test-tools")


@mcp.tool()
def list_mutants(path: str, limit: int = 40) -> list[dict]:
    """List the single-change mutants the validator will try for a solution file (to aim tests at them)."""
    src = safe_path(path).read_text(encoding="utf-8")
    return [{"id": m.mutant_id, "line": m.lineno, "change": m.description} for m in generate_mutants(path, src, None, limit)]


# TODO(P2-1): run_mutation(task_id) -> kill rate + survivors, detect_flaky(tests, n)

if __name__ == "__main__":
    mcp.run()
