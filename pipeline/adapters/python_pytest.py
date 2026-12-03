"""pytest adapter: runs tests with --junitxml and parses per-case results."""
from __future__ import annotations

import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

from ..utils.executor import Executor
from .base import TestAdapter, TestReport


def parse_junit(xml_text: str) -> dict[str, str]:
    cases: dict[str, str] = {}
    root = ET.fromstring(xml_text)
    for tc in root.iter("testcase"):
        cls = tc.get("classname", "")
        name = tc.get("name", "")
        test_id = f"{cls}::{name}" if cls else name
        status = "passed"
        for child in tc:
            if child.tag == "failure":
                status = "failed"
            elif child.tag == "error":
                status = "error"
            elif child.tag == "skipped":
                status = "skipped"
        cases[test_id] = status
    return cases


class PytestAdapter(TestAdapter):
    def run(self, executor: Executor, workspace: Path, selectors: list[str], timeout_s: int) -> TestReport:
        report_name = f".tf_report_{uuid.uuid4().hex[:8]}.xml"
        cmd = ["python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--junitxml", report_name, *selectors]
        res = executor.run(cmd, workspace, timeout_s)
        report_path = workspace / report_name
        cases: dict[str, str] = {}
        if report_path.exists():
            try:
                cases = parse_junit(report_path.read_text(encoding="utf-8"))
            finally:
                report_path.unlink(missing_ok=True)
        if not cases and res.returncode not in (0, 5):
            # collection / import failure with no junit cases: record a synthetic error case
            cases["<collection>"] = "error"
        return TestReport(cases=cases, returncode=res.returncode, timed_out=res.timed_out,
                          raw_output=(res.stdout + "\n" + res.stderr)[-4000:])
