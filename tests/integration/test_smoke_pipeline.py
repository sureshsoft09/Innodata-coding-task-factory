"""End-to-end: run the deterministic pipeline on the fixture repo and check each gate behaves as designed."""
import json
from pathlib import Path

import pytest

from pipeline.config import load_repo_config, load_run_config
from pipeline.run import run_pipeline

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.integration
def test_smoke_pipeline(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    cfg = load_run_config("configs/smoke.yaml")
    cfg.output_dir = str(tmp_path / "output")
    cfg.work_dir = str(tmp_path / "work")
    metrics = run_pipeline(cfg, load_repo_config("configs/repos/sample_repo.yaml"), Path("tests/fixtures/sample_drafts"))

    assert metrics["candidates"] == 3
    assert metrics["shipped"] == 2
    assert metrics["rejected_at_gate"] == {"G3_mutation": 1}  # weak ISBN tests are caught

    run = tmp_path / "output" / "sample_repo"
    fee = json.loads((run / "evidence" / "latefee-c1-0001.json").read_text())
    gates = {g["gate"]: g for g in fee["gates"]}
    assert gates["G1_starting_state"]["details"]["feature_fail_ratio"] == 1.0
    assert gates["G3_mutation"]["details"]["kill_rate"] >= 0.8
    assert gates["G4_partial"]["status"] == "pass"

    task = run / "tasks" / "latefee-c1-0001"
    for rel in ("task.toml", "instruction.md", "environment/Dockerfile", "solution/solve.sh",
                "solution/patch.diff", "tests/test.sh", "tests/verify.py",
                "tests/fail_to_pass.json", "tests/pass_to_pass.json",
                "tests/feature/tests/test_fees.py", "metadata.json"):
        assert (task / rel).exists(), rel
    f2p = json.loads((task / "tests" / "fail_to_pass.json").read_text())
    p2p = json.loads((task / "tests" / "pass_to_pass.json").read_text())
    assert len(f2p) >= 1 and len(p2p) >= 1
    assert (run / "report" / "index.html").exists()
    # starting state shipped to the agent must not contain the solution
    assert not (task / "environment/repo/library/fees.py").exists()
    assert not (run / "tasks" / "search-c5-0003" / "environment/repo/library/search.py").exists()
