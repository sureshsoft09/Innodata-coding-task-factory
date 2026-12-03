#!/usr/bin/env python3
"""Self-contained Harbor 0.25.x verifier for limit-retries-for-confir-c8-0006 (stdlib + pytest only).

Reward formula (Innodata AI Hackathon Track 1 specification):
  - If any regression / pass_to_pass test fails -> 0.0
  - If all fail_to_pass feature tests pass -> 1.0
  - Otherwise -> share of passing fail_to_pass tests (0.0 .. 1.0)
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO_DIR = Path(os.environ.get("REPO_DIR", "/app"))
SCRIPT_DIR = Path(__file__).resolve().parent
REWARD_FILE = Path(os.environ.get("REWARD_FILE", "/logs/verifier/reward.txt"))
REGRESSION_SELECTORS = ["tests"]
FEATURE_TEST_FILES = ["tests/test_tf_prompt_confirmation_retries.py"]
FLAKY_TESTS = set([])

_VERBOSE_RE = re.compile(
    r"^([^\s]+::.+?)\s+(PASSED|FAILED|ERROR|SKIPPED|XFAIL|XPASS)\b"
)
_STATUS_MAP = {
    "PASSED": "passed",
    "FAILED": "failed",
    "ERROR": "error",
    "SKIPPED": "skipped",
    "XFAIL": "skipped",
    "XPASS": "passed",
}


def _copy_feature_tests() -> None:
    src_root = SCRIPT_DIR / "feature"
    if not src_root.exists():
        return
    for p in src_root.rglob("*"):
        if p.is_file():
            rel = p.relative_to(src_root)
            dst = REPO_DIR / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dst)


def _run_pytest(args: list[str]) -> tuple[int, dict[str, str], str]:
    cmd = [sys.executable, "-m", "pytest", "-v", "--tb=short", "--no-header", "-p", "no:cacheprovider", *args]
    proc = subprocess.run(cmd, cwd=REPO_DIR, capture_output=True, text=True)
    nodes: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        m = _VERBOSE_RE.match(line.strip())
        if m:
            nodes[m.group(1)] = _STATUS_MAP[m.group(2)]
    out = (proc.stdout + "\n" + proc.stderr)[-4000:]
    return proc.returncode, nodes, out


def _write_reward(val: float) -> None:
    REWARD_FILE.parent.mkdir(parents=True, exist_ok=True)
    if val <= 0.0:
        text = "0.0"
    elif val >= 1.0:
        text = "1.0"
    else:
        text = f"{val:.4f}"
    REWARD_FILE.write_text(text + "\n", encoding="utf-8")
    print(f"[taskfactory-verifier] REWARD={text}")


def main() -> int:
    _copy_feature_tests()

    f2p_path = SCRIPT_DIR / "fail_to_pass.json"
    p2p_path = SCRIPT_DIR / "pass_to_pass.json"
    fail_to_pass: list[str] = json.loads(f2p_path.read_text(encoding="utf-8")) if f2p_path.exists() else []
    pass_to_pass: list[str] = json.loads(p2p_path.read_text(encoding="utf-8")) if p2p_path.exists() else []

    feat_file_set = set(FEATURE_TEST_FILES)
    guard_nodes = [n for n in pass_to_pass if n.split("::", 1)[0] in feat_file_set]

    # 1. Existing regression test suite (ignoring newly added feature test files)
    ignore_args = []
    for rel in FEATURE_TEST_FILES:
        ignore_args += ["--ignore", rel]
    reg_selectors = [s for s in REGRESSION_SELECTORS if (REPO_DIR / s.split("::")[0]).exists()]
    if reg_selectors:
        rc, reg_nodes, reg_out = _run_pytest([*ignore_args, *reg_selectors])
        reg_failed = [k for k, v in reg_nodes.items() if v in ("failed", "error") and k not in FLAKY_TESTS]
        if reg_failed or (rc not in (0, 5) and not reg_nodes):
            print(f"[taskfactory-verifier] REGRESSION FAILED (rc={rc}, failed={reg_failed[:5]})")
            print(reg_out[-2000:])
            _write_reward(0.0)
            return 0
        print(f"[taskfactory-verifier] REGRESSION OK ({sum(1 for v in reg_nodes.values() if v == 'passed')} passed)")

    # 2. Guard tests moved into pass_to_pass (if any)
    if guard_nodes:
        rc, guard_res, guard_out = _run_pytest(guard_nodes)
        guard_failed = [n for n in guard_nodes if guard_res.get(n) != "passed"]
        if guard_failed or (rc != 0 and not guard_res):
            print(f"[taskfactory-verifier] GUARD TESTS FAILED ({guard_failed[:5]})")
            print(guard_out[-1500:])
            _write_reward(0.0)
            return 0
        print(f"[taskfactory-verifier] GUARD TESTS OK ({len(guard_nodes)} passed)")

    # 3. Feature tests (fail_to_pass) -> fractional reward
    if fail_to_pass:
        rc, feat_res, feat_out = _run_pytest(fail_to_pass)
        passed = sum(1 for n in fail_to_pass if feat_res.get(n) == "passed")
        total = len(fail_to_pass)
        reward = passed / total
        print(f"[taskfactory-verifier] FAIL_TO_PASS: {passed}/{total} passed (rc={rc})")
        if passed < total:
            print(feat_out[-1500:])
        _write_reward(reward)
        return 0

    # Fallback if fail_to_pass.json was empty (e.g. legacy draft)
    rc, feat_res, feat_out = _run_pytest(FEATURE_TEST_FILES)
    if not feat_res:
        print(f"[taskfactory-verifier] Feature tests failed to collect (rc={rc})")
        _write_reward(0.0)
        return 0
    total = len(feat_res)
    passed = sum(1 for v in feat_res.values() if v == "passed")
    print(f"[taskfactory-verifier] FEATURE FALLBACK: {passed}/{total} passed")
    _write_reward(passed / max(1, total))
    return 0


if __name__ == "__main__":
    sys.exit(main())
