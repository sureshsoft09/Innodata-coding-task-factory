# Task Factory: Innodata AI Hackathon, Track 1 (Coding Task Factory)

Task Factory turns a real, working repository into **new, realistic feature-development tasks** for
evaluating AI coding agents. Each task ships with a requirement, a reference solution (`.diff`), hidden
tests and **automatic validation evidence**. A task that fails any guardrail is rejected and logged with the
reason. It is never shipped.

> The focus is the **factory**, not one task. The same pipeline runs on any repository through a config file
> and a language adapter.

## How it works

```
repo + commit -> ingest & baseline -> analyse -> plan candidates (S1..S4 strategies, task categories)
   -> safety screen -> generate draft (instruction, solution, tests) -> VALIDATION GATES -> Harbor package
   -> agent evaluation -> report + dashboard
```

| Gate | What it checks | Maps to the judges' check |
|---|---|---|
| Baseline | Original repo + existing tests pass (run N times, flaky tests excluded) | Step 1 |
| G0 | Package structure, **no solution leaks**, interfaces named in the instruction, **safety screen** | - |
| G1 | Starting state: regression tests pass, **new feature tests FAIL** | Step 3 |
| G2 | Starting state + reference solution: **all tests PASS**, N runs, no flakiness | Step 2 |
| G3 | **Mutation testing**: single-change mutants of the solution must fail the feature tests (kill-rate threshold) | beyond |
| G4 | **Partial solutions** (one rule dropped) must fail | beyond |
| G5 | Independent LLM clarity review: every tested behaviour is stated in the instruction | beyond |
| G6 | Real AI agents run through Harbor: solvability and difficulty calibration | beyond |

See `ARCHITECTURE.md` for the design, `LIMITATIONS.md` for what this does **not** prove, and
`PROJECT_STATUS.md` for progress, test results and pending work.

## Quick start (Windows PowerShell)

```powershell
cd task-factory
.\scripts\setup.ps1                 # creates .venv, installs deps, creates .env from .env.example
.\.venv\Scripts\python -m pytest -q  # unit + integration tests
.\.venv\Scripts\python -m pipeline.cli smoke
```

macOS / Linux: `python -m venv .venv && .venv/bin/pip install -e ".[dev]"`, then the same commands.

The **smoke run** validates three hand-written sample drafts on a bundled toy repository
(`tests/fixtures/sample_repo`). No LLM or Docker is needed. Expected result: **2 shipped, 1 rejected at G3**.
The ISBN task has deliberately weak tests, and mutation testing catches them.

Output is written to `output/sample_repo/`:

```
tasks/<task_id>/        Harbor task packages (task.toml, instruction.md, environment/, solution/, tests/)
rejected/<task_id>/     rejected drafts + reasons.json
evidence/<task_id>.json every gate result with details
report/REPORT.md        summary table + metrics.json
```

## Running on a real repository

1. Copy `configs/repos/official_repo.yaml` and fill in `url`, `base_commit`, `install_command`.
2. Use a machine with Docker (real repos run only inside containers). We use a GCP VM:
   `PROJECT=<gcp-project> bash scripts/gcp/create_vm.sh` creates an Ubuntu 24.04 VM with Docker installed on
   first boot. Stop it when idle: `gcloud compute instances stop taskfactory-vm --zone us-central1-a`.
3. `python -m pipeline.cli run --repo configs/repos/<repo>.yaml --llm vertex`

## AI generation (Vertex AI / Gemini)

```powershell
gcloud auth application-default login          # once; no API key is stored anywhere
# .env: TASKFACTORY_GCP_PROJECT=<project>, TASKFACTORY_GCP_LOCATION=global  (Gemini 3.x is served in "global")
.\.venv\Scripts\python -m pip install -e ".[vertex]"
.\.venv\Scripts\python -m pipeline.cli llm-check                      # one tiny call to verify access
.\.venv\Scripts\python -m pipeline.cli run --repo configs/repos/<repo>.yaml --llm vertex --tasks 10 --budget 5
```

AI mode: planner (S2 rule mutation, S3 extension points; S1 feature removal is deterministic) -> safety
screen -> spec writer -> solution builder -> test writer -> partial-solution writer -> gates G0-G5
(G5 = independent clarity reviewer) -> **repair loop** (up to `max_repair_iterations`, fixes the artefact
behind the failed gate) -> re-validate -> ship or reject. Every model call is logged with tokens and
estimated cost (`configs/pricing.yaml`), and the run stops cleanly at the budget.

Model ids live in `configs/models.yaml`. Other providers: `--llm litellm` with LiteLLM model names.
Outputs add `planning.json`, `drafts/<task_id>/` (final draft + `repair_history.json`) and
`report/llm_usage.json`.

## Dashboard

```powershell
.\.venv\Scripts\python -m uvicorn backend.api.main:app --port 8000
cd frontend; npm install; npm run dev     # http://localhost:5173
```

## Repository layout

| Path | Purpose |
|---|---|
| `pipeline/` | Core package: ingestion, analysis, planning, generation, validation, packaging, reporting, llm, agents |
| `mcp_servers/` | MCP tool servers for agents: repo-tools, sandbox-exec, test-tools, harbor-tools |
| `backend/` | FastAPI read API over `output/` |
| `frontend/` | React dashboard |
| `configs/` | Run, repo and model configs |
| `tests/` | Our tests + fixture repo and drafts |
| `docs/` | Design document, demo script |

## Secrets

This repository is public. **Never commit API keys.** Put them in `.env` (git-ignored). `.env.example` lists
the variable names only.
