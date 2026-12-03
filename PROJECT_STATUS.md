# Project status: Task Factory (Innodata AI Hackathon, Track 1)

**Last updated:** 2026-12-03 | **Submission deadline:** 6 Dec 2026 (morning) | Finalists 7-14 Dec | Demo day 20 Dec

Design reference: `docs/Track1_Coding_Task_Factory_Implementation_Plan.docx` (v1.1) and `ARCHITECTURE.md`.
This file is the single place to see what is done and what is left. Update it at the end of every work session.

---

## 1. Completed milestones

| # | Date | Milestone | Where / evidence |
|---|---|---|---|
| 1 | 18 Nov | Design document v1.0 (problem, architecture, components, gates, roles) | `docs/*.docx` |
| 2 | 18 Nov | Project scaffold: pipeline, MCP servers, FastAPI backend, React dashboard, configs | repo structure |
| 3 | 18 Nov | Fixture repo (library app) + 3 hand-written sample drafts | `tests/fixtures/` |
| 4 | 20 Nov | Design document v1.1 with the organisers' session updates (dates, 3 repos, 3-step check, submission items) | `docs/*.docx` |
| 5 | 20 Nov | Python venv + dependencies; lint clean | `.venv`, `pyproject.toml` |
| 6 | 20 Nov | Validation gates G0-G4 working end to end (smoke run: 2 shipped, 1 rejected at G3) | `python -m pipeline.cli smoke` |
| 7 | 20 Nov | Batched mutation runner (one process for all mutants): 223 s down to 44 s per task | `pipeline/validation/batch_runner.py` |
| 8 | 20 Nov | Safety guardrail (planner + G0) and new categories C11 architecture, C12 performance | `pipeline/validation/safety.py` |
| 9 | 20 Nov | Submission docs: README, ARCHITECTURE, LIMITATIONS, MANUAL_INTERVENTIONS, REUSED_COMPONENTS | repo root |
| 10 | 20 Nov | AI generation: Vertex/LiteLLM/Fake clients, planner S2/S3, spec/solution/test/partial writers, repair loop, G5 reviewer, budget stop | `pipeline/llm/`, `pipeline/generation/` |
| 11 | 20 Nov | Security fix: model-returned file paths like `../x.py` are rejected | `generation/llm_generator.py::_clean_files` |
| 12 | 20 Nov | `git init -b main` | `.git/` |
| 13 | 30 Nov | GCP trial project `taskfactory-innodatahack`: billing linked, Vertex AI API enabled | Cloud Console |
| 14 | 30 Nov | Vertex AI live: `llm-check` OK for `gemini-3.8-flash` and `gemini-3.1-pro-preview` (location `global`) | `configs/models.yaml` |
| 15 | 30 Nov | Fix: pipeline uses `TASKFACTORY_GCP_*` vars (isolated from corporate `GOOGLE_CLOUD_PROJECT`) | `.env`, `pipeline/cli.py` |
| 16 | 30 Nov | Live AI run 1 + manual review; fixes: 429 retry, G1 guard tests, stricter realism review, token cap | `output/sample_repo_live1/` |
| 17 | 30 Nov | Live AI run 2 confirmed the fixes (fewer tokens, fewer repairs, realistic tasks) | `output/sample_repo_live2/` |
| 18 | 30 Nov | Better failure records (real strategy/category, finish_reason in errors) | `pipeline/run.py`, `llm/client.py` |
| 19 | 30 Nov | GCP VM `taskfactory-vm` created; Docker 29.1.3 + `docker-compose-v2` + Harbor `0.25.0` verified | `scripts/gcp/` |
| 20 | 03 Dec | **Full Harbor `0.25.0` compliance:** `schema_version = "1.4"`, 40-char `base_commit`, license, `Dockerfile` cloning `base_commit`, git-applyable `solution/patch.diff`, SWE-bench `fail_to_pass.json` & `pass_to_pass.json`, fractional reward `verify.py`, `G5b_harbor` gate (`harbor lint`, `nop=0.0`, `oracle=1.0`) | `pipeline/packaging/`, `pipeline/evaluation/agent_runner.py` |
| 21 | 03 Dec | **Large-repo scale & safety upgrades:** AST outline (`180k` budget), search-and-replace `edits` + mismatch retry, `parse_json()` embedded-fence bugfix, `TEST_ONLY_PATTERNS` network/credential safety checks, non-root Docker execution (`-u uid:gid`), bounded parallel execution (`max_parallel: 2`), Gemini 3.x pricing in `configs/pricing.yaml` | `pipeline/generation/`, `pipeline/validation/`, `pipeline/utils/executor.py` |
| 22 | 03 Dec | **`pallets/click` tag `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) Docker baseline verified:** `2,434 passing, 0 failing, 0 flaky` (added `less`, skip/xfail handling, spaced parametrized pytest node IDs) | `configs/repos/pallets_click.yaml`, `output/pallets_click/baseline.json` |
| 23 | 03 Dec | **Live Production Run on `pallets/click` completed:** **8 / 10 shipped (`80%` yield), 8 / 8 Harbor `0.25.0` verified (`nop=0.0`, `oracle=1.0`)**, 7 categories, 3 difficulties, `97.2%` mean mutation kill rate, `0.815` diversity distance, `$0.92` / shipped task | `output/pallets_click/` |
| 24 | 03 Dec | **Manual spot-check of all 8 shipped `pallets/click` tasks:** verified instructions, diffs, manifests, and Harbor logs clean (zero manual edits required) | `MANUAL_INTERVENTIONS.md` |
| 25 | 03 Dec | **Root `Dockerfile` verified** (`docker build` + `docker run --rm task-factory smoke` → `SMOKE OK` in 19 s); **React dashboard built cleanly** (`tsc -b && vite build`) + FastAPI verified against `output/pallets_click/` | `Dockerfile`, `frontend/`, `backend/` |
| 26 | 03 Dec | **Public GitHub repo pushed** (`https://github.com/sureshsoft09/Innodata-coding-task-factory`, SSH `main`) with secret scan clean (`0` hits) | GitHub `origin/main` |
| 27 | 03 Dec | **G6 2-Model Real Coding Agent Evaluation via Harbor `0.25.0` (`terminus-2`, 0 exceptions):** `gemini-3.8-flash` **8/8 (100% pass@1, 1.000 mean reward, $2.59, 16m 23s)** vs `gemini-3.1-flash-lite` **2/8 (25% pass@1, 0.405 mean reward, 2 partial [0.9091, 0.3333], $0.09, 3m 21s)** — **+75 pp model discrimination**; integrated into `evidence/`, `REPORT.md`, `index.html`, `metrics.json`, and React dashboard | `output/pallets_click/agent_runs/`, `output/pallets_click/report/` |
| 28 | 03 Dec | **All submission docs finalized** with G6 results and `taskfactory-vm` stopped (`TERMINATED`) to prevent idle billing | repo root & `docs/` |

