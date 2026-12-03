# Architecture

Full design: `docs/Track1_Coding_Task_Factory_Implementation_Plan.docx`. This file is the short technical
explanation for judges.

## Principles
- **Deterministic where possible, LLM only where needed.** Parsing, test running, mutation, safety
  screening, packaging and validation are plain Python. LLMs write specs, solutions and tests, and review clarity.
- **Gates, not hope.** A task ships only after passing every required gate. Rejections are kept with reasons.
- **Artefact-first.** Every stage writes JSON/files, so any stage can be rerun and inspected.
- **Repo-agnostic.** Repo specifics live in `configs/repos/*.yaml`; test framework specifics live in
  `pipeline/adapters/`.
- **Sandboxed.** Real repositories run only in Docker (no network, CPU/memory limits). The `local` executor
  exists only for the trusted fixture.

## Stages (`pipeline/run.py`)
| Stage | Module | Output |
|---|---|---|
| Ingest | `ingestion/repo.py` | checkout at pinned commit, Docker image |
| Baseline | `ingestion/baseline.py` | stable passing / failing / flaky tests |
| Analyse | `analysis/analyzer.py` | `repo_profile.json` (symbols, test mapping) |
| Plan | `planning/` | candidates from S1 feature removal, S2 rule mutation, S3 extension points, S4 git history; safety screen; dedup; category balancing |
| Generate | `generation/` + `agents/` | draft: instruction.md, solution files, feature tests, partial solutions |
| Validate | `validation/gates.py` | G0-G5 evidence per task |
| Package | `packaging/` | Harbor task folder + `patch.diff` + metadata |
| Evaluate | `evaluation/agent_runner.py` | agent pass rates (G6) |
| Report | `reporting/report.py` | REPORT.md, metrics.json |

## AI generation
`pipeline/llm/client.py` exposes one call, `complete_json(alias, system, user)`, with backends for Vertex AI
(google-genai, gcloud ADC), LiteLLM and a scripted FakeClient for tests. Every call is cached, logged
(tokens, cost) and budget-checked. Generation steps (`generation/llm_generator.py`) each return JSON; file
paths are sanitised (no absolute or `..` paths, solution and test files kept apart) before anything touches
disk. The repair step (`generation/repair.py`) gets the failed gate's evidence (surviving mutants, failing
tests, uncaught partials, reviewer findings) and returns a targeted fix.

## Agents (Google ADK) and MCP
`pipeline/agents/factory.py` builds a `SequentialAgent`: spec writer -> solution builder -> test writer ->
`LoopAgent` (reviewer + repair, max 3 iterations). Tools come from our MCP servers (`mcp_servers/`).
The reviewer uses a different model from the generators to reduce self-agreement bias.

## Why mutation testing
"Tests fail without the feature" only proves the tests detect a **missing** feature. Mutation testing (G3)
and partial solutions (G4) show the tests also detect **wrong or incomplete** implementations. That is what
stops an agent from shortcutting the task.

## Safety guardrail
`validation/safety.py` screens candidates before any tokens are spent (planner), and screens full drafts
in G0. It flags malicious intent (malware, credential theft, auth bypass, exploits) and dangerous code
(shell execution, outbound network, raw sockets, disabled TLS verification, eval/exec).
