from .base import TestAdapter, TestReport
from .python_pytest import PytestAdapter

_ADAPTERS: dict[str, type[TestAdapter]] = {"pytest": PytestAdapter}


def get_adapter(test_framework: str) -> TestAdapter:
    try:
        return _ADAPTERS[test_framework]()
    except KeyError as exc:
        raise ValueError(
            f"No adapter for test framework '{test_framework}'. Add one in pipeline/adapters/."
        ) from exc


__all__ = ["TestAdapter", "TestReport", "PytestAdapter", "get_adapter"]