## 2. Test results (latest)

| Test | What it proves | Result | Date |
|---|---|---|---|
| Full pytest suite on Linux VM (`pytest -q`) | 28 unit tests (incl. packager/fractional verifier & `parse_json` embedded fences) + 2 end-to-end pipeline tests | **30 passed** (31.3 s) | 03 Dec |
| `ruff check .` | lint | **clean** | 03 Dec |
| Root `Dockerfile` smoke (`docker run --rm task-factory smoke`) | standardized judge Docker execution | **SMOKE OK** (19 s) | 03 Dec |
| React dashboard (`cd frontend && npm run build`) | TypeScript + Vite production bundle | **passed** (2.13 s) | 03 Dec |
| FastAPI backend (`backend/api/main.py`) | serves `output/pallets_click/` metrics, tasks, SWE-bench splits, patches | **verified** | 03 Dec |
| **Live Production Run (`pallets/click` @ `8.5.1`)** | End-to-end Docker + Vertex AI + Harbor `0.25.0` (`nop=0.0`, `oracle=1.0`) | **8 / 10 shipped, 8 / 8 Harbor verified** | 03 Dec |

## 3. Live AI runs (`pallets/click` production + fixture runs)

| Run | Repo | Strategies | Shipped | Harbor `0.25.0` | Tokens | Mean kill rate | Cost | Notes |
|---|---|---|---|---|---|---|---|---|
| **Prod** | **`pallets/click` (`8.5.1`)** | **S2, S3** | **8 of 10 (80%)** | **8 / 8 (`nop=0.0`, `oracle=1.0`)** | **2.18M** | **97.2%** | **$7.76 ($0.92/task)** | 7 categories, 3 difficulties, 0.815 diversity; 2 rejected (`G4_partial`, `G0_structure`) |
| Dry run 1 | `pallets/click` (`8.5.1`) | S2, S3 | 3 of 3 (100%) | 3 / 3 | 619k | 97.0% | $2.10 | Preserved on VM (`output/pallets_click_run1`) |
| Fixture 1 | `sample_repo` | S2, S3 | 3 of 4 | n/a | 170k | 96.7% | — | Caught unrealistic task via manual review -> hardened G5 |
| Fixture 2 | `sample_repo` | S1, S2, S3 | 3 of 4 | n/a | 117k | 96.7% | — | Confirmed stricter G5 realism review |

