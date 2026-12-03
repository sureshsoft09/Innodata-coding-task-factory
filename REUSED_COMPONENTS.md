# Reused open-source components

| Component | License | Used for |
|---|---|---|
| Harbor (`harbor==0.25.*`) | Apache-2.0 | Standardized task format (`schema_version = "1.4"`), `harbor lint`, `nop`/`oracle` & agent evaluation |
| `pallets/click` (target repo, tag `8.5.1`) | BSD-3-Clause | Compulsory Track 1 starter repository (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) |
| Google GenAI SDK (`google-genai`) | Apache-2.0 | Vertex AI Gemini model calls via Application Default Credentials |
| Google ADK (`google-adk`, optional) | Apache-2.0 | Agent orchestration skeleton (`pipeline/agents/factory.py`) |
| MCP Python SDK (`mcp`, FastMCP, optional) | MIT | Reusable tool servers (`mcp_servers/`) |
| LiteLLM (optional) | MIT | Multi-provider LLM gateway fallback |
| pytest | MIT | Target-repo test execution & verbose/JUnit parsing |
| Pydantic | MIT | Typed pipeline & evidence schemas |
| PyYAML | MIT | YAML configuration loading |
| Jinja2 | BSD-3-Clause | Harbor `task.toml`, `Dockerfile`, `solve.sh`, `test.sh`, `verify.py` templates |
| FastAPI, Uvicorn | MIT / BSD-3-Clause | Read-only REST API over generated artefacts |
| React, Vite, TypeScript | MIT / MIT / Apache-2.0 | Inspection dashboard (`frontend/`) |
| Docker | Apache-2.0 | Isolated container execution for validation, Harbor grading, and pipeline packaging |

**Written by our team:** AST repo outline & context builder, patch/edit applier, AST mutation engine (`mutation.py`), single-process batched variant runner (`batch_runner.py`), validation gates `G0`–`G5b`, leak & interface detector, 2-layer safety & test-safety guardrail, SWE-bench `fail_to_pass`/`pass_to_pass` splitter, Harbor fractional reward verifier (`verify.py.j2`), Harbor `0.25.x` packager & verifier runner, diversity metrics & offline HTML report generator, MCP tool servers, FastAPI API, and React dashboard.
