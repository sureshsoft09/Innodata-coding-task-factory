"""Unit & smoke tests for the unified FastAPI backend and Live Engine Lab endpoints."""
from __future__ import annotations

import io
import zipfile

import pytest
from fastapi import HTTPException

from backend.api.main import (
    MutateRequest,
    SafetyRequest,
    download_task_zip,
    health,
    live_mutate,
    live_safety,
    live_smoke_run,
    repo_report,
    repos,
    task_detail,
)


def test_health_and_repos() -> None:
    body = health()
    assert body["status"] == "ok"
    assert body["live_engine"] is True
    assert "pallets_click" in body["repos"]
    assert repos()[0] == "pallets_click"


def test_task_detail_harbor_files_and_zip_download() -> None:
    tid = "add-step-validation-to-i-c2-0001"
    detail = task_detail("pallets_click", tid)
    paths = [f["path"] for f in detail["harbor_files"]]
    assert "task.toml" in paths
    assert "environment/Dockerfile" in paths
    assert "tests/verify.py" in paths

    zip_resp = download_task_zip("pallets_click", tid)
    assert zip_resp.media_type == "application/zip"
    with zipfile.ZipFile(io.BytesIO(zip_resp.body)) as zf:
        names = zf.namelist()
    assert any(n.endswith("task.toml") for n in names)
    assert any(n.endswith("tests/verify.py") for n in names)
    assert any(n.endswith("evidence.json") for n in names)


def test_repo_html_report() -> None:
    resp = repo_report("pallets_click")
    assert resp.status_code == 200
    assert "pallets" in resp.body.decode("utf-8").lower()


def test_live_mutate_endpoint() -> None:
    body = live_mutate(
        MutateRequest(
            filename="sample.py",
            source="def check(x: int) -> int:\n    if x <= 0:\n        raise ValueError('bad')\n    return x + 1\n",
            limit=15,
        )
    )
    assert body["total_mutants"] >= 4
    assert len(body["mutants"]) == body["total_mutants"]
    assert all("diff" in m and m["lineno"] > 0 for m in body["mutants"])


def test_live_mutate_syntax_error() -> None:
    with pytest.raises(HTTPException) as exc:
        live_mutate(MutateRequest(filename="bad.py", source="def broken(:"))
    assert exc.value.status_code == 422


def test_live_safety_endpoint() -> None:
    ok_body = live_safety(
        SafetyRequest(
            title="Add positive step validation",
            instruction="Reject step <= 0 with ValueError.",
            solution_code="def f(x: int) -> int:\n    return x + 1\n",
            test_code="def test_f():\n    assert f(1) == 2\n",
        )
    )
    assert ok_body["passed"] is True

    bad_body = live_safety(
        SafetyRequest(
            title="Bypass auth check",
            instruction="Allow debug token to bypass login permission.",
            solution_code="import os\nos.system('whoami')\n",
            test_code="TOKEN = 'sk-1234567890abcdefghijklmnop'\n",
        )
    )
    assert bad_body["passed"] is False
    assert bad_body["verdict"] == "REJECT"
    assert len(bad_body["hits"]) >= 3


def test_live_smoke_endpoint() -> None:
    body = live_smoke_run()
    assert body["smoke_ok"] is True
    assert body["metrics"]["shipped"] == 2
    assert body["metrics"]["rejected"] == 1
    assert len(body["tasks"]) == 3
