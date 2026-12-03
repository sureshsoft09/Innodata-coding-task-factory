"""Shared helper: ask the planner model for candidates and turn its JSON into validated Candidate objects."""
from __future__ import annotations

import json
import re
from pathlib import Path

from ...models import Candidate, Category, Difficulty, Strategy
from ..taxonomy import CATEGORY_DESCRIPTIONS

PROMPT = Path(__file__).resolve().parents[2] / "prompts" / "planner.md"


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:24] or "task"


def profile_summary(profile: dict) -> str:
    lines = []
    for rel, info in profile.get("modules", {}).items():
        syms = ", ".join(s["name"] for s in info["symbols"] if s["public"]) or "-"
        lines.append(f"- {rel} ({info['lines']} lines): {syms}")
    return "Source modules and public symbols:\n" + "\n".join(lines)


def ask_planner(client, profile: dict, context: str, strategy: Strategy, guidance: str, limit: int,
                start_index: int = 1) -> list[Candidate]:
    cats = "\n".join(f"- {c.value}: {d}" for c, d in CATEGORY_DESCRIPTIONS.items())
    user = (f"Strategy: {strategy.value}\n{guidance}\n\nPropose up to {limit} candidates, spread across "
            f"different categories:\n{cats}\n\n{profile_summary(profile)}\n\n{context}")
    data = client.complete_json("planner", PROMPT.read_text(encoding="utf-8"), user, stage=f"planner_{strategy.value}",
                                temperature=0.7)
    out: list[Candidate] = []
    for raw in data.get("candidates", [])[:limit]:
        try:
            rules = [str(r) for r in raw.get("rules", []) if str(r).strip()]
            if not (2 <= len(rules) <= 8):
                continue
            cat = Category(raw.get("category"))
            diff = Difficulty(raw.get("difficulty", "medium"))
        except (ValueError, AttributeError):
            continue  # unknown category/difficulty -> drop rather than guess
        title = str(raw.get("title", "")).strip()
        if not title:
            continue
        num = start_index + len(out)
        out.append(Candidate(
            task_id=f"{_slug(title)}-{cat.value.split('_')[0].lower()}-{num:04d}",
            title=title, strategy=strategy, category=cat, difficulty=diff, rules=rules,
            target_files=[str(f) for f in raw.get("target_files", [])][:6],
            rationale=str(raw.get("rationale", ""))[:500],
        ))
    return out


def candidates_json(cands: list[Candidate]) -> str:
    return json.dumps([c.model_dump(mode="json") for c in cands], indent=2)
