"""C-15: single entry point for model calls - alias routing, disk cache, cost/token tracking, budget stop.

Requires the optional `agents` extra (litellm). Agents built with Google ADK can use the same model names
through `google.adk.models.lite_llm.LiteLlm`.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path


class BudgetExceeded(RuntimeError):
    pass


class CostTracker:
    def __init__(self, log_path: Path, budget_usd: float, max_tokens: int = 0):
        self.log_path = log_path
        self.budget_usd = budget_usd
        self.max_tokens = max_tokens  # hard stop that works even when model prices are unknown
        self.spent_usd = 0.0
        self.tokens = 0
        self.per_task: dict[str, dict[str, float]] = {}
        log_path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, *, task_id: str, stage: str, model: str, tokens: int, cost: float, latency_s: float) -> None:
        self.spent_usd += cost
        self.tokens += tokens
        t = self.per_task.setdefault(task_id, {"cost_usd": 0.0, "tokens": 0, "calls": 0})
        t["cost_usd"] += cost
        t["tokens"] += tokens
        t["calls"] += 1
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"task_id": task_id, "stage": stage, "model": model, "tokens": tokens,
                                 "cost_usd": cost, "latency_s": round(latency_s, 2), "ts": time.time()}) + "\n")

    def check(self) -> None:
        if self.budget_usd and self.spent_usd >= self.budget_usd:
            raise BudgetExceeded(f"Budget of ${self.budget_usd} reached (spent ${self.spent_usd:.2f}).")
        if self.max_tokens and self.tokens >= self.max_tokens:
            raise BudgetExceeded(f"Token cap of {self.max_tokens:,} reached (used {self.tokens:,}).")


class LLMGateway:
    def __init__(self, models: dict[str, str], tracker: CostTracker, cache_dir: Path | None = Path(".tf_cache")):
        self.models = models
        self.tracker = tracker
        self.cache_dir = cache_dir
        if cache_dir:
            cache_dir.mkdir(parents=True, exist_ok=True)

    def complete(self, alias: str, messages: list[dict], *, task_id: str = "-", stage: str = "-",
                 temperature: float = 0.2, json_mode: bool = False) -> str:
        import litellm  # optional dependency

        self.tracker.check()
        model = self.models[alias]
        key = hashlib.sha256(json.dumps([model, messages, temperature, json_mode]).encode()).hexdigest()
        cached = self.cache_dir / f"{key}.json" if self.cache_dir else None
        if cached and cached.exists():
            return json.loads(cached.read_text(encoding="utf-8"))["text"]

        start = time.monotonic()
        kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
        resp = litellm.completion(model=model, messages=messages, temperature=temperature, **kwargs)
        text = resp.choices[0].message.content or ""
        usage = getattr(resp, "usage", None)
        tokens = getattr(usage, "total_tokens", 0) or 0
        try:
            cost = float(litellm.completion_cost(completion_response=resp))
        except Exception:
            cost = 0.0
        self.tracker.record(task_id=task_id, stage=stage, model=model, tokens=tokens, cost=cost,
                            latency_s=time.monotonic() - start)
        if cached:
            cached.write_text(json.dumps({"text": text}), encoding="utf-8")
        return text
