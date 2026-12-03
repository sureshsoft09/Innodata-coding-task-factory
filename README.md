# Task Factory — Innodata AI Hackathon (Track 1: Coding Task Factory)

Task Factory is an automated, reusable pipeline that turns a real, pinned software repository into **new, realistic, Harbor `0.25.x`-compliant feature-development tasks** for evaluating AI coding agents. Every shipped task package includes a clear `instruction.md`, a git-applyable reference patch (`solution/patch.diff`), hidden feature tests + SWE-bench manifests (`tests/fail_to_pass.json`, `tests/pass_to_pass.json`), a fractional reward verifier, and **automated validation evidence** (`G0`–`G5` + Harbor `nop=0.0` / `oracle=1.0`). Tasks failing any guardrail are rejected and logged with exact reasons.

> **Target repository:** [`pallets/click`](https://github.com/pallets/click) pinned at release tag `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, `BSD-3-Clause`). Every generated task starts from this unmodified real commit and introduces new features or rule changes (`S2` Rule Mutation + `S3` Extension Points) that do not exist upstream.

---

## Validation Pipeline & Anti-Shortcut Gates

```
repo @ 40-char commit -> baseline (3x, flaky excluded) -> AST profile & outline
  -> plan (S2/S3 across C1-C12, safety screen, dedup, category balance)
  -> generate (spec, patch-based solution, hidden tests, partial solutions)
  -> G0-G5 + repair loop (max 3x) -> Harbor 0.25.x package -> G5b Harbor (nop=0.0, oracle=1.0)
  -> G6 agent evaluation -> REPORT.md + index.html + metrics.json + React dashboard
```

| Gate | What it verifies | Relation to official spec |
|---|---|---|
| **Baseline** | Original repo + existing tests pass across $N$ runs (flaky tests excluded) | Verified starting commit |
| **G0** | Package structure, zero solution leaks, all tested interfaces named in `instruction.md`, 2-layer safety + test-safety screen (no exploits, no external network/credentials) | Security & anti-shortcut |
| **G1** | Starting state: existing regression tests pass; feature tests fail (any guard tests passing at start are automatically moved to `pass_to_pass.json`) | Guarantees `nop = 0.0` |
| **G2** | Reference patch applied: all regression + feature tests pass across $N$ runs; records exact `fail_to_pass.json` & `pass_to_pass.json` pytest node IDs | Guarantees `oracle = 1.0` |
| **G3** | **AST mutation testing:** single-change mutants on changed lines must be killed by feature tests (threshold $\ge 80\%$) | Strongly recommended by guidelines |
| **G4** | **Partial solutions** (each dropping one rule from the spec) must fail tests | Stops half-finished shortcuts |
| **G5** | Independent LLM clarity & realism reviewer (sees spec + tests only, never solution; score $\ge 4/5$) | Requirement clarity & realism |
| **G5b** | **Harbor `0.25.x` container check:** `harbor lint`, `harbor run -a nop` $\rightarrow$ **`0.0`**, `harbor run -a oracle` $\rightarrow$ **`1.0`** | Exact official grading matrix |
| **G6** | Real AI coding agent evaluation via Harbor (`taskfactory evaluate`) | Difficulty calibration |

See [ARCHITECTURE.md](ARCHITECTURE.md) for full technical details and model/tool disclosures, and [LIMITATIONS.md](LIMITATIONS.md) for candid limitations.

---

## Quick Start

### 1. Run via Docker (Standardized Environment for Judges)
```bash
docker build -t task-factory .

# Offline deterministic smoke check (no LLM / no secrets required):
docker run --rm task-factory smoke

# Live run on pallets/click with Docker + Harbor 0.25.x verification (Vertex AI ADC or LiteLLM):
docker run --rm \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$PWD/output:/app/output" \
  -v "$HOME/.config/gcloud:/root/.config/gcloud:ro" \
  -e TASKFACTORY_GCP_PROJECT=<your-gcp-project> \
  -e TASKFACTORY_GCP_LOCATION=global \
  task-factory run \
    --repo configs/repos/pallets_click.yaml \
    --config configs/click_run.yaml \
    --llm vertex --tasks 6 --budget 10 --strategies S2,S3
```

### 2. Local / Linux VM Setup
```bash
python3 -m venv .venv
source .venv/bin/activate                          # Windows PowerShell: .\.venv\Scripts\Activate.ps1
pip install -e ".[vertex,harbor,api,dev]"

# Verify unit + integration tests & lint
pytest -q
ruff check .

# Deterministic offline smoke check (2 shipped, 1 rejected at G3 for weak tests)
python -m pipeline.cli smoke
```

### 3. Production Run on `pallets/click` (Vertex AI + Docker + Harbor `0.25.x`)
```bash
gcloud auth application-default login              # once; no API keys stored in repo
# Set TASKFACTORY_GCP_PROJECT and TASKFACTORY_GCP_LOCATION=global in .env (git-ignored)

python -m pipeline.cli llm-check                   # tiny health check
python -m pipeline.cli run \
  --repo configs/repos/pallets_click.yaml \
  --config configs/click_run.yaml \
  --llm vertex --tasks 8 --budget 15 --strategies S2,S3
```

### 4. Manual Harbor `0.25.x` Verification of Any Shipped Task
```bash
harbor run -p output/pallets_click/tasks/<task_id> -a nop    -k 1 -o /tmp/hb_nop    --no-delete -y   # reward = 0.0
harbor run -p output/pallets_click/tasks/<task_id> -a oracle -k 1 -o /tmp/hb_oracle --no-delete -y   # reward = 1.0
```

### 5. Inspection Dashboard & Offline Report
- **Offline HTML Report (no server needed):** open `output/<repo>/report/index.html` or read `output/<repo>/report/REPORT.md`.
- **Interactive React Dashboard:**
  ```bash
  uvicorn backend.api.main:app --port 8000
  cd frontend && npm install && npm run dev        # http://localhost:5173
  ```

---

## Repository Layout

| Path | Purpose |
|---|---|
| `pipeline/` | Core package: ingestion, analysis, planning, patch-based generation, repair, validation (`G0`–`G5b`), Harbor `0.25.x` packager, reporting, LLM clients, ADK skeleton |
| `mcp_servers/` | FastMCP tool servers (`repo_tools`, `sandbox_exec`, `test_tools`, `harbor_tools`) |
| `backend/` | FastAPI read API over `output/` |
| `frontend/` | React + TypeScript inspection dashboard |
| `configs/` | `click_run.yaml`, `default.yaml`, `models.yaml`, `pricing.yaml`, `repos/pallets_click.yaml` |
| `scripts/gcp/` | Reproducible GCP Docker VM creation & Harbor/click baseline scripts |
| `tests/` | Unit & integration tests + bundled fixture repo |
| `output/` | Curated Harbor `0.25.x` task packages, rejected samples, evidence JSON, HTML/MD reports |
| `Dockerfile` | Standardized container image for running Task Factory itself |

## Security & Secrets
This repository is public. **Never commit API keys or `.env`.** Credentials live strictly in environment variables or local git-ignored `.env` (see `.env.example`).
