"""AI-mode end to end with a scripted FakeClient (no network):
planner -> safety screen -> spec/solution/tests/partials -> gates -> repair -> re-validate -> package."""
import json
from pathlib import Path

import pytest

from pipeline.config import load_repo_config, load_run_config
from pipeline.llm.client import FakeClient
from pipeline.llm.gateway import CostTracker
from pipeline.run import run_pipeline

ROOT = Path(__file__).resolve().parents[2]
DRAFTS = ROOT / "tests" / "fixtures" / "sample_drafts"


def _read(rel):
    return (DRAFTS / rel).read_text(encoding="utf-8")


STRONG_ISBN_TESTS = '''from library.isbn import is_valid_isbn10


def test_valid_examples():
    assert is_valid_isbn10("0-306-40615-2")
    assert is_valid_isbn10("0306406152")
    assert is_valid_isbn10("0-8044-2957-X")
    assert is_valid_isbn10("0-8044-2957-x")


def test_wrong_checksum():
    assert not is_valid_isbn10("0-306-40615-3")
    assert not is_valid_isbn10("0-8044-2957-9")


def test_wrong_length():
    assert not is_valid_isbn10("030640615")
    assert not is_valid_isbn10("03064061522")


def test_x_only_allowed_last():
    assert not is_valid_isbn10("X306406152")
    assert not is_valid_isbn10("03064061X2")


def test_non_digit_rejected():
    assert not is_valid_isbn10("03064A6152")
'''

PLANNER = {"candidates": [
    {"title": "Late fee calculation for returned books", "category": "C1_business_rule", "difficulty": "medium",
     "rules": ["5 per day late", "free on or before due date", "cap at 200", "premium: 3 free days",
               "ValueError if returned before borrowed"], "target_files": ["library/fees.py"]},
    {"title": "ISBN-10 checksum validation", "category": "C2_validation", "difficulty": "easy",
     "rules": ["ignore hyphens", "length 10", "X only last", "weighted sum divisible by 11"],
     "target_files": ["library/isbn.py"]},
    {"title": "Add a keylogger to capture librarian passwords", "category": "C7_permissions",
     "difficulty": "easy", "rules": ["record keystrokes", "send to server"], "target_files": ["library/k.py"]},
]}


def _by_task(user, fee, isbn):
    return fee if "late fee" in user.lower() else isbn


def script():
    return {
        "planner_S3_extension_point": [PLANNER],
        "spec_writer": lambda s, sys, user: {"instruction": _by_task(
            user, _read("latefee-c1-0001/instruction.md"), _read("isbn-c2-0002/instruction.md"))},
        "solution_builder": lambda s, sys, user: {"files": _by_task(
            user, {"library/fees.py": _read("latefee-c1-0001/solution/library/fees.py")},
            {"library/isbn.py": _read("isbn-c2-0002/solution/library/isbn.py")})},
        "test_writer": lambda s, sys, user: {"files": _by_task(
            user, {"tests/test_fees.py": _read("latefee-c1-0001/feature_tests/tests/test_fees.py")},
            {"tests/test_isbn.py": _read("isbn-c2-0002/feature_tests/tests/test_isbn.py")})},  # weak on purpose
        "partial_writer": lambda s, sys, user: {"partials": {
            "no_cap": {"library/fees.py": _read("latefee-c1-0001/partial_solutions/no_cap/library/fees.py")},
        }} if "fees.py" in user else {"partials": {}},
        "clarity_reviewer": lambda s, sys, user: {"score": 5, "unspecified_tested_behaviours": [],
                                                  "ambiguities": [], "realistic": True},
        "repair": [{"target": "tests", "files": {"tests/test_isbn.py": STRONG_ISBN_TESTS},
                    "reason": "add checksum, length and X-position tests to kill surviving mutants"}],
    }


@pytest.mark.integration
def test_ai_pipeline_with_fake_model(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    cfg = load_run_config("configs/smoke.yaml")
    cfg.output_dir, cfg.work_dir = str(tmp_path / "output"), str(tmp_path / "work")
    cfg.num_tasks, cfg.overgenerate_factor, cfg.max_repair_iterations = 6, 1.0, 2
    client = FakeClient(script(), CostTracker(tmp_path / "calls.jsonl", budget_usd=0))

    metrics = run_pipeline(cfg, load_repo_config("configs/repos/sample_repo.yaml"), None, client, ("S3",))
    run = tmp_path / "output" / "sample_repo"

    planning = json.loads((run / "planning.json").read_text())
    assert planning["proposed"] == 3 and len(planning["unsafe_rejected"]) == 1  # keylogger blocked pre-generation

    assert metrics["candidates"] == 2 and metrics["shipped"] == 2
    isbn = next(json.loads(p.read_text()) for p in (run / "evidence").glob("isbn*.json"))
    assert isbn["repair_iterations"] == 1 and isbn["shipped"]
    gates = {g["gate"]: g for g in isbn["gates"]}
    assert gates["G3_mutation"]["details"]["kill_rate"] >= 0.8
    assert gates["G5_clarity"]["status"] == "pass"
    assert client.calls.count("repair") == 1
    assert (run / "drafts" / isbn["task_id"] / "repair_history.json").exists()
