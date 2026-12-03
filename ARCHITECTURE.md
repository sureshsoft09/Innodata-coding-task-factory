# Architecture & Technical Explanation

Full design handbook: `docs/Track1_Coding_Task_Factory_Implementation_Plan.docx`. This document summarizes the implemented architecture, model/tool disclosures, variation strategy, and Harbor `0.25.x` verification pipeline for judges.

## 1. Design Principles
- **Deterministic where possible, LLM only where needed.** Repo ingestion, baseline flakiness detection, AST symbol/outline extraction, patch application, leak detection, safety screening, AST mutation testing, Harbor packaging, and fractional reward verification are all deterministic Python. LLMs are used strictly for task planning, specification writing, reference coding, test/partial generation, clarity/realism review, and targeted repair.
- **Gates, not hope.** Every candidate task must pass **G0–G5 + Harbor G5b (`nop=0.0`, `oracle=1.0`)** before shipping. Rejected candidates are preserved in `output/<repo>/rejected/` with exact failure reasons.
- **Artefact-first & reproducible.** Every stage writes structured JSON/files (`baseline.json`, `repo_profile.json`, `planning.json`, `evidence/*.json`, `report/REPORT.md`, `report/index.html`, `report/metrics.json`).
- **Repo-agnostic via configs & adapters.** Repository settings (`url`, 40-char `base_commit`, `license`, `install_command`) live in `configs/repos/*.yaml`; test runner specifics live behind `pipeline/adapters/`.
- **Sandboxed.** Real repositories (including `pallets/click`) execute inside isolated Docker containers (`--network=none`, CPU/memory caps) during validation and inside Harbor `0.25.x` containers during `nop`/`oracle`/agent grading.

