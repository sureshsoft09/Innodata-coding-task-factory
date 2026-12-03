"""C-01: run the original test suite several times to find stable passing tests and flaky tests."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from ..adapters import TestAdapter
from ..utils.executor import Executor


@dataclass
class Baseline:
    stable_passing: list[str] = field(default_factory=list)
    stable_passing_nodes: list[str] = field(default_factory=list)
    stable_failing: list[str] = field(default_factory=list)
    flaky: list[str] = field(default_factory=list)
    runs: int = 0

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")


def run_baseline(adapter: TestAdapter, executor: Executor, repo_dir: Path, selectors: list[str],
                 runs: int, timeout_s: int) -> Baseline:
    history: dict[str, set[str]] = {}
    node_history: dict[str, set[str]] = {}
    for _ in range(max(1, runs)):
        report = adapter.run(executor, repo_dir, selectors, timeout_s)
        for test_id, status in report.cases.items():
            history.setdefault(test_id, set()).add(status)
        for node_id, status in report.node_cases.items():
            node_history.setdefault(node_id, set()).add(status)
    base = Baseline(runs=runs)
    for test_id, statuses in sorted(history.items()):
        if len(statuses) > 1:
            base.flaky.append(test_id)
        elif statuses == {"passed"}:
            base.stable_passing.append(test_id)
        elif statuses == {"skipped"}:
            continue  # platform-skipped / xfailed tests are not failures
        else:
            base.stable_failing.append(test_id)
    base.stable_passing_nodes = sorted(
        node_id for node_id, statuses in node_history.items() if statuses == {"passed"}
    )
    if not base.stable_passing:
        raise RuntimeError("Baseline has no passing tests - check install/test commands for this repo.")
    return base
