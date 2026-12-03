# Manual interventions log

The rules allow manual fixes to generated output if they are recorded. Every manual change goes here.

| Date | Task / file | What was changed manually | Why |
|---|---|---|---|
| 2026-11-20 | `tests/fixtures/sample_drafts/*` | Three drafts written by hand | Fixtures to test the validation gates before LLM generation exists. They are not part of the generated benchmark. |
| 2026-11-30 | live run 1, `mutate-loan-duration-and-c1-0001` | No change to output; manual review flagged it as unrealistic (premium members borrowing at 0 copies drive stock to -1) | Shipped by all gates including G5. Led to a stricter G5 realism rubric and a planner rule. Generated output was not edited; the pipeline was fixed instead. |
