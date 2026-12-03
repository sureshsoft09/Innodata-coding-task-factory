# Reused open-source components

| Component | License | Used for |
|---|---|---|
| Harbor | see project | Task interface, oracle and agent runs |
| Google ADK (`google-adk`) | Apache-2.0 | Agent orchestration |
| MCP Python SDK (`mcp`, FastMCP) | MIT | Tool servers for agents |
| LiteLLM | MIT | Model gateway, cost calculation |
| pytest | MIT | Running target-repo tests (JUnit XML reports) |
| Pydantic | MIT | Schemas |
| PyYAML | MIT | Config loading |
| Jinja2 | BSD-3 | Package templates |
| FastAPI, Uvicorn | MIT / BSD-3 | Backend API |
| React, Vite, TypeScript | MIT / MIT / Apache-2.0 | Dashboard |
| Docker | Apache-2.0 (engine) | Sandboxing |

Written by us: mutation engine, validation gates, leak detector, safety screen, planners, packager,
report generator, MCP tool implementations, dashboard.
