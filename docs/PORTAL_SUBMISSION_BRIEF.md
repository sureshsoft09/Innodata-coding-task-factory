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
