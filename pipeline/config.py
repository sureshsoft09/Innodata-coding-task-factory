"""Load YAML configs into typed models."""
from __future__ import annotations

from pathlib import Path

import yaml

from .models import RepoConfig, RunConfig


def _load_yaml(path: str | Path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_run_config(path: str | Path) -> RunConfig:
    return RunConfig(**_load_yaml(path))


def load_repo_config(path: str | Path) -> RepoConfig:
    return RepoConfig(**_load_yaml(path))


def load_models(path: str | Path = "configs/models.yaml") -> dict[str, str]:
    return {str(k): str(v) for k, v in _load_yaml(path).items()}
