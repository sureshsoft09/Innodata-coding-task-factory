"""S4 Git-History Mining (optional): turn past feature commits into tasks.

TODO(stretch): walk `git log`, pick commits that add tests + source, reset to parent, use the diff as
the reference solution. Returns [] until implemented so the planner keeps working.
"""
from __future__ import annotations

from ...models import Candidate


def propose(profile: dict, limit: int) -> list[Candidate]:
    return []
