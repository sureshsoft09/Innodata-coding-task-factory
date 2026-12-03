"""S1 Feature Removal: find self-contained, well-tested modules that can be removed and rebuilt.

A module qualifies when every public symbol is only used by tests (not by other modules) and it has
dedicated test files. The original code becomes the reference solution; its tests become feature tests.
TODO(P2-5): function-level removal (not just whole modules), coverage-based test mapping, LLM-written
instruction + extra edge-case tests via generation/.
"""
from __future__ import annotations

import re

from ...models import Candidate, Category, Difficulty, Strategy


def propose(profile: dict, limit: int) -> list[Candidate]:
    modules: dict = profile.get("modules", {})
    out: list[Candidate] = []
    for rel, info in modules.items():
        public = [s for s in info["symbols"] if s["public"]]
        if not public or rel.endswith("__init__.py"):
            continue
        tests = sorted({t for s in public for t in s.get("tested_by", [])})
        if not tests:
            continue
        # skip modules that other source modules depend on (removing them would break the build)
        stem = rel.rsplit("/", 1)[-1].removesuffix(".py")
        if any(re.search(rf"\b{re.escape(stem)}\b", other) for other in _imports_of_others(profile, rel)):
            continue
        # only remove test files that are dedicated to this module
        dedicated = [t for t in tests if stem in t]
        if not dedicated:
            continue
        lines = info["lines"]
        out.append(Candidate(
            task_id=f"s1-{stem}-{len(out) + 1:04d}",
            title=f"Re-implement module {rel}",
            strategy=Strategy.FEATURE_REMOVAL,
            category=Category.SEARCH_FILTER_SORT if "search" in stem else Category.BUSINESS_RULE,  # TODO: LLM classify
            difficulty=Difficulty.EASY if lines < 40 else Difficulty.MEDIUM if lines < 150 else Difficulty.HARD,
            rules=[f"Provide public symbol `{s['name']}`" for s in public],
            target_files=[rel],
            remove_from_repo=[rel, *dedicated],
            rationale="Self-contained module with dedicated tests (auto-detected).",
        ))
        if len(out) >= limit:
            break
    return out


def _imports_of_others(profile: dict, rel: str) -> list[str]:
    # The profile does not store imports yet; analyzer TODO. Returning [] keeps this permissive.
    return []
