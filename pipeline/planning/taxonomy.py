"""Task taxonomy + balancing so the final task set covers many kinds of behaviour (Variation criterion)."""
from __future__ import annotations

from collections import defaultdict

from ..models import Candidate, Category

CATEGORY_DESCRIPTIONS: dict[Category, str] = {
    Category.BUSINESS_RULE: "Business rule / calculation with several interacting rules and limits.",
    Category.VALIDATION: "Input validation and error handling with specific error types/messages.",
    Category.API_OR_CLI: "New API endpoint or CLI command following existing patterns.",
    Category.TRANSFORMATION: "Data transformation / import / export with exact format rules.",
    Category.SEARCH_FILTER_SORT: "Search, filtering, sorting, pagination with precise ordering rules.",
    Category.STATE_MACHINE: "Workflow / state machine with legal and illegal transitions.",
    Category.PERMISSIONS: "Access control rules by role / ownership.",
    Category.CONFIGURATION: "Configurable behaviour via settings or feature flags.",
    Category.CROSS_MODULE: "A change that must coordinate several modules.",
    Category.CACHING: "Caching / memoisation with correct invalidation.",
    Category.ARCHITECTURE: "Behaviour-preserving restructuring that enables a new extension point "
                           "(e.g. introduce a strategy/plugin interface and a second implementation).",
    Category.PERFORMANCE: "Measurable efficiency requirement checked by tests (e.g. batching, indexing, "
                          "complexity bound via call counting) - never wall-clock timing.",
}


def balance(candidates: list[Candidate], target: int, mix: dict[str, float]) -> list[Candidate]:
    """Pick up to `target` candidates, round-robin across categories weighted by `mix`."""
    if not mix:
        return candidates[:target]
    total = sum(mix.values()) or 1.0
    quota = {k: max(1, round(target * v / total)) for k, v in mix.items()}
    by_cat: dict[str, list[Candidate]] = defaultdict(list)
    for c in candidates:
        by_cat[c.category.value].append(c)
    picked: list[Candidate] = []
    while len(picked) < target and any(by_cat.values()):
        progressed = False
        for cat in list(by_cat):
            if by_cat[cat] and quota.get(cat, 1) > 0 and len(picked) < target:
                picked.append(by_cat[cat].pop(0))
                quota[cat] = quota.get(cat, 1) - 1
                progressed = True
        if not progressed:  # quotas exhausted: fill with whatever is left
            for cat in by_cat:
                while by_cat[cat] and len(picked) < target:
                    picked.append(by_cat[cat].pop(0))
    return picked
