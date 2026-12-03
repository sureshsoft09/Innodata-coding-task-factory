"""Reject near-duplicate candidates.

Current version: token Jaccard similarity on title + rules, plus target-file overlap.
TODO(P2-6): switch to embedding similarity via the LLM gateway.
"""
from __future__ import annotations

import re

from ..models import Candidate


def _tokens(c: Candidate) -> set[str]:
    text = " ".join([c.title, *c.rules]).lower()
    return set(re.findall(r"[a-z0-9]+", text))


def similarity(a: Candidate, b: Candidate) -> float:
    ta, tb = _tokens(a), _tokens(b)
    text_sim = len(ta & tb) / max(1, len(ta | tb))
    fa, fb = set(a.target_files), set(b.target_files)
    file_sim = len(fa & fb) / max(1, len(fa | fb)) if (fa or fb) else 0.0
    return 0.7 * text_sim + 0.3 * file_sim


def dedupe_candidates(cands: list[Candidate], threshold: float = 0.6) -> tuple[list[Candidate], list[str]]:
    kept: list[Candidate] = []
    dropped: list[str] = []
    for c in cands:
        if any(similarity(c, k) >= threshold for k in kept):
            dropped.append(c.task_id)
        else:
            kept.append(c)
    return kept, dropped
