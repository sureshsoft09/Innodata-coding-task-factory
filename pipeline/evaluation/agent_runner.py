"""C-11 / gate G6: run AI coding agents on shipped tasks through Harbor.

TODO(P3-5): confirm the Harbor CLI once the official spec is shared. The public Harbor CLI looks roughly like
`harbor run --path <task_dir> --agent <agent> --model <model>`; the `oracle` agent runs solution/solve.sh,
which is a useful extra check that our packaging is correct. [VERIFY]
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path


def harbor_available() -> bool:
    return shutil.which("harbor") is not None


def run_agent(task_dir: Path, agent: str, model: str | None, out_dir: Path, timeout_s: int = 3600) -> dict:
    if not harbor_available():
        raise RuntimeError("Harbor CLI not found. Install it (see README) and make sure Docker is running.")
    cmd = ["harbor", "run", "--path", str(task_dir), "--agent", agent]  # [VERIFY] flags
    if model:
        cmd += ["--model", model]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
    result = {"task": task_dir.name, "agent": agent, "model": model, "returncode": proc.returncode,
              "stdout_tail": proc.stdout[-3000:], "stderr_tail": proc.stderr[-3000:]}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / f"{task_dir.name}__{agent}.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result
