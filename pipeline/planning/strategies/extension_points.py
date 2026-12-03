"""S3 Extension Points: realistic NEW features that fit the repository's existing architecture."""
from __future__ import annotations

from ...models import Candidate, Strategy
from .llm_common import ask_planner

GUIDANCE = ("Propose NEW features a product team would plausibly request next. Each must extend existing "
            "modules/patterns (new function, endpoint, command, rule) and must not already exist.")


def propose(profile: dict, llm, limit: int, context: str = "", start_index: int = 1) -> list[Candidate]:
    return ask_planner(llm, profile, context, Strategy.EXTENSION_POINT, GUIDANCE, limit, start_index)
