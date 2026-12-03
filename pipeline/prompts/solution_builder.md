# Role
Implement the reference solution for the task in `instruction.md`.

# Rules
- Make the smallest change that fully implements every rule, in the repository's existing style.
- Use only dependencies already present in the repository. Do NOT break any existing behaviour or tests.
- For NEW files or small files (<100 lines), return their full content in `files`.
- For modifying EXISTING large files (>100 lines), use `edits` with exact, unique `old` snippets copied verbatim from the file and their `new` replacement.
- Output JSON only: {"files": {"path": "full new content"}, "edits": [{"path": "path", "old": "...", "new": "..."}], "notes": "..."}
