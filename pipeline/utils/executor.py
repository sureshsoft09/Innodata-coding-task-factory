"""Run commands against a workspace, either on the host (dev only) or inside Docker (default)."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass
class ExecResult:
    returncode: int
    stdout: str
    stderr: str
    duration_s: float
    timed_out: bool = False


class Executor(Protocol):
    def run(self, cmd: list[str], cwd: Path, timeout_s: int) -> ExecResult: ...


def _run(cmd: list[str], cwd: Path | None, timeout_s: int, env: dict | None = None) -> ExecResult:
    start = time.monotonic()
    try:
        proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout_s, env=env)
        return ExecResult(proc.returncode, proc.stdout, proc.stderr, time.monotonic() - start)
    except subprocess.TimeoutExpired as exc:
        return ExecResult(-1, str(exc.stdout or ""), str(exc.stderr or ""), time.monotonic() - start, True)


class LocalExecutor:
    """Runs commands directly on the host. ONLY for trusted fixture repos during development."""

    def run(self, cmd: list[str], cwd: Path, timeout_s: int) -> ExecResult:
        if cmd and cmd[0] == "python":
            cmd = [sys.executable, *cmd[1:]]
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        env.pop("PYTHONPATH", None)
        return _run(cmd, cwd, timeout_s, env)


class DockerExecutor:
    """Runs commands in a throwaway container with the workspace mounted at /workspace.

    No network, limited CPU/memory. The image must already contain the repo's dependencies
    (built by the ingestion stage).
    """

    def __init__(self, image: str, cpus: str = "2", memory: str = "2g", network: str = "none"):
        self.image = image
        self.cpus = cpus
        self.memory = memory
        self.network = network

    def run(self, cmd: list[str], cwd: Path, timeout_s: int) -> ExecResult:
        user_flags: list[str] = []
        if hasattr(os, "getuid") and hasattr(os, "getgid"):
            user_flags = ["-u", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp"]
        docker_cmd = [
            "docker", "run", "--rm", f"--network={self.network}", f"--cpus={self.cpus}",
            f"--memory={self.memory}", *user_flags, "-v", f"{Path(cwd).resolve()}:/workspace", "-w", "/workspace",
            "-e", "PYTHONDONTWRITEBYTECODE=1", self.image, *cmd,
        ]
        return _run(docker_cmd, None, timeout_s)


def make_executor(kind: str, image: str | None = None) -> Executor:
    if kind == "local":
        return LocalExecutor()
    if kind == "docker":
        if not image:
            raise ValueError("Docker executor needs an image (built during ingestion).")
        return DockerExecutor(image)
    raise ValueError(f"Unknown executor: {kind}")
