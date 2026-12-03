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
    --llm vertex --tasks 8 --strategies S2,S3
  ```
- **Highlight on screen:**
  1. Unmodified real commit `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (tag `8.5.1`) checked out and baseline verified (`2,434 passed, 0 failing, 0 flaky` across 3 Docker runs).
  2. AST outline & planner generating 18 diverse S2/S3 candidates across categories (plus safety screen blocking unsafe ideas before spending tokens).
  3. Patch-based generation (`edits` on `src/click/core.py`, `types.py`, `termui.py`, `shell_completion.py`), `G0`–`G5b` + repair loop running in parallel (`max_parallel=2`).

## Segment 3 — Inside One Shipped Harbor `0.25.x` Task (2:10 – 3:30)
- **Visual:** Split view (React Dashboard + Terminal running Harbor `0.25.0`).
- **Walk through `add-step-validation-to-i-c2-0001` (or `refactor-type-conversion-c11-0018`):**
  1. `task.toml` (`schema_version = "1.4"`, full 40-char `base_commit`, `license = "BSD-3-Clause"`).
  2. `instruction.md` (clear numbered rules, exact public interfaces, examples, out-of-scope—the ONLY file visible to the evaluated agent).
  3. `solution/patch.diff` (clean 40-line git-applyable unified diff) + `tests/fail_to_pass.json` (`11` feature tests) & `tests/pass_to_pass.json` (`2,435` regression + guard tests) + fractional reward `tests/verify.py`.
  4. **Run official Harbor grading commands live:**
     ```bash
     harbor run -p output/pallets_click/tasks/add-step-validation-to-i-c2-0001 -a nop    -k 1 -o /tmp/demo_nop    --no-delete -y  # -> reward 0.0
     harbor run -p output/pallets_click/tasks/add-step-validation-to-i-c2-0001 -a oracle -k 1 -o /tmp/demo_oracle --no-delete -y  # -> reward 1.0
     ```

## Segment 4 — Why Agents Can't Shortcut: Mutation Testing, Rejected Tasks & Safety (3:30 – 4:40)
- **Visual:** Offline `output/pallets_click/report/index.html` and React Dashboard (`http://localhost:5173`).
- **Highlight:**
  1. **G3 AST Mutation Testing:** Show **`97.2%` mean kill rate** across all 8 shipped tasks (6/8 at `100%`) — and point out the single surviving mutant in `support-unambiguous-part-c5-0002` (`>` → `>=` on `elif len(matches) > 1:` after `len(matches) == 1` already returned), a textbook equivalent mutant.
  2. **G4 Partial Solutions & Real Rejections:** Open rejected candidate `preserve-explicit-newlin-c4-0005` — passed `G0`–`G3` and `G5`, yet **rejected at `G4`** because partial `no_param` slipped through the hidden tests! Also show `add-ema-smoothing-to-pro-c1-0003` transparently rejected at `G0` by our conservative safety screen.
  3. **Safety Guardrail:** Show test-safety + solution-safety checks blocking network calls, exploits, and secrets deterministically.

## Segment 5 — Metrics, Variation & Honest Limitations (4:40 – 5:45)
- **Visual:** Summary metrics table from `output/pallets_click/report/REPORT.md` + `LIMITATIONS.md`.
- **Call out the exact verified numbers:**
  - **Yield & Verification:** **`8 / 10` shipped (`80%` yield)**; **`8 / 8` Harbor `0.25.0` verified** (`nop = 0.0`, `oracle = 1.0`).
  - **Meaningful Variation:** **7 distinct categories** (`C2`, `C5`, `C6`, `C7`, `C8`, `C10`, `C11`), **3 difficulty tiers** (`3 easy`, `4 medium`, `1 hard`), **2 strategies** (`6 S2`, `2 S3`), mean pairwise instruction diversity distance **`0.815`** (min `0.685`).
  - **G6 Real Coding Agent Evaluation (Harbor `0.25.0`, 32 trials, 0 exceptions):**
    - `terminus-2` (`gemini-3.1-flash-lite`): **25% pass@1 (`0.405` mean reward)** — 2 solved, 2 partial (`0.9091` on `IntRange` clamp/step interaction, `0.3333` on `Choice` prefix ambiguity), 4 failed (`$0.09`, `3m 21s`).
    - `terminus-2` (`gemini-3.8-flash`): **100% pass@1 (`1.000` mean reward)** — all 8/8 solved from scratch reading only `instruction.md` (`$2.59`, `16m 23s`, `252s`–`626s`).
    - **+75 percentage point model separation** + live proof of fractional reward grading & 100% task solvability!
  - **Efficiency:** **`$0.92` / shipped task** (`$7.37` task-level / `$7.76` total including planning, `2.18M` tokens, under `$12.00` cap).
  - **Honesty close:** State limitations transparently (`LIMITATIONS.md`: Python-only G3 mutation, equivalent mutants, conservative file-level safety scan, single-repo scope) and point to `MANUAL_INTERVENTIONS.md` (zero manual edits to shipped packages) and `REUSED_COMPONENTS.md`.
