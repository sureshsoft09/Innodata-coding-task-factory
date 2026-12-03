"""C-01: get the target repository at the pinned base commit."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from ..models import RepoConfig
from ..utils.logging import get_logger

log = get_logger()


def _git(args: list[str], cwd: Path | None = None) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def prepare_repo(cfg: RepoConfig, work_dir: Path) -> tuple[Path, str | None]:
    """Return (path to a pristine checkout, resolved commit sha or None)."""
    dest = work_dir / cfg.name / "repo"
    if dest.exists():
        shutil.rmtree(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)

    if cfg.path:
        src = Path(cfg.path)
        if not src.exists():
            raise FileNotFoundError(f"Repo path not found: {src}")
        shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    elif cfg.url:
        log.info("Cloning %s", cfg.url)
        _git(["clone", "--quiet", cfg.url, str(dest)])
    else:
        raise ValueError("Repo config needs either 'path' or 'url'.")

    commit = cfg.base_commit
    if (dest / ".git").exists():
        if commit:
            _git(["checkout", "--quiet", commit], cwd=dest)
        commit = _git(["rev-parse", "HEAD"], cwd=dest)
    log.info("Repo ready at %s (commit %s)", dest, commit or "n/a")
    return dest, commit


def build_image(cfg: RepoConfig, repo_dir: Path) -> str:
    """Build the Docker image used for validation runs."""
    tag = cfg.docker_image or f"taskfactory/{cfg.name}:base"
    dockerfile = repo_dir.parent / "Dockerfile.tf"
    install = cfg.install_command or "pip install --no-cache-dir pytest"
    dockerfile.write_text(
        f"FROM python:{cfg.python_version}-slim\n"
        f"WORKDIR /workspace\n"
        f"RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends git less && rm -rf /var/lib/apt/lists/*\n"
        f"COPY . /workspace\n"
        f"RUN {install}\n",
        encoding="utf-8",
    )
    subprocess.run(["docker", "build", "-q", "-t", tag, "-f", str(dockerfile), str(repo_dir)], check=True)
    return tag
