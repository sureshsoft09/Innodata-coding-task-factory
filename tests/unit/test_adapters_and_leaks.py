from pipeline.adapters.python_pytest import parse_junit
from pipeline.models import Candidate, Category, Strategy, TaskDraft
from pipeline.planning.dedup import dedupe_candidates
from pipeline.validation.leak_detector import detect_leaks, missing_interfaces

JUNIT = """<?xml version="1.0"?><testsuites><testsuite>
<testcase classname="tests.test_a" name="test_ok"/>
<testcase classname="tests.test_a" name="test_bad"><failure message="x"/></testcase>
<testcase classname="tests.test_a" name="test_err"><error message="y"/></testcase>
<testcase classname="tests.test_a" name="test_skip"><skipped/></testcase>
</testsuite></testsuites>"""


def test_parse_junit_statuses():
    cases = parse_junit(JUNIT)
    assert cases == {
        "tests.test_a::test_ok": "passed", "tests.test_a::test_bad": "failed",
        "tests.test_a::test_err": "error", "tests.test_a::test_skip": "skipped",
    }


def _draft(instruction="Add `area(w, h)` in shapes.py. " * 5):
    cand = Candidate(task_id="t1", title="Area", strategy=Strategy.EXTENSION_POINT,
                     category=Category.BUSINESS_RULE, rules=["area = w*h"])
    return TaskDraft(candidate=cand, instruction=instruction,
                     solution_files={"shapes.py": "def area(w, h):\n    return w * h\n"},
                     feature_test_files={"tests/test_shapes.py": "from shapes import area\n"})


def test_no_leak_when_identifier_is_new():
    assert detect_leaks({"main.py": "print('hi')\n"}, _draft()) == []


def test_leak_when_identifier_already_in_repo():
    leaks = detect_leaks({"notes.md": "TODO implement area here"}, _draft())
    assert any("area" in x for x in leaks)


def test_missing_interface_detected():
    assert missing_interfaces({}, _draft(instruction="Compute the size of a rectangle. " * 5)) == ["area"]
    assert missing_interfaces({}, _draft()) == []


def test_dedupe_drops_near_duplicates():
    a = Candidate(task_id="a", title="Late fee cap", strategy=Strategy.RULE_MUTATION,
                  category=Category.BUSINESS_RULE, rules=["cap fee at 200"], target_files=["fees.py"])
    b = a.model_copy(update={"task_id": "b"})
    c = Candidate(task_id="c", title="CSV export of loans", strategy=Strategy.EXTENSION_POINT,
                  category=Category.TRANSFORMATION, rules=["columns in order"], target_files=["export.py"])
    kept, dropped = dedupe_candidates([a, b, c])
    assert [k.task_id for k in kept] == ["a", "c"] and dropped == ["b"]
