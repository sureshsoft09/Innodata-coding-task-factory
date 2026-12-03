"""Build the Google ADK agent tree described in the design doc (Section 9).

STATUS: skeleton (Phase 1, tasks P1-3/P1-4, P2-2/P2-3). Verify class/parameter names against the installed
google-adk version before wiring - the ADK API evolves quickly.

Notes:
- Tool-using agents get tools from our MCP servers through ADK's MCPToolset.
- Non-Gemini models go through LiteLlm (google.adk.models.lite_llm).
- Agents that must return structured JSON write to `output_key`; we validate the JSON with Pydantic ourselves
  (in some ADK versions `output_schema` cannot be combined with tools).
"""
from __future__ import annotations

import sys
from pathlib import Path

PROMPTS = Path(__file__).resolve().parent.parent / "prompts"


def _prompt(name: str) -> str:
    return (PROMPTS / f"{name}.md").read_text(encoding="utf-8")


def _model(model_name: str):
    if model_name.startswith("gemini/"):
        return model_name.split("/", 1)[1]  # native Gemini model id
    from google.adk.models.lite_llm import LiteLlm

    return LiteLlm(model=model_name)


def _mcp(module: str, workspace: str):
    from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset, StdioConnectionParams
    from mcp import StdioServerParameters

    return MCPToolset(connection_params=StdioConnectionParams(server_params=StdioServerParameters(
        command=sys.executable, args=["-m", module], env={"TF_WORKSPACE": workspace},
    )))


def build_task_builder(models: dict[str, str], workspace: str):
    """Per-candidate pipeline: spec -> solution -> tests -> quality loop (validator + reviewer + repair)."""
    from google.adk.agents import LlmAgent, LoopAgent, SequentialAgent

    repo_tools = _mcp("mcp_servers.repo_tools.server", workspace)
    sandbox = _mcp("mcp_servers.sandbox_exec.server", workspace)
    test_tools = _mcp("mcp_servers.test_tools.server", workspace)

    spec_writer = LlmAgent(name="spec_writer", model=_model(models["spec_writer"]),
                           instruction=_prompt("spec_writer"), tools=[repo_tools], output_key="instruction")
    solution_builder = LlmAgent(name="solution_builder", model=_model(models["coder"]),
                                instruction=_prompt("solution_builder"), tools=[repo_tools, sandbox],
                                output_key="solution")
    test_writer = LlmAgent(name="test_writer", model=_model(models["test_writer"]),
                           instruction=_prompt("test_writer"), tools=[repo_tools, sandbox, test_tools],
                           output_key="feature_tests")
    reviewer = LlmAgent(name="clarity_reviewer", model=_model(models["reviewer"]),
                        instruction=_prompt("clarity_reviewer"), output_key="review")
    repair = LlmAgent(name="repair", model=_model(models["repair"]), instruction=_prompt("repair"),
                      tools=[repo_tools, sandbox, test_tools], output_key="repair_result")
    # TODO(P2-2): add a deterministic validator step (custom BaseAgent that calls pipeline.validation)
    # which escalates (exits the loop) when all gates pass.
    quality_loop = LoopAgent(name="quality_loop", sub_agents=[reviewer, repair], max_iterations=3)
    return SequentialAgent(name="task_builder",
                           sub_agents=[spec_writer, solution_builder, test_writer, quality_loop])


def build_planner(models: dict[str, str], workspace: str):
    from google.adk.agents import LlmAgent

    return LlmAgent(name="planner", model=_model(models["planner"]), instruction=_prompt("planner"),
                    tools=[_mcp("mcp_servers.repo_tools.server", workspace)], output_key="candidates")
