"""Repair loop step: turn a failed gate into feedback, ask the repair model for a minimal fix, apply it."""
from __future__ import annotations

import json

from ..llm.client import LLMClient
from ..models import GateResult, GateStatus, TaskDraft
from .llm_generator import _solution_summary, apply_model_changes, prompt


def failure_feedback(gates: list[GateResult]) -> str:
    failed = [g for g in gates if g.status == GateStatus.FAIL]
    parts = []
    for g in failed:
        details = {k: v for k, v in g.details.items() if k in (
            "problems", "leaks", "safety", "regression_broken", "feature_already_passing", "feature_fail_ratio",
            "survivors", "partials", "unspecified_tested_behaviours", "ambiguities", "realism_issues",
            "harbor_nop", "harbor_oracle")}
        if g.gate == "G2_reference":
            details["last_run"] = (g.details.get("runs") or [{}])[-1]
        parts.append(f"{g.gate}: {g.summary}\n{json.dumps(details, indent=2)[:6000]}")
    return "\n\n".join(parts)


def repair_draft(draft: TaskDraft, gates: list[GateResult], client: LLMClient,
                 starting: dict[str, str] | None = None) -> tuple[TaskDraft, str]:
    """Returns (new draft, action). action == 'reject' means the model judged the task unfixable."""
    base = starting or {}
    sol_view = _solution_summary(draft.solution_files, base)
    test_view = "\n".join(f"=== [tests] {k} ===\n{v}" for k, v in draft.feature_test_files.items())
    user = (
        f"Instruction:\n{draft.instruction}\n\nRules:\n{json.dumps(draft.candidate.rules, indent=2)}\n\n"
        f"Current solution:\n{sol_view}\n\nCurrent feature tests:\n{test_view}\n\n"
        f"Failed gates:\n{failure_feedback(gates)}\n\n"
        "Return JSON: {\"target\": \"instruction|solution|tests|reject\", "
        "\"instruction\": \"<full new text, only if target is instruction>\", "
        "\"files\": {\"<repo path>\": \"<FULL content>\"}, "
        "\"edits\": [{\"path\": \"<repo path>\", \"old\": \"<exact existing snippet>\", \"new\": \"<replacement>\"}], "
        "\"reason\": \"...\"}. Prefer `edits` when patching large existing files."
    )
    data = client.complete_json("repair", prompt("repair"), user, task_id=draft.candidate.task_id, stage="repair")
    target = str(data.get("target", "reject"))
    upd = draft.model_copy(deep=True)
    if target == "instruction" and data.get("instruction"):
        upd.instruction = str(data["instruction"]).strip() + "\n"
    elif target == "solution":
        merged_base = {**base, **upd.solution_files}
        try:
            changes = apply_model_changes(data, merged_base, tests=False)
        except ValueError as exc:
            retry_data = client.complete_json(
                "repair", prompt("repair"),
                user + f"\n\nYour previous `edits` failed to apply: {exc}. "
                       "Copy the exact `old` lines verbatim or return full `files`.",
                task_id=draft.candidate.task_id, stage="repair",
            )
            try:
                changes = apply_model_changes(retry_data, merged_base, tests=False)
            except ValueError:
                return draft, "reject"
        if not changes:
            return draft, "reject"
        upd.solution_files = {**upd.solution_files, **changes}
    elif target == "tests":
        try:
            changes = apply_model_changes(data, upd.feature_test_files, tests=True)
        except ValueError as exc:
            retry_data = client.complete_json(
                "repair", prompt("repair"),
                user + f"\n\nYour previous test `edits` failed to apply: {exc}. "
                       "Return the full updated test file in `files`.",
                task_id=draft.candidate.task_id, stage="repair",
            )
            try:
                changes = apply_model_changes(retry_data, upd.feature_test_files, tests=True)
            except ValueError:
                return draft, "reject"
        if not changes:
            return draft, "reject"
        upd.feature_test_files = {**upd.feature_test_files, **changes}
    else:
        return draft, "reject"
    return upd, target
