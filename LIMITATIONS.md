# Known limitations (kept honest and up to date)

- **Mutation testing is not proof of completeness.** It shows the tests catch our classes of single-change
  bugs. It cannot show they catch every wrong implementation. Some mutants are *equivalent* (they behave
  identically), which lowers the kill rate without meaning the tests are weak.
- **G3 currently mutates Python only.** Other languages need a mutator in their adapter.
- **LLM-written solutions and tests can share blind spots.** Mitigations: mutation testing, partial
  solutions and an independent reviewer model. These reduce the risk but cannot eliminate it.
- **Feature-removal tasks (S1) may be in public training data** if the repository is public. That can make
  them easier for agents. Rule-mutation tasks (S2) create new behaviour to counter this.
- **The safety screen is rule-based.** It can miss cleverly worded requests and can flag benign code (e.g. a
  legitimate HTTP client feature). Flagged tasks are rejected, not silently changed.
- **Difficulty calibration uses a limited number of agent runs** because of credit limits.
- **The `local` executor runs code on the host.** It is used only for the bundled fixture. Real repositories
  require Docker.
- **The Harbor field names and reward path are based on public documentation** and marked [VERIFY] until the
  official validation template is released.
- **Realism is judged by a model.** In the first live run, G5 passed a task with an unrealistic rule
  (negative book copies). We found it by manual review and tightened the reviewer prompt (domain invariants,
  contrived rules, security weakening). A model reviewer can still miss these, so we spot-check samples by hand
  and log findings in MANUAL_INTERVENTIONS.md.
- **Guard tests**: G1 requires at least 50% of feature tests to fail before the change (configurable). The
  rest may pass before the change, because they protect unchanged behaviour in rule-mutation tasks.
- **Cost estimates need prices.** Token counts (including thinking tokens) are always recorded. USD estimates
  are only shown for models listed in `configs/pricing.yaml`. A hard `max_tokens` cap works regardless.
- The solution builder is single-shot (it sees the relevant files and returns full file contents), not an
  agent that edits and runs tests itself. Failing tests reach it through the repair loop instead. An agentic
  ADK builder using the MCP sandbox tools is planned (`pipeline/agents/factory.py`).
- The G5 reviewer defaults to the same model family as the generators. Switch `reviewer` in
  `configs/models.yaml` to a different family when one is available.
