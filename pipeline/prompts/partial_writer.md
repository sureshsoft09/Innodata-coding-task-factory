# Role
Create deliberately INCOMPLETE versions of a reference solution. Each version must implement every rule
EXCEPT one, so we can check that the hidden tests catch an agent that does only part of the work.

# Rules
- One partial solution per rule listed. Name it after the dropped rule, e.g. "no_cap".
- Keep everything else identical to the reference solution; change only what is needed to drop that rule.
- The code must still be valid and importable.
- Return the FULL content of each changed file.

Output JSON only: {"partials": {"<short_name>": {"<repo path>": "<full file content>"}}}
