"""Gate G5: independent clarity & fairness review. The reviewer sees the instruction and tests, NOT the solution."""
from __future__ import annotations

import time

from ..generation.llm_generator import prompt
from ..llm.client import LLMClient
from ..models import GateResult, GateStatus, TaskDraft


def make_reviewer(client: LLMClient, min_score: int = 4):
    def review(draft: TaskDraft) -> GateResult:
        t = time.monotonic()
        user = (f"instruction.md:\n{draft.instruction}\n\nHidden feature tests:\n"
                + "\n".join(f"=== FILE: {k} ===\n{v}" for k, v in draft.feature_test_files.items()))
        data = client.complete_json("reviewer", prompt("clarity_reviewer"), user, task_id=draft.candidate.task_id,
                                    stage="clarity_reviewer", temperature=0.0)
        try:
            score = int(data.get("score", 0))
        except (TypeError, ValueError):
            score = 0
        unspecified = [str(x) for x in data.get("unspecified_tested_behaviours", []) or []]
        ambiguities = [str(x) for x in data.get("ambiguities", []) or []]
        realistic = data.get("realistic", True) is not False
        realism_issues = [str(x) for x in data.get("realism_issues", []) or []]
        ok = score >= min_score and not unspecified and realistic
        summary = (f"score {score}/5, no unspecified tested behaviour, realistic" if ok else
                   f"score {score}/5; unspecified: {unspecified[:3]}; realistic={realistic} {realism_issues[:2]}")
        return GateResult(gate="G5_clarity", status=GateStatus.PASS if ok else GateStatus.FAIL, summary=summary,
                          details={"score": score, "unspecified_tested_behaviours": unspecified,
                                   "ambiguities": ambiguities, "realistic": realistic,
                                   "realism_issues": realism_issues,
                                   "comments": str(data.get("comments", ""))[:1000]},
                          duration_s=round(time.monotonic() - t, 2))
    return review
