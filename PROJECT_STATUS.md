# Project status: Task Factory (Innodata AI Hackathon, Track 1)

**Last updated:** 2026-11-30 | **Submission deadline:** 6 Dec 2026 (6 days left) | Finalists 7-14 Dec | Demo day 20 Dec

Design reference: `docs/Track1_Coding_Task_Factory_Implementation_Plan.docx` (v1.1).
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
| 12 | 20 Nov | `git init -b main` (**nothing committed yet**) | `.git/` |
| 13 | 30 Nov | GCP trial project `taskfactory-innodatahack`: billing linked, Vertex AI API enabled | Cloud Console |
| 14 | 30 Nov | Vertex AI live: `llm-check` OK for `gemini-3.8-flash` and `gemini-3.1-pro-preview` (location `global`) | `configs/models.yaml` |
| 15 | 30 Nov | Fix: pipeline uses `TASKFACTORY_GCP_*` vars (this laptop's `GOOGLE_CLOUD_PROJECT` points to a Cognizant project) | `.env`, `pipeline/cli.py` |
| 16 | 30 Nov | Live AI run 1 + manual review; fixes: 429 retry, G1 guard tests, stricter realism review, token cap | `output/sample_repo_live1/` |
| 17 | 30 Nov | Live AI run 2 confirmed the fixes (fewer tokens, fewer repairs, realistic tasks) | `output/sample_repo_live2/` |
| 18 | 30 Nov | Better failure records (real strategy/category, finish_reason in errors) | `pipeline/run.py`, `llm/client.py` |
| 19 | 30 Nov | **GCP VM `taskfactory-vm` created; Docker 29.1.3 verified** | `scripts/gcp/create_vm.sh` |

## 2. Test results (latest)

| Test | What it proves | Result | Date |
|---|---|---|---|
| Unit tests (`tests/unit`, 23) | mutation engine, JUnit parsing, leaks, dedup, safety screen, client JSON/retry/budget, path cleaning, reviewer gate | **23 passed** | 30 Nov |
| `test_smoke_pipeline.py` | prepared drafts -> gates -> Harbor packages; weak tests rejected at G3 | **passed** (about 3 min) | 30 Nov |
| `test_ai_pipeline_fake.py` | AI mode with scripted model: planner, safety block, generation, repair, re-validate, G5 | **passed** (about 3 min) | 30 Nov |
| `ruff check .` | lint | **clean** | 30 Nov |
| `pipeline.cli smoke` | deterministic end-to-end run | **SMOKE OK** (2 shipped / 1 rejected) | 20 Nov |
| `pipeline.cli llm-check` | real Vertex AI access | **OK** (flash + pro) | 30 Nov |
| VM boot log | Docker installed and `hello-world` ran | **OK** | 30 Nov |

Not yet tested: anything inside Docker (`executor: docker`), Harbor CLI, the React dashboard, real target repos.

## 3. Live AI runs (sample repo, real Gemini)

| Run | Strategies | Shipped | Tokens | Repairs | Mean kill rate | Notes |
|---|---|---|---|---|---|---|
| 1 | S2, S3 | 3 of 4 | 170k | 3 | 96.7% | 1 lost to a 429 rate limit; 1 unrealistic task found by manual review |
| 2 | S1, S2, S3 | 3 of 4 | 117k | 1 | 96.7% | All reviewed tasks realistic; 1 S1 spec_writer returned no JSON |

USD cost is not computed yet (no Gemini 3.x prices in `configs/pricing.yaml`). Check Billing > Reports.

## 4. Cloud resources (project `taskfactory-innodatahack`)

| Resource | Details | Cost | Status |
|---|---|---|---|
| Vertex AI API | Gemini 3.x via location `global` | per token | enabled |
| Compute Engine VM `taskfactory-vm` | e2-standard-4, us-central1-a, Ubuntu 24.04, 50 GB, Docker | about $0.13/h running + about $5/mo disk | **running** |

Stop when idle: `gcloud compute instances stop taskfactory-vm --zone us-central1-a --project taskfactory-innodatahack`

## 5. Official guidelines (received 30 Nov): gap analysis

Source: `../Innodata AI Hackathon - Participant Submission Process and Guidelines.pdf`.
Repos (choose ONE): **pallets/click** (Python, pytest), colinhacks/zod (TS, vitest), open-source-parsers/jsoncpp (C++, ctest).
**Chosen: pallets/click**, because our pipeline is Python/pytest-native. Candidate base commit: tag `8.5.1` =
`57292a92a56908efe3fd1e5bfaaea4a658181aa8` (still to confirm it builds and all tests pass).

| Requirement | Our status | Change needed |
|---|---|---|
| Harbor **0.25.x** (`pip install "harbor==0.25.*"`), Docker, Harbor CLI on PATH | not installed | install on the VM; validate every task with Harbor |
| Validation: `harbor run -p <task> -a nop -k 1 -o <out> --no-delete -y` -> reward **0.0** | no Harbor gate | add a Harbor nop gate |
| Validation: `harbor run ... -a oracle ...` -> reward **1.0** | no Harbor gate | add a Harbor oracle gate |
| Reward: any regression fails -> 0.0; else share of passing feature tests | `test.sh` writes 1/0 | compute the fractional reward |
| `tests/fail_to_pass.json` and `tests/pass_to_pass.json` (SWE-bench style) | missing | write both lists |
| nop reward must be exactly 0.0 | guard tests would give > 0 | move guard tests into `pass_to_pass`; every `fail_to_pass` test must fail on nop |
| `task.toml`: full 40-char `base_commit`, repository details, **licensing** | partial (commit n/a, no license) | add repo URL, commit, license (click: BSD-3-Clause) |
| `environment/` Dockerfile builds the repo **at the recorded commit** | copies a snapshot | clone and check out `base_commit` in the Dockerfile |
| Tasks start from a **real, unmodified commit**; features **must not exist upstream**; bug fixes out of scope | S1 (feature removal) and S4 (git history) break this | **disable S1 and S4**; use S2 + S3 only |
| **5 distinct tasks** from one repo (behaviour/rules/interactions) | 3 per run on the fixture | target at least 5 shipped, across diverse categories |
| `instruction.md` is the only file visible to the agent | yes | - |
| Tasks run with the repo's own language/test runner | yes (pytest) | - |
| Security tasks only as standard features; no tests needing network or real credentials | safety screen exists | add a network/credentials check on tests |
| Judges run submissions in a **standardised Docker environment** | pipeline runs on the host | add a Dockerfile for the pipeline itself |
| Deliverables: code, sample outputs tagged to the commit, validation evidence (mutation testing recommended), technical explanation (incl. **model choices**, variation strategy), demo video | mostly in place | declare models/tools; sample outputs for click |

## 6. Pending activities (prioritised, updated 30 Nov after the guidelines)

Owner: **You** = needs the user (account, decision, recording); **Claude** = can be done in a session.

| # | Priority | Activity | Owner | Target | Blocked by | Status |
|---|---|---|---|---|---|---|
| 1 | P0 | ~~Email organisers for repos~~: repos and guidelines received | - | - | - | **done** |
| 2 | P0 | First git commit | Claude (your OK) | 30 Nov | - | pending |
| 3 | P0 | Create a **public** GitHub repo and push | You + Claude | 1 Dec | 2 | pending |
| 4 | P0 | VM: copy the project, venv, `pip install "harbor==0.25.*"`, clone click, confirm the base commit builds and all tests pass | Claude | 1 Dec | 3 (or scp) | pending |
| 5 | P0 | Learn the Harbor 0.25 task format on the VM (CLI help, example tasks); align `task.toml`, `test.sh`, reward file path | Claude | 1 Dec | 4 | pending |
| 6 | P0 | Packager changes: Dockerfile clones at `base_commit`; `fail_to_pass.json` / `pass_to_pass.json`; fractional reward; license + repo in `task.toml` | Claude | 1 Dec | 5 | pending |
| 7 | P0 | Pipeline changes: disable S1/S4; guard tests -> `pass_to_pass`; G1 requires all `fail_to_pass` to fail; full 40-char commit | Claude | 1 Dec | - | pending |
| 8 | P0 | New gates: **Harbor nop = 0.0** and **Harbor oracle = 1.0** on every shipped task | Claude | 2 Dec | 5, 6 | pending |
| 9 | P0 | `configs/repos/click.yaml`; live AI run on click -> **at least 5 shipped, diverse** tasks | Claude | 2 Dec | 4-8 | pending |
| 10 | P0 | Dockerfile for the pipeline itself (judges run it in Docker) + README "run with Docker" | Claude | 3 Dec | 4 | pending |
| 11 | P1 | Declare models/tools in ARCHITECTURE.md (Gemini 3.x on Vertex; coding assistant used to build) | Claude | 3 Dec | - | pending |
| 12 | P1 | Test-safety check: reject tests that need network or real credentials | Claude | 2 Dec | - | pending |
| 13 | P1 | Investigate the "no JSON" spec_writer failure (finish_reason now logged) | Claude | 2 Dec | 9 | pending |
| 14 | P1 | Gemini 3.x prices in `configs/pricing.yaml` | You (prices) / Claude | 2 Dec | - | pending |
| 15 | P1 | G6: run one real coding agent via Harbor on the click tasks (difficulty evidence) | Claude | 3 Dec | 9 | pending |
| 16 | P2 | Optional generalisation: dry run on zod or jsoncpp (needs a vitest/ctest adapter) | Claude | 4 Dec | 9 | optional |
| 17 | P1 | Dashboard: `npm install`, run against `output/`, fix issues | Claude | 4 Dec | 9 | pending |
| 18 | P2 | HTML report with charts | Claude | 4 Dec | 9 | optional |
| 19 | P2 | Agentic ADK solution builder (MCP sandbox) | Claude | 3 Dec | 4 | optional |
| 20 | P1 | Design doc v1.2 with the guidelines and actual results | Claude | 4 Dec | 9 | pending |
| 21 | P0 | Demo video: script (Claude), recording (You) | You + Claude | 5 Dec | 9 | pending |
| 22 | P0 | PPT on the **official template**: download (You), content (Claude) | You + Claude | 5 Dec | template | pending |
| 23 | P0 | Portal: prototype brief + tech stack | You (Claude drafts) | 5 Dec | - | pending |
| 24 | P0 | Final checks: secret scan, clean repo, sample click tasks committed, README run-through in Docker | Claude | 5 Dec | 9 | pending |
| 25 | P0 | **Submit on the portal** (morning of 6 Dec) | You | 6 Dec | all P0 | pending |
| - | ongoing | Stop the VM when not in use | You | daily | - | ongoing |

## 6b. Known gaps and risks

- The Harbor 0.25 format details are not verified yet (no Harbor run so far). This is the highest technical risk, so tackle it first.
- click's own test suite must pass in our Docker image at the chosen tag.
- `gemini-3.1-pro-preview` is a preview model and may have lower rate limits. Switch to a stable model if 429s persist.
- The G5 realism review is model-based. Keep spot-checking shipped tasks by hand and log findings in `MANUAL_INTERVENTIONS.md`.
- This laptop: about 6 s per Python process start (endpoint scanning). Use the VM for long runs.

## 7. Key decisions

| Date | Decision | Why |
|---|---|---|
| 18 Nov | Track 1 | Better fit for software-engineering skills; validity can be proven objectively |
| 18 Nov | Gates + mutation testing as the core differentiator | Validity (25%) and "tests AI can't shortcut" |
| 20 Nov | Build on 1 official repo, run on all 3 (revised 30 Nov: one repo is compulsory; others optional) | Generalisation proof for the Implementation score |
| 30 Nov | Vertex AI (Gemini) on a personal GCP trial project, not the company account | Clean separation from corporate resources |
| 30 Nov | G1 guard tests allowed (>= 50% of feature tests must fail before the change) | Rule-mutation tasks naturally include unchanged-behaviour tests |
| 30 Nov | GCP VM for Docker instead of Docker Desktop on the laptop | Corporate laptop has no Docker; Linux avoids the process-start slowdown |
| 30 Nov | Repo: **pallets/click** (Python/pytest), candidate tag 8.5.1 | Pipeline is Python/pytest-native; least adaptation risk |
| 30 Nov | Drop S1 feature removal and S4 git history | Guidelines: tasks start from an unmodified real commit and features must not exist upstream |

## 8. Organisers' information (from the explainer session)
- 3 repositories (pick 1) + validation template: **received 30 Nov** (see section 5).
- Package = metadata (TOML/JSON) + `instruction.md` + `solution/` with a `.diff` + `tests/`.
- Judges' 3-step check: original + existing tests PASS; original + solution + all tests PASS; original + feature tests FAIL.
- AI-generated solutions allowed; automated verification encouraged; safety guardrails earn bonus credit.
- Submission: portal brief + tech stack, **public GitHub repo**, demo video, **official PPT template**.
- Study: SWE-bench, SWE-bench Verified, LiveCodeBench.
