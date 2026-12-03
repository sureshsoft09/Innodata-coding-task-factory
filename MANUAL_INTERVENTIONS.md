# Manual interventions log

The rules allow manual fixes to generated output if they are recorded. Every manual change goes here.

| Date | Task / file | What was changed manually | Why |
|---|---|---|---|
| 2026-11-20 | `tests/fixtures/sample_drafts/*` | Three drafts written by hand | Fixtures to test the validation gates before LLM generation exists. They are not part of the generated benchmark. |
| 2026-11-30 | live run 1, `mutate-loan-duration-and-c1-0001` | No change to output; manual review flagged it as unrealistic (premium members borrowing at 0 copies drive stock to -1) | Shipped by all gates including G5. Led to a stricter G5 realism rubric and a planner rule. Generated output was not edited; the pipeline was fixed instead. |
| 2026-12-03 | `output/pallets_click/tasks/*` (all 8 shipped tasks) | No change to generated output; manual spot-check of all 8 `instruction.md`, `solution/patch.diff`, `task.toml`, `fail_to_pass.json`, and Harbor `nop`/`oracle` logs | Confirmed all 8 shipped tasks are realistic, unambiguous, bug-free, pinned to `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`, and Harbor `0.25.0` verified (`nop=0.0`, `oracle=1.0`). Zero manual edits were made to any generated task package. |
