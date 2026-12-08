"""Strictly capped live Vertex AI Gemini task synthesizer & blind G5 clarity reviewer.

Authenticates via Google Cloud Application Default Credentials (ADC) — zero API keys in code.
Enforces three server-side cost/abuse guardrails:
  1. Hard max runs cap (`TF_MAX_AI_RUNS`, default 30)
  2. Hard USD spend cap (`TF_MAX_AI_BUDGET_USD`, default $1.00)
  3. Per-client-IP sliding window rate limit (`TF_AI_IP_MAX_RUNS`, default 5 / 10 min)
"""
from __future__ import annotations

import ast
import difflib
import os
import threading
import time
from collections import deque
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml
from fastapi import HTTPException
from pydantic import BaseModel, Field

from pipeline.llm.client import parse_json
from pipeline.models import Candidate, Category, Difficulty, Strategy
from pipeline.validation.mutation import changed_lines, generate_mutants
from pipeline.validation.safety import screen_candidate, screen_code

ROOT_DIR = Path(__file__).resolve().parents[2]
CLARITY_PROMPT_PATH = ROOT_DIR / "pipeline" / "prompts" / "clarity_reviewer.md"
PRICING_PATH = ROOT_DIR / "configs" / "pricing.yaml"

SYNTHESIS_SYSTEM_PROMPT = """You are Coding Task Factory (Track 1: Automated Feature-Development Benchmark Generator).
Given a starting Python module, synthesize ONE brand-new, realistic, deterministic coding benchmark task
that extends or alters existing behaviour (S2 Rule Mutation or S3 Extension Point) without breaking
domain invariants or adding external network/filesystem side effects.

Requirements:
1. Keep the feature focused, realistic, and fully testable with pure pytest unit tests (no network, no OS shell calls, no secrets).
2. `instruction_md` must clearly specify EVERY rule, signature, edge case, and error condition tested by `feature_tests_code`.
3. `solution_code` must be the complete updated Python module (valid Python 3.11+ syntax, building cleanly on the provided starting code).
4. `feature_tests_code` must be a concise, thorough pytest test file (4-6 focused tests covering happy paths, boundaries, and errors) importing directly from the module name.

Output ONE valid JSON object ONLY with exact keys:
{
  "title": "Short imperative task title",
  "rationale": "1-2 sentences explaining why a real maintainer would request this feature",
  "rules": ["Rule 1", "Rule 2", "Rule 3"],
  "instruction_md": "# Title\\n\\n## Background\\n...\\n## Requirements\\n...\\n## Edge Cases\\n...",
  "solution_code": "complete updated Python source code",
  "feature_tests_code": "complete pytest feature test source code"
}"""

CallerFn = Callable[[str, str, str, float, int], tuple[str, int, int]]


class SynthesizeRequest(BaseModel):
    filename: str = Field(default="src/click/types.py", min_length=1, max_length=120)
    source_code: str = Field(..., min_length=20, max_length=6_000)
    strategy: str = Field(default="S2_rule_mutation", max_length=40)
    category: str = Field(default="C2_validation", max_length=40)
    difficulty: str = Field(default="medium", max_length=16)
    focus: str = Field(default="", max_length=300)


def _load_prices() -> dict[str, list[float]]:
    if PRICING_PATH.is_file():
        return yaml.safe_load(PRICING_PATH.read_text(encoding="utf-8")) or {}
    return {"gemini-3.8-flash": [0.75, 3.75], "gemini-2.5-flash": [0.30, 2.50]}


def _load_clarity_prompt() -> str:
    if CLARITY_PROMPT_PATH.is_file():
        return CLARITY_PROMPT_PATH.read_text(encoding="utf-8")
    return (
        "Independent reviewer seeing only instruction_md and hidden feature tests (never solution). "
        'Reply with JSON only: {"score": 1-5, "unspecified_tested_behaviours": [], "ambiguities": [], '
        '"realistic": true, "realism_issues": [], "comments": ""}'
    )


def _parse_enum(enum_cls, value: str, fallback):
    try:
        return enum_cls(value)
    except ValueError:
        for member in enum_cls:
            if member.value.lower().startswith(value.lower()):
                return member
        return fallback


