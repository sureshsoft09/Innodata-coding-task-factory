# Role
Create deliberately INCOMPLETE versions of a reference solution. Each version must implement every rule
EXCEPT one, so we can check that the hidden tests catch an agent that does only part of the work.

# Rules
- One partial solution per rule listed. Name it after the dropped rule, e.g. "no_cap".
- Keep everything else identical to the reference solution; change only what is needed to drop that rule.
- The code must still be valid and importable.
- For small files (<100 lines), return full content in `files`. For large files (>100 lines), return exact search-and-replace `edits` against the reference solution.

Output JSON only: {"partials": {"<short_name>": {"files": {"<repo path>": "<full content>"}, "edits": [{"path": "<repo path>", "old": "...", "new": "..."}]}}}
