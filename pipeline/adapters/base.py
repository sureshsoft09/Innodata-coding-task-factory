"""Language / test-framework adapter interface. Add a subclass per framework (pytest, jest, junit...)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path

from ..utils.executor import Executor


@dataclass
class TestReport:
    __test__ = False
    cases: dict[str, str] = field(default_factory=dict)  # junit id -> passed|failed|error|skipped
    node_cases: dict[str, str] = field(default_factory=dict)  # exact pytest node id (path::test) -> status
    returncode: int = 0
    timed_out: bool = False
    raw_output: str = ""

    def ids(self, status: str) -> set[str]:
        return {k for k, v in self.cases.items() if v == status}

    @property
    def passed(self) -> set[str]:
        return self.ids("passed")

    @property
    def not_passed(self) -> set[str]:
        return {k for k, v in self.cases.items() if v in ("failed", "error")}

    @property
    def all_passed(self) -> bool:
        return not self.timed_out and bool(self.cases) and not self.not_passed

    def counts(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for v in self.cases.values():
            out[v] = out.get(v, 0) + 1
        return out


class TestAdapter(ABC):
    __test__ = False  # stop pytest from collecting this class

    @abstractmethod
    def run(self, executor: Executor, workspace: Path, selectors: list[str], timeout_s: int) -> TestReport:
        """Run the given tests (files / dirs / node ids) in the workspace and return per-case results."""
