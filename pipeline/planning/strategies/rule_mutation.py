"""S2 Rule Mutation: NEW variants of behaviour that already exists (different limits, rules, orderings,
permissions or workflows). Produces behaviour that cannot be memorised from the public repo."""
from __future__ import annotations

from ...models import Candidate, Strategy
from .llm_common import ask_planner

GUIDANCE = ("Pick behaviour that ALREADY exists in the code and define a changed or extended version of its "
            "rules (e.g. tiered limits instead of one limit, new exemptions, new ordering, new state). The "
            "existing tests for unchanged behaviour must keep passing, so the change must be additive or "
            "opt-in unless you list exactly which old behaviour changes.")


def propose(profile: dict, llm, limit: int, context: str = "", start_index: int = 1) -> list[Candidate]:
    return ask_planner(llm, profile, context, Strategy.RULE_MUTATION, GUIDANCE, limit, start_index)