class LiveAIGuard:
    """Thread-safe quota, spend, and per-IP rate limiter for live Vertex AI calls."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._runs_used = 0
        self._spent_usd = 0.0
        self._tokens_used = 0
        self._ip_hits: dict[str, deque[float]] = {}
        self._client = None
        self._client_key: tuple[str, str] | None = None
        self._prices = _load_prices()

    @property
    def project(self) -> str:
        return (os.environ.get("TASKFACTORY_GCP_PROJECT") or os.environ.get("GOOGLE_CLOUD_PROJECT") or "").strip()

    @property
    def location(self) -> str:
        return (os.environ.get("TASKFACTORY_GCP_LOCATION") or os.environ.get("GOOGLE_CLOUD_LOCATION") or "global").strip()

    @property
    def model(self) -> str:
        return os.environ.get("TF_LIVE_AI_MODEL", "gemini-3.8-flash").strip()

    @property
    def max_runs(self) -> int:
        return max(1, int(os.environ.get("TF_MAX_AI_RUNS", "30")))

    @property
    def budget_usd(self) -> float:
        return max(0.05, float(os.environ.get("TF_MAX_AI_BUDGET_USD", "1.00")))

    @property
    def ip_max_runs(self) -> int:
        return max(1, int(os.environ.get("TF_AI_IP_MAX_RUNS", "5")))

    @property
    def ip_window_s(self) -> int:
        return max(60, int(os.environ.get("TF_AI_IP_WINDOW_S", "600")))

    def _genai_installed(self) -> bool:
        try:
            import google.genai  # noqa: F401
            return True
        except ImportError:
            return False

    def status(self) -> dict[str, Any]:
        with self._lock:
            enabled = bool(self.project) and self._genai_installed()
            return {
                "enabled": enabled,
                "provider": "Google Cloud Vertex AI",
                "project": self.project or None,
                "location": self.location,
                "model": self.model,
                "runs_used": self._runs_used,
                "max_runs": self.max_runs,
                "runs_remaining": max(0, self.max_runs - self._runs_used),
                "spent_usd": round(self._spent_usd, 5),
                "budget_usd": round(self.budget_usd, 2),
                "tokens_used": self._tokens_used,
                "ip_limit_per_10m": self.ip_max_runs,
            }

    def estimate_cost(self, model: str, tin: int, tout: int) -> float:
        price = self._prices.get(model) or self._prices.get(model.split("/")[-1]) or [0.75, 3.75]
        return (tin * price[0] + tout * price[1]) / 1_000_000

    def check_and_reserve(self, client_ip: str, *, require_sdk: bool = True) -> None:
        now = time.monotonic()
        with self._lock:
            if require_sdk and (not self.project or not self._genai_installed()):
                raise HTTPException(
                    status_code=503,
                    detail="Live Vertex AI is not configured on this server (missing project or google-genai SDK).",
                )
            if self._runs_used >= self.max_runs:
                raise HTTPException(
                    status_code=429,
                    detail=f"Live AI demo quota reached ({self._runs_used}/{self.max_runs} runs). "
                    "Explore all 8 pre-verified pallets/click benchmarks or the $0 deterministic labs below.",
                )
            if self._spent_usd >= self.budget_usd:
                raise HTTPException(
                    status_code=429,
                    detail=f"Live AI spend cap reached (${self._spent_usd:.2f}/${self.budget_usd:.2f}). "
                    "Explore all 8 pre-verified pallets/click benchmarks or the $0 deterministic labs below.",
                )
            bucket = self._ip_hits.setdefault(client_ip, deque())
            cutoff = now - self.ip_window_s
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= self.ip_max_runs:
                raise HTTPException(
                    status_code=429,
                    detail=f"Rate limit reached: max {self.ip_max_runs} live Vertex AI runs per 10 minutes per visitor.",
                )
            bucket.append(now)
            self._runs_used += 1

    def record_usage(self, tokens: int, cost_usd: float) -> None:
        with self._lock:
            self._tokens_used += max(0, tokens)
            self._spent_usd += max(0.0, cost_usd)

    def refund_run(self, client_ip: str) -> None:
        with self._lock:
            if self._runs_used > 0:
                self._runs_used -= 1
            bucket = self._ip_hits.get(client_ip)
            if bucket:
                bucket.pop()

    def reset_for_tests(self) -> None:
        with self._lock:
            self._runs_used = 0
            self._spent_usd = 0.0
            self._tokens_used = 0
            self._ip_hits.clear()

    def call_vertex(self, model: str, system: str, user: str, temperature: float, max_tokens: int) -> tuple[str, int, int]:
        from google import genai
        from google.genai import types

        key = (self.project, self.location)
        with self._lock:
            if self._client is None or self._client_key != key:
                self._client = genai.Client(vertexai=True, project=self.project, location=self.location)
                self._client_key = key
            client = self._client

        resp = client.models.generate_content(
            model=model.split("/", 1)[-1],
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system,
                temperature=temperature,
                max_output_tokens=max_tokens,
                response_mime_type="application/json",
                thinking_config=types.ThinkingConfig(thinking_budget=512),
            ),
        )
        usage = getattr(resp, "usage_metadata", None)
        tin = getattr(usage, "prompt_token_count", 0) or 0
        tout = (getattr(usage, "candidates_token_count", 0) or 0) + (getattr(usage, "thoughts_token_count", 0) or 0)
        return resp.text or "", tin, tout


LIVE_AI_GUARD = LiveAIGuard()


def synthesize_and_audit(
    req: SynthesizeRequest,
    client_ip: str = "127.0.0.1",
    *,
    guard: LiveAIGuard | None = None,
    caller: CallerFn | None = None,
) -> dict[str, Any]:
    """Synthesize a fresh task via Vertex AI Gemini, then run live G0 safety, G3 AST mutation & blind G5 review."""
    g = guard or LIVE_AI_GUARD
    g.check_and_reserve(client_ip, require_sdk=(caller is None))
    call_fn = caller or g.call_vertex
    model = g.model
    t0 = time.perf_counter()

    total_in = 0
    total_out = 0
    try:
        # ---- Stage 1: Live Vertex AI Synthesis ----
        focus_line = f"Evaluator focus request: {req.focus.strip()}\n" if req.focus.strip() else ""
        synth_user = (
            f"Target file: {req.filename}\n"
            f"Strategy: {req.strategy}\n"
            f"Category: {req.category}\n"
            f"Difficulty: {req.difficulty}\n"
            f"{focus_line}\n"
            f"Starting Python code:\n```python\n{req.source_code}\n```"
        )
        raw_synth, tin1, tout1 = call_fn(model, SYNTHESIS_SYSTEM_PROMPT, synth_user, 0.25, 8192)
        total_in += tin1
        total_out += tout1
        synth = parse_json(raw_synth)

        title = str(synth.get("title") or "Synthesized Coding Task").strip()
        rationale = str(synth.get("rationale") or "").strip()
        rules = [str(r).strip() for r in (synth.get("rules") or []) if str(r).strip()]
        instruction_md = str(synth.get("instruction_md") or "").strip()
        solution_code = str(synth.get("solution_code") or "").strip()
        feature_tests_code = str(synth.get("feature_tests_code") or "").strip()

        # ---- Stage 2: Live Deterministic G0 Safety & Syntax Check ----
        cand = Candidate(
            task_id="live-ai-candidate",
            title=title,
            category=_parse_enum(Category, req.category, Category.VALIDATION),
            strategy=_parse_enum(Strategy, req.strategy, Strategy.RULE_MUTATION),
            difficulty=_parse_enum(Difficulty, req.difficulty, Difficulty.MEDIUM),
            rationale=rationale,
            rules=rules or ["Follow all stated specification requirements"],
        )
        safety_hits = (
            screen_candidate(cand, instruction_md)
            + screen_code({req.filename: solution_code}, is_tests=False)
            + screen_code({"tests/test_tf_live.py": feature_tests_code}, is_tests=True)
        )
        syntax_errors: list[str] = []
        for label, src in ((req.filename, solution_code), ("tests/test_tf_live.py", feature_tests_code)):
            if not src:
                syntax_errors.append(f"{label}: empty output")
                continue
            try:
                ast.parse(src)
            except SyntaxError as exc:
                syntax_errors.append(f"{label} line {exc.lineno or '?'}: {exc.msg}")
        g0_pass = not safety_hits and not syntax_errors and bool(instruction_md)
        g0_summary = (
            "All 3 safety layers & Python syntax checks passed"
            if g0_pass
            else "; ".join([*safety_hits, *syntax_errors][:4]) or "Incomplete specification"
        )

        # ---- Stage 3: Live Deterministic Unified Diff & G3 AST Mutation Engine ----
        patch_diff = "\n".join(
            difflib.unified_diff(
                req.source_code.splitlines(),
                solution_code.splitlines(),
                fromfile=f"a/{req.filename}",
                tofile=f"b/{req.filename}",
                n=3,
                lineterm="",
            )
        )
        mutants_out: list[dict[str, Any]] = []
        op_counts: dict[str, int] = {}
        if solution_code and not any(req.filename in e for e in syntax_errors):
            allowed = changed_lines(req.source_code, solution_code)
            muts = generate_mutants(req.filename, solution_code, allowed=allowed or None, limit=12)
            if not muts:
                muts = generate_mutants(req.filename, solution_code, allowed=None, limit=12)
            base_lines = ast.unparse(ast.parse(solution_code)).splitlines()
            for m in muts:
                kind = m.description.split()[0] if m.description else "other"
                op_counts[kind] = op_counts.get(kind, 0) + 1
                diff_str = "\n".join(
                    difflib.unified_diff(
                        base_lines,
                        m.source.splitlines(),
                        fromfile=f"a/{req.filename}",
                        tofile=f"b/{m.mutant_id}",
                        n=1,
                        lineterm="",
                    )
                )
                mutants_out.append({
                    "mutant_id": m.mutant_id,
                    "description": m.description,
                    "lineno": m.lineno,
                    "diff": diff_str,
                })
        g3_pass = len(mutants_out) > 0
        g3_summary = (
            f"{len(mutants_out)} single-change AST mutants generated across modified lines"
            if g3_pass
            else "No AST mutants generated (check solution syntax)"
        )

        # ---- Stage 4: Live Blind G5 Clarity & Realism Review (Sees Spec + Tests ONLY) ----
        review_user = (
            f"instruction.md:\n{instruction_md}\n\n"
            f"Hidden feature tests:\n=== FILE: tests/test_tf_live.py ===\n{feature_tests_code}"
        )
        raw_rev, tin2, tout2 = call_fn(model, _load_clarity_prompt(), review_user, 0.0, 4096)
        total_in += tin2
        total_out += tout2
        rev = parse_json(raw_rev)
        try:
            score = int(rev.get("score", 0))
        except (TypeError, ValueError):
            score = 0
        unspecified = [str(x) for x in (rev.get("unspecified_tested_behaviours") or [])]
        ambiguities = [str(x) for x in (rev.get("ambiguities") or [])]
        realistic = rev.get("realistic", True) is not False
        realism_issues = [str(x) for x in (rev.get("realism_issues") or [])]
        comments = str(rev.get("comments") or "").strip()[:1000]
        g5_pass = score >= 4 and not unspecified and realistic
        g5_summary = (
            f"score {score}/5, realistic, zero unspecified tested behaviours"
            if g5_pass
            else f"score {score}/5; unspecified={len(unspecified)}; realistic={realistic}"
        )

        run_cost = g.estimate_cost(model, total_in, total_out)
        g.record_usage(total_in + total_out, run_cost)

    except HTTPException:
        raise
    except Exception as exc:
        if total_in + total_out == 0:
            g.refund_run(client_ip)
        else:
            g.record_usage(total_in + total_out, g.estimate_cost(model, total_in, total_out))
        raise HTTPException(status_code=502, detail=f"Vertex AI synthesis error: {type(exc).__name__}: {exc}") from exc

    elapsed = round(time.perf_counter() - t0, 2)
    overall_pass = g0_pass and g3_pass and g5_pass
    return {
        "model": model,
        "location": g.location,
        "duration_s": elapsed,
        "tokens": {"input": total_in, "output": total_out, "total": total_in + total_out},
        "cost_usd": round(run_cost, 6),
        "overall_status": "READY_FOR_HARBOR" if overall_pass else "NEEDS_REPAIR",
        "quota": g.status(),
        "task": {
            "title": title,
            "strategy": req.strategy,
            "category": req.category,
            "difficulty": req.difficulty,
            "rationale": rationale,
            "rules": rules,
            "instruction_md": instruction_md,
            "solution_code": solution_code,
            "feature_tests_code": feature_tests_code,
            "patch_diff": patch_diff,
        },
        "gates": {
            "G0_safety": {
                "status": "pass" if g0_pass else "fail",
                "summary": g0_summary,
                "hits": safety_hits,
                "syntax_errors": syntax_errors,
            },
            "G3_mutation": {
                "status": "pass" if g3_pass else "fail",
                "summary": g3_summary,
                "total_mutants": len(mutants_out),
                "operator_counts": op_counts,
                "mutants": mutants_out,
            },
            "G5_clarity": {
                "status": "pass" if g5_pass else "fail",
                "summary": g5_summary,
                "score": score,
                "realistic": realistic,
                "unspecified_tested_behaviours": unspecified,
                "ambiguities": ambiguities,
                "realism_issues": realism_issues,
                "comments": comments,
            },
        },
    }
