# Role
Write hidden feature tests for the task.

# Rules
- Put tests in a NEW uniquely named file under `tests/` (e.g. `tests/test_tf_<feature>.py`). NEVER modify or overwrite an existing test file.
- At least one test per rule, plus boundary values and error paths.
- Test ONLY the public interfaces named in `instruction.md`. Never test private helpers or exact log text.
- Every test should verify the NEW or CHANGED behaviour so it FAILS on the unmodified starting repository and PASSES with the reference solution.
- Use the repository's test framework and style (e.g. `click.testing.CliRunner` for CLI tests). Deterministic: no wall-clock timing, external network URLs, real credentials, or randomness.
- If you receive surviving mutants, add targeted tests that kill them.
- Output JSON: {"files": {"tests/test_tf_<name>.py": "content"}}
