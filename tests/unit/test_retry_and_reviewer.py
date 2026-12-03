import pytest

from pipeline.llm.client import FakeClient
from pipeline.llm.gateway import CostTracker
from pipeline.models import Candidate, Category, Strategy, TaskDraft
from pipeline.validation.reviewer import make_reviewer


class RateLimited(Exception):
    code = 429


def _client(tmp_path, script):
    c = FakeClient(script, CostTracker(tmp_path / "c.jsonl", 0))
    c.retry_delays_s = (0, 0)  # no real sleeping in tests
    return c


def test_retries_transient_errors_then_succeeds(tmp_path):
    attempts = {"n": 0}

    def flaky(stage, system, user):
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise RateLimited("429 RESOURCE_EXHAUSTED")
        return {"ok": True}

    assert _client(tmp_path, {"s": flaky}).complete_json("coder", "sys", "u", stage="s") == {"ok": True}
    assert attempts["n"] == 3


def test_non_transient_errors_are_not_retried(tmp_path):
    def broken(stage, system, user):
        raise ValueError("bad request")

    with pytest.raises(ValueError):
        _client(tmp_path, {"s": broken}).complete_json("coder", "sys", "u", stage="s")


def _draft():
    cand = Candidate(task_id="t", title="Negative stock", strategy=Strategy.RULE_MUTATION,
                     category=Category.BUSINESS_RULE, rules=["premium may borrow at 0 copies", "copies go to -1"])
    return TaskDraft(candidate=cand, instruction="x" * 100, solution_files={"a.py": "x=1\n"},
                     feature_test_files={"tests/test_a.py": "def test_a(): pass\n"})


@pytest.mark.parametrize("reply, expected", [
    ({"score": 5, "unspecified_tested_behaviours": [], "realistic": True}, "pass"),
    ({"score": 5, "unspecified_tested_behaviours": [], "realistic": False,
      "realism_issues": ["negative copies"]}, "fail"),
    ({"score": 5, "unspecified_tested_behaviours": ["error message text"], "realistic": True}, "fail"),
    ({"score": 3, "unspecified_tested_behaviours": [], "realistic": True}, "fail"),
])
def test_reviewer_gate(tmp_path, reply, expected):
    review = make_reviewer(_client(tmp_path, {"clarity_reviewer": [reply]}))
    assert review(_draft()).status.value == expected
