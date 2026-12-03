"""C-03: produce candidate task ideas from all sourcing strategies, then safety-screen, dedupe and balance."""
from __future__ import annotations

from ..models import Candidate, RunConfig
from ..validation.safety import screen_candidate
from .dedup import dedupe_candidates
from .strategies import extension_points, feature_removal, git_history, rule_mutation
from .taxonomy import balance


def plan_candidates(profile: dict, cfg: RunConfig, llm=None, context: str = "",
                    strategies: tuple[str, ...] = ("S1", "S2", "S3", "S4")) -> tuple[list[Candidate], dict]:
    """Return (selected candidates, planning stats for the report)."""
    target = max(1, round(cfg.num_tasks * cfg.overgenerate_factor))
    per_llm_strategy = max(1, target // 2)
    cands: list[Candidate] = []
    if "S1" in strategies:
        cands += feature_removal.propose(profile, limit=target)
    if llm is not None and "S2" in strategies:
        cands += rule_mutation.propose(profile, llm, per_llm_strategy, context, start_index=len(cands) + 1)
    if llm is not None and "S3" in strategies:
        cands += extension_points.propose(profile, llm, per_llm_strategy, context, start_index=len(cands) + 1)
    if "S4" in strategies:
        cands += git_history.propose(profile, limit=target)
    proposed = len(cands)
    unsafe = [c.task_id for c in cands if screen_candidate(c)]
    cands = [c for c in cands if c.task_id not in unsafe]  # safety guardrail before spending tokens
    cands, duplicates = dedupe_candidates(cands)
    selected = balance(cands, target, cfg.category_mix)
    stats = {"proposed": proposed, "unsafe_rejected": unsafe, "duplicates_rejected": duplicates,
             "selected": [c.task_id for c in selected]}
    return selected, stats
