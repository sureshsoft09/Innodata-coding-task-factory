"""Unit tests for Harbor 0.25.x packaging, git-applyable diffs, and fractional verifier reward logic."""
from __future__ import annotations

import json
import os
import subprocess
import sys

from pipeline.adapters.python_pytest import parse_verbose_nodes
from pipeline.models import (
    Candidate,
    Category,
    Difficulty,
    Evidence,
    GateResult,
    GateStatus,
    RepoConfig,
    Strategy,
    TaskDraft,
)
from pipeline.packaging import package_task
from pipeline.utils.workspace import unified_diff


def test_parse_verbose_nodes():
    out = (
        "tests/test_a.py::test_ok PASSED [ 25%]\n"
        "tests/test_a.py::TestCls::test_bad FAILED [ 50%]\n"
        "tests/test_a.py::test_skip SKIPPED [ 75%]\n"
        "tests/test_b.py::test_param[a - 1 ] PASSED [100%]\n"
    )
    assert parse_verbose_nodes(out) == {
        "tests/test_a.py::test_ok": "passed",
        "tests/test_a.py::TestCls::test_bad": "failed",
        "tests/test_a.py::test_skip": "skipped",
        "tests/test_b.py::test_param[a - 1 ]": "passed",
    }


def test_unified_diff_git_headers():
    diff = unified_diff({}, {"src/click/extra.py": "def hi():\n    return 1\n"})
    assert "diff --git a/src/click/extra.py b/src/click/extra.py\n" in diff
    assert "new file mode 100644\n" in diff
    assert "+++ b/src/click/extra.py\n" in diff


def test_harbor_package_and_fractional_verifier(tmp_path):
    # Create tiny repo with 1 regression test
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    (repo / "app.py").write_text("def base():\n    return 1\n", encoding="utf-8")
    (repo / "tests" / "test_base.py").write_text(
        "from app import base\ndef test_base():\n    assert base() == 1\n", encoding="utf-8"
    )

    cand = Candidate(
        task_id="add-ops-c1-0001", title="Add two ops", strategy=Strategy.EXTENSION_POINT,
        category=Category.BUSINESS_RULE, difficulty=Difficulty.EASY, rules=["op1 returns 2", "op2 returns 3"],
    )
    draft = TaskDraft(
        candidate=cand,
        instruction="Add `op1` and `op2` in `app.py`.\n" * 5,
        solution_files={"app.py": "def base():\n    return 1\ndef op1():\n    return 2\ndef op2():\n    return 3\n"},
        feature_test_files={"tests/test_ops.py": (
            "from app import op1, op2\n"
            "def test_op1():\n    assert op1() == 2\n"
            "def test_op2():\n    assert op2() == 3\n"
        )},
    )
    ev = Evidence(
        task_id=cand.task_id, repo="pallets_click", base_commit="a" * 40, title=cand.title,
        strategy=cand.strategy, category=cand.category, difficulty=cand.difficulty, rules=2,
        gates=[GateResult(
            gate="G2_reference", status=GateStatus.PASS,
            details={
                "fail_to_pass": ["tests/test_ops.py::test_op1", "tests/test_ops.py::test_op2"],
                "pass_to_pass": ["tests/test_base.py::test_base"],
            },
        )],
        shipped=True,
    )
    repo_cfg = RepoConfig(
        name="pallets_click", url="https://github.com/pallets/click.git",
        base_commit="a" * 40, license="BSD-3-Clause", python_version="3.12",
    )

    task_dir = package_task(draft, ev, repo_cfg, repo, {"app.py": (repo / "app.py").read_text()}, tmp_path / "tasks")
    toml_txt = (task_dir / "task.toml").read_text(encoding="utf-8")
    assert 'schema_version = "1.4"' in toml_txt
    assert f'base_commit = "{"a" * 40}"' in toml_txt
    assert 'license = "BSD-3-Clause"' in toml_txt
    assert "git clone" in (task_dir / "environment" / "Dockerfile").read_text(encoding="utf-8")
    assert not (task_dir / "environment" / "repo").exists()  # git clone mode keeps package tiny
    assert json.loads((task_dir / "tests" / "fail_to_pass.json").read_text()) == [
        "tests/test_ops.py::test_op1", "tests/test_ops.py::test_op2",
    ]

    # Run verify.py against 4 states: nop (0.0), partial (0.5), oracle (1.0), broken regression (0.0)
    def run_verify(app_code: str) -> float:
        ws = tmp_path / "ws"
        if ws.exists():
            import shutil
            shutil.rmtree(ws)
        (ws / "tests").mkdir(parents=True)
        (ws / "app.py").write_text(app_code, encoding="utf-8")
        (ws / "tests" / "test_base.py").write_text(
            "from app import base\ndef test_base():\n    assert base() == 1\n", encoding="utf-8"
        )
        rf = tmp_path / "reward.txt"
        rf.unlink(missing_ok=True)
        env = {**os.environ, "REPO_DIR": str(ws), "REWARD_FILE": str(rf)}
        proc = subprocess.run([sys.executable, str(task_dir / "tests" / "verify.py")], env=env, capture_output=True)
        assert proc.returncode == 0, proc.stderr.decode()
        return float(rf.read_text(encoding="utf-8").strip())

    # 1. nop (ImportError on op1/op2) -> 0.0 (never null!)
    assert run_verify("def base():\n    return 1\n") == 0.0
    # 2. partial (only op1 correct, op2 wrong) -> 0.5
    assert run_verify("def base():\n    return 1\ndef op1():\n    return 2\ndef op2():\n    return 99\n") == 0.5
    # 3. oracle (all pass) -> 1.0
    assert run_verify(draft.solution_files["app.py"]) == 1.0
    # 4. regression broken (base returns 999, even though op1/op2 pass) -> 0.0
    assert run_verify("def base():\n    return 999\ndef op1():\n    return 2\ndef op2():\n    return 3\n") == 0.0
