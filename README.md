# Task Factory — Innodata AI Hackathon (Track 1: Coding Task Factory)

> **Live Deployed Prototype (Google Cloud Run):** **[https://coding-task-factory-728050037882.us-central1.run.app](https://coding-task-factory-728050037882.us-central1.run.app)**
> Includes the interactive `pallets/click` Harbor `0.25.0` benchmark & G6 evaluation console, Harbor `.zip` task package explorer/downloader, standalone HTML audit report, Swagger API (`/docs`), and the **⚡ Live Engine Lab** (strictly capped **live Vertex AI `gemini-3.8-flash` Task Synthesizer + blind `G5` Clarity Reviewer**, live `G0`–`G4` pipeline runner, `G3` AST mutation playground, and `G0` 2-layer safety screener).

Task Factory is an automated, reusable pipeline that turns a real, pinned software repository into **new, realistic, Harbor `0.25.x`-compliant feature-development tasks** for evaluating AI coding agents. Every shipped task package includes a clear `instruction.md`, a git-applyable reference patch (`solution/patch.diff`), hidden feature tests + SWE-bench manifests (`tests/fail_to_pass.json`, `tests/pass_to_pass.json`), a fractional reward verifier, and **automated validation evidence** (`G0`–`G5` + Harbor `nop=0.0` / `oracle=1.0`). Tasks failing any guardrail are rejected and logged with exact reasons.

> **Target repository:** [`pallets/click`](https://github.com/pallets/click) pinned at release tag `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, `BSD-3-Clause`). Every generated task starts from this unmodified real commit and introduces new features or rule changes (`S2` Rule Mutation + `S3` Extension Points) that do not exist upstream.

## Verified Production Results (`pallets/click` @ `8.5.1`)

All curated task packages, rejected candidates, gate evidence JSONs, Harbor `0.25.0` logs, and offline HTML/Markdown reports are committed directly under [`output/pallets_click/`](output/pallets_click/report/REPORT.md):

| Metric | Verified Result |
|---|---|
| Baseline commit & tests | `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` — **2,434 passing**, 0 failing, 0 flaky (3× Docker) |
| Shipped / Candidates | **8 / 10** (**80% yield**; 2 rejected cleanly at `G0` and `G4`) |
| **Harbor `0.25.0` Verified** | **8 / 8** (`harbor lint` clean, `nop = 0.0`, `oracle = 1.0`) |
| Meaningful Variation | **7 distinct categories** (`C2`, `C5`, `C6`, `C7`, `C8`, `C10`, `C11`), **3 difficulties** (3 easy, 4 medium, 1 hard), **2 strategies** (6 `S2`, 2 `S3`) |
| Instruction Diversity Distance | **0.815 mean** (min `0.685`) |
| **AST Mutation Kill Rate (`G3`)** | **97.2% mean** (min `85.7%`; 6/8 tasks at `100%`) |
| Cost & Token Efficiency | **$0.92 / shipped task** ($7.37 task-level / $7.76 total including planning, 2.18M tokens) |
| **G6 Agent Evaluation (Harbor `0.25.0`, 32 trials, 0 crashes)** | `nop`: **0.000** \| `gemini-3.1-flash-lite`: **25% pass@1 (0.405 mean reward)** \| `gemini-3.8-flash`: **100% pass@1 (1.000)** \| `oracle`: **1.000** |

### G6 Real Coding Agent Evaluation Leaderboard (`terminus-2` via Harbor `0.25.0`)

| Agent / Model | Evaluated | Solved (`1.0`) | Partial (`0 < r < 1`) | Failed (`0.0`) | Pass@1 | Mean Reward | Runtime | Eval Cost |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `nop` (no changes) | 8 | 0 | 0 | 8 | 0% | **0.000** | — | $0.00 |
| `terminus-2` (`vertex_ai/gemini-3.1-flash-lite`) | 8 | 2 | 2 (`0.909`, `0.333`) | 4 | **25%** | **0.405** | 3m 21s | $0.09 |
| `terminus-2` (`vertex_ai/gemini-3.8-flash`) | 8 | 8 | 0 | 0 | **100%** | **1.000** | 16m 23s | $2.59 |
| `oracle` (reference patch) | 8 | 8 | 0 | 0 | 100% | **1.000** | — | $0.00 |

- **Proves solvability & clarity:** `gemini-3.8-flash` independently solved **8 / 8** tasks reading only `instruction.md` (passing all `fail_to_pass` tests and all 2,434+ regression tests; solve times 252 s–626 s).
- **Proves model discrimination & fractional grading:** `gemini-3.1-flash-lite` dropped by **−75 percentage points (`−0.595` mean reward)**, failing on large-file edits (`core.py` / `types.py`), subtle clamp-vs-step interactions (`0.9091` = 10/11 tests), and prefix-ambiguity rules (`0.3333` = 4/12 tests).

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
| `backend/` | FastAPI unified server: benchmark API over `output/`, Harbor `.zip` downloads, Live Engine Lab (`G0`–`G4` smoke, `G3` AST mutator, `G0` safety screener), and bundled React SPA |
| `frontend/` | React + TypeScript inspection console & Live Engine Lab |
| `configs/` | `click_run.yaml`, `default.yaml`, `models.yaml`, `pricing.yaml`, `repos/pallets_click.yaml` |
| `scripts/gcp/` | Reproducible GCP Docker VM creation & Harbor/click baseline scripts |
| `tests/` | Unit & integration tests + bundled fixture repo |
| `output/` | Curated Harbor `0.25.x` task packages, rejected samples, evidence JSON, HTML/MD reports |
| `Dockerfile` | Standardized container image for running Task Factory CLI & Harbor verification |
| `Dockerfile.web` | Multi-stage production web container (React SPA + FastAPI + Live Engine Lab) deployed on Google Cloud Run (`cloudbuild.web.yaml`) |

## Security & Secrets
This repository is public. **Never commit API keys or `.env`.** Credentials live strictly in environment variables or local git-ignored `.env` (see `.env.example`).
