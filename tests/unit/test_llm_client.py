import pytest

from pipeline.generation.llm_generator import _clean_files, apply_model_changes
from pipeline.llm.client import FakeClient, parse_json
from pipeline.llm.gateway import BudgetExceeded, CostTracker
from pipeline.planning.strategies.llm_common import ask_planner


def test_parse_json_handles_fences_and_prose():
    assert parse_json('Sure!\n```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json('{"a": {"b": [1, 2]}}') == {"a": {"b": [1, 2]}}
    # Regression test: valid JSON containing markdown ```python code blocks must NOT be truncated
    md_json = '{"instruction": "# Title\\n```python\\nclick.option(\\"--x\\")\\n```\\nDone."}'
    assert "click.option" in parse_json(md_json)["instruction"]
    with pytest.raises(ValueError):
        parse_json("no json here")


def test_fake_client_retries_invalid_json_and_tracks_usage(tmp_path):
    client = FakeClient({"s": ["not json", {"ok": True}]}, CostTracker(tmp_path / "c.jsonl", 0))
    assert client.complete_json("coder", "sys", "user", task_id="t1", stage="s") == {"ok": True}
    assert client.calls == ["s", "s"]
    assert client.tracker.per_task["t1"]["calls"] == 2


def test_budget_stop(tmp_path):
    tracker = CostTracker(tmp_path / "c.jsonl", budget_usd=0.01)
    tracker.record(task_id="t", stage="s", model="m", tokens=10, cost=0.02, latency_s=0.1)
    with pytest.raises(BudgetExceeded):
        tracker.check()


def test_clean_files_rejects_unsafe_paths_and_wrong_kind():
    files = {"library/a.py": "x = 1", "../evil.py": "x", "C:/abs.py": "x", "tests/test_a.py": "t", "/etc/p": "x"}
    assert _clean_files(files, tests=False) == {"library/a.py": "x = 1\n"}
    assert _clean_files(files, tests=True) == {"tests/test_a.py": "t\n"}


def test_planner_drops_invalid_candidates(tmp_path):
    reply = {"candidates": [
        {"title": "Good", "category": "C1_business_rule", "difficulty": "easy", "rules": ["a", "b"]},
        {"title": "Bad category", "category": "C99_nope", "rules": ["a", "b"]},
        {"title": "Too few rules", "category": "C2_validation", "rules": ["a"]},
    ]}
    client = FakeClient({"planner_S3_extension_point": [reply]}, CostTracker(tmp_path / "c.jsonl", 0))
    from pipeline.models import Strategy

    cands = ask_planner(client, {"modules": {}}, "", Strategy.EXTENSION_POINT, "g", limit=5)
    assert [c.title for c in cands] == ["Good"]
    assert cands[0].task_id == "good-c1-0001"


def test_apply_model_changes_edits():
    base = {"src/click/core.py": "def foo(x):\n    return x + 1\n\ndef bar(y):\n    return y * 2\n"}
    payload = {
        "files": {"src/click/helper.py": "def helper():\n    return 42"},
        "edits": [{"path": "src/click/core.py", "old": "def foo(x):\n    return x + 1",
                   "new": "def foo(x):\n    return x + 2"}],
    }
    out = apply_model_changes(payload, base, tests=False)
    assert out["src/click/helper.py"] == "def helper():\n    return 42\n"
    assert "return x + 2" in out["src/click/core.py"]
    assert "def bar(y):" in out["src/click/core.py"]
    with pytest.raises(ValueError, match="not found"):
        apply_model_changes({"edits": [{"path": "src/click/core.py", "old": "missing", "new": "x"}]}, base, tests=False)