## 2. Target Repository & Unmodified Commit Rule
- **Compulsory repository chosen:** `pallets/click` (Python CLI toolkit, `pytest`, `BSD-3-Clause`).
- **Pinned baseline commit:** Release tag `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), verified clean in Docker (`2434 passed, 24 skipped, 1 xfailed`).
- **Strict task scope compliance:** Every generated task starts from this **unmodified real commit** and introduces **new features or changes to existing behaviour** that do not exist upstream (`S2` Rule Mutation + `S3` Extension Points). `S1` Feature Removal and `S4` Git History are disabled by default on official runs so starting commits are never modified and upstream code is never rebuilt.

## 3. Pipeline Stages (`pipeline/run.py`)
| Stage | Module | Output |
|---|---|---|
| 1. Ingest | `pipeline/ingestion/repo.py` | Pristine checkout at pinned 40-char `base_commit` + base Docker image |
| 2. Baseline | `pipeline/ingestion/baseline.py` | Multi-run baseline (`baseline.json`): stable passing node IDs + flaky test exclusion |
| 3. Analyse | `pipeline/analysis/analyzer.py` + `generation/context.py` | `repo_profile.json` + compact AST class/method/function outline for large files (`src/click/core.py`) |
| 4. Plan | `pipeline/planning/` | `S2` Rule Mutation + `S3` Extension Points across 12 categories (`C1`–`C12`), pre-screened by safety guardrail, deduplicated (Jaccard + file overlap), and category-balanced |
| 5. Generate | `pipeline/generation/llm_generator.py` | `instruction.md`, reference solution (supports exact search-and-replace `edits` for large files + full `files` for new modules), hidden feature tests (`tests/test_tf_*.py`), and `G4` partial solutions |
| 6. Validate & Repair | `pipeline/validation/gates.py` + `generation/repair.py` | Gates `G0`–`G5` + bounded repair loop (max 3 iterations); refreshes `partial_solutions` whenever `solution` is repaired |
| 7. Package (Harbor 0.25.x) | `pipeline/packaging/packager.py` | Harbor `schema_version = "1.4"` task package: `task.toml` (40-char `base_commit`, `license`, `repo_url`), `instruction.md`, `environment/Dockerfile` (clones & checks out `base_commit`), `solution/patch.diff` + `solve.sh` (`git apply`), `tests/fail_to_pass.json`, `tests/pass_to_pass.json`, `tests/verify.py`, `tests/test.sh` |
| 8. Harbor Verify (`G5b`) | `pipeline/evaluation/agent_runner.py` | Runs `harbor lint`, `harbor run -a nop -k 1 --no-delete -y` (asserts reward == `0.0`), and `harbor run -a oracle -k 1 --no-delete -y` (asserts reward == `1.0`) |
| 9. Evaluate (`G6`) & Report | `pipeline/reporting/report.py` | Optional real coding agent evaluation via Harbor; generates `REPORT.md`, `metrics.json`, pairwise diversity score, and offline `index.html` |

## 4. Validation Gates & Anti-Shortcut Guarantees
- **`G0` Structure, Leaks & Safety:** Verifies non-empty instruction/rules/solution/tests, zero solution identifier leaks in starting state (`leak_detector.py`), all tested public interfaces named in `instruction.md`, and 2-layer safety screening (`safety.py`) blocking malicious intent, dangerous code, external network URLs in tests, and live API keys/credentials.
- **`G1` Starting State & Guard Partitioning:** Runs all existing regression tests (must pass) and new feature tests. Any feature test that already passes on the unmodified starting commit (a guard test for unchanged behaviour) is automatically moved to `tests/pass_to_pass.json`, ensuring every test in `tests/fail_to_pass.json` fails on `nop` (reward `0.0`).
- **`G2` Reference Solution:** Applies reference patch and runs full regression + feature test suite $N$ consecutive times (detecting flakiness) and records exact `fail_to_pass` and `pass_to_pass` pytest node IDs.
- **`G3` AST Mutation Testing (`mutation.py` + `batch_runner.py`):** Generates single-change Python AST mutants on changed lines only (comparison boundary swaps, arithmetic/boolean operator flips, constant shifts, `min`/`max`/`any`/`all` swaps, `raise` removal) and runs all mutants in a single Python process (purging workspace modules from `sys.modules` between runs). Requires kill rate $\ge 80\%$.
- **`G4` Partial-Solution Check:** Runs deliberately incomplete reference solutions (each dropping one rule from the spec) and requires every partial solution to fail at least one feature test.
- **`G5` Independent Clarity & Realism Review (`reviewer.py`):** Sees ONLY `instruction.md` and hidden feature tests (never the solution). Rejects any task with untested/unspecified behaviour, critical ambiguity, broken domain invariants, or contrived rules (requires score $\ge 4/5$ and `realistic=true`).
- **`G5b` Harbor `0.25.x` Container Grading:** Verifies `harbor lint`, `nop` reward == `0.0`, and `oracle` reward == `1.0` inside isolated Harbor containers using our fractional verifier (`tests/verify.py`: any `pass_to_pass` failure $\rightarrow$ `0.0`; else `passed_f2p / total_f2p`; handles `ImportError` cleanly as `0.0`, never `null`).

## 5. Task Variation Strategy (Meaningful Variation)
To prevent superficial wording/renaming duplicates:
1. **Two complementary strategies:** `S2` Rule Mutation (extending/altering existing CLI rules, option constraints, precedence, formatting) and `S3` Extension Points (new CLI primitives, parameter types, context hooks, exporters).
2. **12-Category Taxonomy & Balancing:** Candidates are tagged across `C1`–`C12` and balanced round-robin according to `category_mix`.
3. **Near-Duplicate Rejection & Diversity Metric:** Token-Jaccard + target-file overlap deduplication rejects duplicates prior to generation, and `report.py` reports mean pairwise instruction distance across shipped tasks.

## 6. Models, Tools & Development Assistants Declared
Per submission transparency rules, all AI models and tools used are declared below:
- **Pipeline LLM Backend (`pipeline/llm/client.py`):** Google Cloud Vertex AI (`google-genai` SDK via Application Default Credentials; zero API keys stored in code). Configured in `configs/models.yaml`:
  - `planner`, `coder`, `test_writer`, `repair`: `gemini-3.1-pro-preview` (location `global`)
  - `spec_writer`, `reviewer`, `cheap_dev`: `gemini-3.8-flash` (location `global`)
  - Optional multi-provider fallback: `LiteLLM` (`--llm litellm`) and offline deterministic `FakeClient` for tests.
- **Cost & Rate-Limit Controls:** Exponential backoff on 429/5xx, disk prompt cache (`.tf_cache/`), thinking-token accounting (`thoughts_token_count`), JSONL audit log, and hard `budget_usd` + `max_tokens` caps (`configs/pricing.yaml`).
- **Evaluation Framework & Sandboxing:** Harbor `0.25.0` (`harbor==0.25.*`), Docker Engine (`29.1.x`), `pytest`.
- **MCP Servers & Agent Skeleton:** FastMCP servers (`mcp_servers/repo_tools`, `sandbox_exec`, `test_tools`, `harbor_tools`) and Google ADK workflow definitions (`pipeline/agents/factory.py`).
- **Engineering Assistants Used During Development:** Claude (initial design plan, scaffold, live fixture runs, GCP VM bootstrap) and Google Antigravity (Harbor `0.25.x` compliance overhaul, fractional verifier, patch-based editing for `pallets/click`, parallel execution, reporting, and production runs).
