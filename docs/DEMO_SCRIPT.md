# Demo Video Script (5–6 Minutes) — Task Factory (Innodata AI Hackathon, Track 1)

**Goal:** Show a working, reusable **factory** that turns `pallets/click` (@ release tag `8.5.1`, commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`) into verified, Harbor `0.25.x`-compliant feature-development tasks that frontier coding agents cannot shortcut.

---

## Segment 1 — The Problem & Core Idea (0:00 – 0:50)
- **Visual:** Architecture slide (official Hack2skill PPT template) showing naive LLM task generation vs. Task Factory's gated pipeline.
- **Narration:**
  - *"AI labs need fresh, contamination-free coding benchmarks—not static public issues models have memorized."*
  - *"Naive prompting fails: tests pass without the feature, fail to catch wrong implementations, or leak answers."*
  - *"Task Factory solves this by separating generation from deterministic verification: we generate diverse candidates across S2 Rule Mutation and S3 Extension Points spanning 12 behavioral categories, then ship ONLY tasks that pass our 7 automated validation gates—including AST mutation testing, partial-solution checks, a skeptical clarity reviewer, and live Harbor 0.25 container grading (`nop = 0.0`, `oracle = 1.0`)."*

## Segment 2 — Live Pipeline Run on `pallets/click` (0:50 – 2:10)
- **Visual:** Terminal running on Linux Docker VM (or clean Docker container):
  ```bash
  python -m pipeline.cli run \
    --repo configs/repos/pallets_click.yaml \
    --config configs/click_run.yaml \
    --llm vertex --tasks 6 --strategies S2,S3
  ```
- **Highlight on screen:**
  1. Unmodified real commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` checked out and baseline verified (`2434 passed` across 3 runs, flaky excluded).
  2. AST outline & planner generating diverse S2/S3 candidates across categories (plus safety screen blocking unsafe ideas before spending tokens).
  3. Patch-based generation (`edits` on `src/click/*.py`), `G0`–`G5` + repair loop fixing a weak test or edge case live.

## Segment 3 — Inside One Shipped Harbor `0.25.x` Task (2:10 – 3:30)
- **Visual:** Split view (React Dashboard + Terminal running Harbor `0.25.0`).
- **Walk through one shipped `pallets/click` task:**
  1. `task.toml` (`schema_version = "1.4"`, full 40-char `base_commit`, `license = "BSD-3-Clause"`).
  2. `instruction.md` (clear numbered rules, exact public interfaces, examples, out-of-scope—the ONLY file visible to the evaluated agent).
  3. `solution/patch.diff` (clean git-applyable unified diff) + `tests/fail_to_pass.json` & `tests/pass_to_pass.json` + fractional reward `verify.py`.
  4. **Run official Harbor grading commands live:**
     ```bash
     harbor run -p output/pallets_click/tasks/<task_id> -a nop    -k 1 -o /tmp/demo_nop    --no-delete -y  # -> reward 0.0
     harbor run -p output/pallets_click/tasks/<task_id> -a oracle -k 1 -o /tmp/demo_oracle --no-delete -y  # -> reward 1.0
     ```

## Segment 4 — Why Agents Can't Shortcut: Mutation Testing, Rejected Tasks & Safety (3:30 – 4:40)
- **Visual:** Offline `output/pallets_click/report/index.html` and React Dashboard (`http://localhost:5173`).
- **Highlight:**
  1. **G3 AST Mutation Testing:** Show a shipped task's mutation kill rate ($\ge 80\%$) AND show a **rejected task** (e.g., `isbn-c2-0002` at 71% kill rate or a rejected `click` candidate) proving the gates genuinely reject weak tests instead of shipping everything.
  2. **G4 Partial Solutions:** Show every rule-dropped partial solution caught by hidden tests.
  3. **Safety Guardrail:** Show malicious/unsafe intent or network-dependent tests automatically blocked at planner & `G0`.

## Segment 5 — Metrics, Variation, Agent Eval & Honest Limitations (4:40 – 5:45)
- **Visual:** Summary metrics table from `output/pallets_click/report/REPORT.md` + `LIMITATIONS.md`.
- **Call out the exact final numbers:**
  - Yield funnel (`shipped / candidates`, rejected-at-gate breakdown).
  - Meaningful variation: number of shipped tasks ($\ge 5$), categories covered, S2 vs. S3 mix, mean pairwise instruction diversity distance.
  - Token usage & estimated USD cost per shipped task (budget-capped).
  - `G6` coding agent pass rates (if evaluated).
  - **Honesty close:** State limitations transparently (Python-only G3 mutation, equivalent mutants, rule-based safety, single-repo scope) and point to `MANUAL_INTERVENTIONS.md` and `REUSED_COMPONENTS.md`.
