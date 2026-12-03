"""Repair loop step: turn a failed gate into feedback, ask the repair model for a minimal fix, apply it."""
from __future__ import annotations

import json

from ..llm.client import LLMClient
from ..models import GateResult, GateStatus, TaskDraft
from .llm_generator import _clean_files, prompt


def failure_feedback(gates: list[GateResult]) -> str:
    failed = [g for g in gates if g.status == GateStatus.FAIL]
    parts = []
    for g in failed:
        details = {k: v for k, v in g.details.items() if k in (
            "problems", "leaks", "safety", "regression_broken", "feature_already_passing", "feature_fail_ratio",
            "survivors", "partials", "unspecified_tested_behaviours", "ambiguities", "realism_issues")}
        if g.gate == "G2_reference":
            details["last_run"] = (g.details.get("runs") or [{}])[-1]
        parts.append(f"{g.gate}: {g.summary}\n{json.dumps(details, indent=2)[:6000]}")
    return "\n\n".join(parts)


def repair_draft(draft: TaskDraft, gates: list[GateResult], client: LLMClient) -> tuple[TaskDraft, str]:
    """Returns (new draft, action). action == 'reject' means the model judged the task unfixable."""
    files = {**{f"[solution] {k}": v for k, v in draft.solution_files.items()},
             **{f"[tests] {k}": v for k, v in draft.feature_test_files.items()}}
    user = (f"Instruction:\n{draft.instruction}\n\nRules:\n{json.dumps(draft.candidate.rules, indent=2)}\n\n"
            + "\n".join(f"=== {k} ===\n{v}" for k, v in files.items())
            + f"\n\nFailed gates:\n{failure_feedback(gates)}\n\n"
            "Return JSON: {\"target\": \"instruction|solution|tests|reject\", \"instruction\": \"<full new text, "
            "only if target is instruction>\", \"files\": {\"<repo path>\": \"<FULL content>\"}, \"reason\": \"...\"}")
    data = client.complete_json("repair", prompt("repair"), user, task_id=draft.candidate.task_id, stage="repair")
    target = str(data.get("target", "reject"))
    upd = draft.model_copy(deep=True)
    if target == "instruction" and data.get("instruction"):
        upd.instruction = str(data["instruction"]).strip() + "\n"
    elif target == "solution":
        upd.solution_files = {**upd.solution_files, **_clean_files(data.get("files"), tests=False)}
    elif target == "tests":
        upd.feature_test_files = {**upd.feature_test_files, **_clean_files(data.get("files"), tests=True)}
    else:
        return draft, "reject"
    return upd, target
