# Hack2skill Portal Submission Brief — Task Factory (Track 1)

## Challenge Track
**Track 1: Coding Task Factory**

## Target Repository (Compulsory)
- **Repository:** `https://github.com/pallets/click` (Python CLI toolkit, `pytest`, `BSD-3-Clause`)
- **Verified Base Commit:** Release tag `8.5.1` (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) — all 2,434 baseline tests pass inside Docker.

## Prototype Brief (Ready to Paste on Portal)
**Task Factory** is a reusable, automated task-generation and verification factory that converts a real, pinned software repository into fresh, cheat-proof, Harbor `0.25.x`-compliant feature-development benchmarks for evaluating AI coding agents.

Unlike naive LLM prompting—which frequently produces unrunnable patches, weak tests that pass without the feature, or superficial duplicates—Task Factory separates LLM generation from **deterministic, container-isolated verification**:
1. **Multi-Strategy, Taxonomy-Balanced Planning:** Generates new features and behavioral rule changes (`S2` Rule Mutation + `S3` Extension Points) starting strictly from an unmodified release commit (`cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`), spread across 12 engineering categories (`C1`–`C12`), pre-screened by a safety guardrail, deduplicated, and balanced for meaningful behavioral variation.
2. **Large-Codebase Patch Generation:** Extracts a compact AST class/method/function outline and generates exact search-and-replace `edits` (plus new modules) so large real-world files like `src/click/core.py` are modified cleanly without truncation.
3. **7-Gate Automated Quality Funnel (`G0`–`G5b`) + Repair Loop:**
   - **G0:** Structure, zero solution leaks, public interface coverage, and 2-layer safety/test-safety screen (blocks exploits, shell/network calls, and real credentials).
   - **G1:** Starting-state regression safety + automatic partitioning of guard tests into `pass_to_pass.json` so `fail_to_pass.json` guarantees `nop = 0.0`.
   - **G2:** Reference patch passes full regression + feature suites across 3 consecutive runs (zero flakiness) and records exact SWE-bench `fail_to_pass.json` / `pass_to_pass.json` node IDs.
   - **G3 (AST Mutation Testing):** Generates single-change Python AST mutants on modified lines and runs them via a single-process batched runner; rejects tasks below 80% kill rate.
   - **G4 (Partial Solutions):** Drops one rule at a time to verify hidden tests reject incomplete implementations.
   - **G5 (Independent Clarity & Realism Reviewer):** Reviews `instruction.md` vs. hidden tests (never seeing the solution) to block unspecified tested behaviors and unrealistic rules.
   - **G5b (Harbor `0.25.x` Container Grading):** Packages every task in Harbor `schema_version = "1.4"` format with a fractional reward verifier (`verify.py`) and runs `harbor lint`, `harbor run -a nop` (asserts reward `0.0`), and `harbor run -a oracle` (asserts reward `1.0`).
4. **Full Transparency & Inspectability:** Preserves rejected candidates with exact failure reasons, logs token/USD cost per task with hard budget stops, tracks manual interventions, and ships an offline HTML report + interactive React/FastAPI inspection dashboard + standardized pipeline `Dockerfile`.

## Technology Stack
- **Core Pipeline:** Python 3.12, Pydantic v2, Jinja2, PyYAML, `ast`, `pytest`
- **Task Interface & Sandboxing:** Harbor `0.25.0` (`harbor==0.25.*`), Docker Engine, GCP Compute Engine Linux VM
- **AI / Models:** Google Cloud Vertex AI (`google-genai` SDK via ADC: `gemini-3.1-pro-preview`, `gemini-3.8-flash`), optional LiteLLM gateway, Google ADK + FastMCP tool servers (`repo-tools`, `sandbox-exec`, `test-tools`, `harbor-tools`)
- **Inspection Dashboard & Reporting:** FastAPI, Uvicorn, React 18, TypeScript, Vite, static offline HTML/Markdown reports

## Verified Production Results (`pallets/click` @ `8.5.1`)
- **Baseline:** `2,434` passing pytest nodes (`0` failing, `0` flaky across 3 Docker runs) at commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`.
- **Yield & Harbor Grading:** **`8 / 10` shipped (`80%` yield)**; **`8 / 8` Harbor `0.25.0` verified** (`harbor lint` clean, `nop = 0.0`, `oracle = 1.0`).
- **Proof of Gate Filtering:** `2` candidates cleanly rejected with full evidence — `preserve-explicit-newlin-c4-0005` caught at `G4` (partial solution passed hidden tests) and `add-ema-smoothing-to-pro-c1-0003` caught at `G0` (conservative safety screen).
- **Meaningful Variation:** **7 distinct categories** (`C2`, `C5`, `C6`, `C7`, `C8`, `C10`, `C11`), **3 difficulty tiers** (`3 easy`, `4 medium`, `1 hard`), **2 non-history strategies** (`6 S2`, `2 S3`), mean pairwise instruction diversity distance **`0.815`** (min `0.685`).
- **Test Strength:** Mean AST mutation kill rate **`97.2%`** (min **`85.7%`**, 6/8 tasks at **`100%`**); 100% of partial solutions caught across all shipped tasks; all shipped tasks scored `5/5` on independent `G5` clarity/realism review.
- **Cost Efficiency:** **`$0.92` per shipped task** (`$7.37` task-level / `$7.76` total including planning, `2.18M` tokens, well within `$12.00` budget cap).
- **G6 Real Coding Agent Evaluation (Harbor `0.25.0`, 32/32 trials with 0 exceptions):**
  - `nop` baseline: **`0.000`** (`0/8`)
  - `terminus-2` (`vertex_ai/gemini-3.1-flash-lite`): **`25%` pass@1 / `0.405` mean reward** (`2` solved, `2` partial [`0.9091`, `0.3333`], `4` failed; `$0.09`, `3m 21s`)
  - `terminus-2` (`vertex_ai/gemini-3.8-flash`): **`100%` pass@1 / `1.000` mean reward** (`8/8` solved from scratch reading only `instruction.md`; `$2.59`, `16m 23s`, solve range `252s`–`626s`)
  - `oracle` reference patch: **`1.000`** (`8/8`)
  - Demonstrates **+75 percentage point (`+0.595` reward) frontier-vs-lite separation**, live fractional reward scoring, and 100% task solvability.