## 4. Cloud resources (project `taskfactory-innodatahack`)

| Resource | Details | Cost | Status |
|---|---|---|---|
| Vertex AI API | Gemini 3.x via location `global` | per token (`$7.76` prod run) | enabled |
| Compute Engine VM `taskfactory-vm` | e2-standard-4, us-central1-a, Ubuntu 24.04, 50 GB, Docker + Harbor `0.25.0` | ~$0.13/h running + ~$5/mo disk | **TERMINATED (stopped)** |

Restart only if needed (e.g., for optional G6 agent eval or live demo recording):
`gcloud compute instances start taskfactory-vm --zone us-central1-a --project taskfactory-innodatahack`

## 5. Official guidelines compliance checklist

Source: `../Innodata AI Hackathon - Participant Submission Process and Guidelines.pdf`.
Chosen compulsory repo: **`pallets/click`** (Python / `pytest` / `BSD-3-Clause`) pinned at verified tag **`8.5.1`** = **`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`**.

| Requirement | Status | Evidence |
|---|---|---|
| Harbor `0.25.x` (`harbor==0.25.*`), Docker, Harbor CLI on PATH | **DONE** | Harbor `0.25.0` verified on VM & in root `Dockerfile` |
| `harbor run -p <task> -a nop -k 1 ...` → reward **0.0** | **DONE** | 8/8 shipped tasks verified (`output/pallets_click/harbor_checks/*__nop.json`) |
| `harbor run -p <task> -a oracle -k 1 ...` → reward **1.0** | **DONE** | 8/8 shipped tasks verified (`output/pallets_click/harbor_checks/*__oracle.json`) |
| Fractional reward (any regression fail → `0.0`; else share of feature tests) | **DONE** | `tests/verify.py` + unit-tested (`0.0 / 0.5 / 1.0 / regression-fail=0.0`) |
| SWE-bench `tests/fail_to_pass.json` & `tests/pass_to_pass.json` | **DONE** | Included in all 8 task packages (guard tests partitioned into `pass_to_pass`) |
| `task.toml` (`schema_version = "1.4"`, 40-char `base_commit`, repo, license) | **DONE** | Verified across all 8 tasks; `harbor lint` 0 errors |
| `environment/Dockerfile` clones & checks out `base_commit` | **DONE** | Verified via Harbor container builds |
| Real unmodified commit; new features only (no upstream features/bug fixes) | **DONE** | `S1` & `S4` disabled; `S2` + `S3` only on `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` |
| At least **5 distinct tasks** from one repo | **DONE** | **8 shipped tasks** across **7 categories**, 3 difficulties, 0.815 diversity |
| Mutation testing (strongly recommended) | **DONE** | Gate `G3` AST mutation testing: **97.2% mean kill rate** |
| Safety guardrails (no exploits, no external network/credentials in tests) | **DONE** | Planner + `G0` 2-layer safety + test-safety screen |
| Standardized Docker environment for judges | **DONE** | Root `Dockerfile` tested (`SMOKE OK`) |
| Full technical docs (model/tool declarations, limitations, manual log) | **DONE** | `README.md`, `ARCHITECTURE.md`, `LIMITATIONS.md`, `MANUAL_INTERVENTIONS.md`, `REUSED_COMPONENTS.md` |

## 6. Remaining submission activities (Target: Morning of 6 Dec)

| # | Priority | Activity | Owner | Target | Status |
|---|---|---|---|---|---|
| 1 | P0 | Push `main` (including curated `output/pallets_click/` + G6 2-model results) to public GitHub repo `https://github.com/sureshsoft09/Innodata-coding-task-factory` | User + Antigravity | 3 Dec | **done** |
| 2 | P1 | Gate `G6`: real coding agent evaluation via Harbor (`terminus-2`: `gemini-3.8-flash` 100% vs `gemini-3.1-flash-lite` 25% / 0.405 mean reward) | User + Antigravity | 3 Dec | **done** |
| 3 | P0 | Download **official Hack2skill PPT template** into `docs/` and populate slides with verified results | User + Antigravity | 4–5 Dec | awaiting template |
| 4 | P0 | Record 5–6 min walkthrough demo video following `docs/DEMO_SCRIPT.md` | User | 5 Dec | script ready |
| 5 | P0 | Submit all 4 deliverables on Hack2skill portal (brief from `docs/PORTAL_SUBMISSION_BRIEF.md`, public GitHub URL, demo video link, official PPT) | User | 6 Dec morning | pending |
| 6 | Ops | Delete/confirm stopped `taskfactory-vm` after submission to avoid GCP charges | User | Post-submit | VM stopped |
