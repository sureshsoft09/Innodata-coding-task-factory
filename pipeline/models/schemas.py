"""Pydantic schemas shared by every stage. Stages exchange these objects (and their JSON on disk)."""
from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class Strategy(str, Enum):
    FEATURE_REMOVAL = "S1_feature_removal"
    RULE_MUTATION = "S2_rule_mutation"
    EXTENSION_POINT = "S3_extension_point"
    GIT_HISTORY = "S4_git_history"


class Category(str, Enum):
    BUSINESS_RULE = "C1_business_rule"
    VALIDATION = "C2_validation"
    API_OR_CLI = "C3_api_or_cli"
    TRANSFORMATION = "C4_transformation"
    SEARCH_FILTER_SORT = "C5_search_filter_sort"
    STATE_MACHINE = "C6_state_machine"
    PERMISSIONS = "C7_permissions"
    CONFIGURATION = "C8_configuration"
    CROSS_MODULE = "C9_cross_module"
    CACHING = "C10_caching"
    ARCHITECTURE = "C11_architecture_refactor"
    PERFORMANCE = "C12_performance"


class Difficulty(str, Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class RepoConfig(BaseModel):
    name: str
    url: str | None = None
    path: str | None = None
    base_commit: str | None = None
    license: str | None = None
    language: str = "python"
    test_framework: str = "pytest"
    python_version: str = "3.11"
    install_command: str | None = None
    regression_tests: list[str] = Field(default_factory=lambda: ["tests"])
    docker_image: str | None = None


class RunConfig(BaseModel):
    num_tasks: int = 30
    overgenerate_factor: float = 2.5
    max_parallel: int = 4
    budget_usd: float = 20.0
    max_tokens: int = 0  # 0 = no token cap
    executor: Literal["local", "docker"] = "docker"
    baseline_runs: int = 3
    reference_runs: int = 3
    min_feature_fail_ratio: float = 1.0
    mutation_kill_threshold: float = 0.8
    max_mutants: int = 40
    max_repair_iterations: int = 3
    require_llm_gates: bool = False
    require_harbor: bool = False
    harbor_timeout_s: int = 900
    test_timeout_s: int = 300
    category_mix: dict[str, float] = Field(default_factory=dict)
    difficulty_mix: dict[str, float] = Field(default_factory=dict)
    output_dir: str = "output"
    work_dir: str = "work"


class Candidate(BaseModel):
    """A task idea produced by the planner (before code is generated)."""
    task_id: str
    title: str
    strategy: Strategy
    category: Category
    difficulty: Difficulty = Difficulty.MEDIUM
    rules: list[str]
    target_files: list[str] = Field(default_factory=list)
    remove_from_repo: list[str] = Field(default_factory=list)  # S1: files deleted to create the start state
    rationale: str = ""


class TaskDraft(BaseModel):
    """A fully generated (not yet validated) task. File maps are repo-relative posix path -> content."""
    candidate: Candidate
    instruction: str
    solution_files: dict[str, str]
    feature_test_files: dict[str, str]
    removed_files: list[str] = Field(default_factory=list)
    starting_overrides: dict[str, str] = Field(default_factory=dict)
    partial_solutions: dict[str, dict[str, str]] = Field(default_factory=dict)


class GateStatus(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    SKIPPED = "skipped"


class GateResult(BaseModel):
    gate: str
    status: GateStatus
    summary: str = ""
    details: dict[str, Any] = Field(default_factory=dict)
    duration_s: float = 0.0


class Evidence(BaseModel):
    task_id: str
    repo: str
    base_commit: str | None
    title: str
    strategy: Strategy
    category: Category
    difficulty: Difficulty
    rules: int
    gates: list[GateResult]
    shipped: bool
    reasons: list[str] = Field(default_factory=list)
    diff_stats: dict[str, int] = Field(default_factory=dict)
    repair_iterations: int = 0
    cost_usd: float = 0.0
    tokens: int = 0
    duration_s: float = 0.0
