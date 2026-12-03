"""C-15: thread-safe token and cost tracker with hard USD and token caps."""
from __future__ import annotations

import json
import threading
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
        self._lock = threading.Lock()
        log_path.parent.mkdir(parents=True, exist_ok=True)

    def record(self, *, task_id: str, stage: str, model: str, tokens: int, cost: float, latency_s: float) -> None:
        with self._lock:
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
        with self._lock:
            if self.budget_usd and self.spent_usd >= self.budget_usd:
                raise BudgetExceeded(f"Budget of ${self.budget_usd} reached (spent ${self.spent_usd:.2f}).")
            if self.max_tokens and self.tokens >= self.max_tokens:
                raise BudgetExceeded(f"Token cap of {self.max_tokens:,} reached (used {self.tokens:,}).")
