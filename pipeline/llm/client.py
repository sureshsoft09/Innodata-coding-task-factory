"""Model clients behind one small interface, so every generation step is provider-neutral and testable.

    client.complete_json(alias, system, user, task_id=..., stage=...) -> dict

Backends
- VertexClient : Gemini on Vertex AI through the google-genai SDK, authenticated with gcloud Application
                 Default Credentials (`gcloud auth application-default login`). No API key in code.
- LiteLLMClient: any provider LiteLLM supports (Anthropic, OpenAI, Gemini API key, ...).
- FakeClient   : scripted responses for tests and offline demos. Never calls a network.

All backends share: alias -> model mapping (configs/models.yaml), JSON parsing with one retry, disk cache,
token + cost logging, and a hard budget stop.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from .gateway import BudgetExceeded, CostTracker

__all__ = ["LLMClient", "VertexClient", "LiteLLMClient", "FakeClient", "BudgetExceeded", "make_client",
           "parse_json"]


def parse_json(text: str) -> dict:
    """Parse a JSON object from model output (tries raw JSON first so inner ``` code blocks don't confuse it)."""
    text = text.strip()
    if text.startswith("{"):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
    # Only strip outer markdown code fences if the whole reply is wrapped in a fence
    outer = re.match(r"^```(?:json)?\s*(.*?)\s*```$", text, flags=re.DOTALL)
    if outer:
        text = outer.group(1).strip()
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in model output")
    obj = json.loads(text[start:end + 1])
    if not isinstance(obj, dict):
        raise ValueError("top-level JSON value is not an object")
    return obj


class LLMClient:
    """Base class: subclasses implement `_call(model, system, user, temperature) -> (text, in_tok, out_tok)`."""

    provider = "base"

    def __init__(self, models: dict[str, str], tracker: CostTracker, prices: dict[str, list[float]] | None = None,
                 cache_dir: Path | None = None):
        self.models = models
        self.tracker = tracker
        self.prices = prices or {}
        self.cache_dir = cache_dir
        if cache_dir:
            cache_dir.mkdir(parents=True, exist_ok=True)

    # -- to implement -------------------------------------------------------------------------------
    def _call(self, model: str, system: str, user: str, temperature: float) -> tuple[str, int, int]:
        raise NotImplementedError

    # -- shared -------------------------------------------------------------------------------------
    retry_delays_s: tuple[float, ...] = (10, 30, 60, 120)  # backoff for rate limits / transient errors

    @staticmethod
    def _is_transient(exc: Exception) -> bool:
        code = getattr(exc, "code", None) or getattr(exc, "status_code", None)
        text = str(exc)
        return code in (429, 500, 502, 503, 504) or "RESOURCE_EXHAUSTED" in text or "UNAVAILABLE" in text

    def _call_with_retry(self, model: str, system: str, user: str, temperature: float) -> tuple[str, int, int]:
        for delay in (*self.retry_delays_s, None):
            try:
                return self._call(model, system, user, temperature)
            except Exception as exc:
                if delay is None or not self._is_transient(exc):
                    raise
                time.sleep(delay)
        raise RuntimeError("unreachable")

    def model_for(self, alias: str) -> str:
        if alias not in self.models:
            raise KeyError(f"No model configured for alias '{alias}' (configs/models.yaml)")
        return self.models[alias]

    def _cost(self, model: str, tin: int, tout: int) -> float:
        price = self.prices.get(model) or self.prices.get(model.split("/")[-1])
        if not price:
            return 0.0
        return (tin * price[0] + tout * price[1]) / 1_000_000

    def complete_json(self, alias: str, system: str, user: str, *, task_id: str = "-", stage: str = "-",
                      temperature: float = 0.2) -> dict[str, Any]:
        self.tracker.check()
        model = self.model_for(alias)
        key = hashlib.sha256(json.dumps([self.provider, model, system, user, temperature]).encode()).hexdigest()
        cached = self.cache_dir / f"{key}.json" if self.cache_dir else None
        if cached and cached.exists():
            return json.loads(cached.read_text(encoding="utf-8"))

        prompt = user
        last_err: Exception | None = None
        last_text = ""
        for _attempt in range(2):
            start = time.monotonic()
            text, tin, tout = self._call_with_retry(model, system, prompt, temperature)
            self.tracker.record(task_id=task_id, stage=stage, model=model, tokens=tin + tout,
                                cost=self._cost(model, tin, tout), latency_s=time.monotonic() - start)
            try:
                data = parse_json(text)
                break
            except (ValueError, json.JSONDecodeError) as exc:
                last_err = exc
                last_text = text
                prompt = user + "\n\nYour previous reply was not valid JSON. Reply with ONE valid JSON object only."
        else:
            reason = getattr(self, "last_finish_reason", None)
            raise ValueError(f"{stage}: model did not return valid JSON: {last_err} "
                             f"(finish_reason={reason}, reply_chars={len(last_text)}, "
                             f"reply_start={last_text[:120]!r})")
        if cached:
            cached.write_text(json.dumps(data), encoding="utf-8")
        return data


class VertexClient(LLMClient):
    """Gemini on Vertex AI. Needs env GOOGLE_CLOUD_PROJECT and GOOGLE_CLOUD_LOCATION (or constructor args)."""

    provider = "vertex"

    def __init__(self, *args, project: str | None = None, location: str | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        from google import genai  # optional dependency: pip install google-genai

        # TASKFACTORY_* names win over the generic GOOGLE_CLOUD_* ones, because other tools on the machine
        # may set GOOGLE_CLOUD_PROJECT for their own (different) project.
        project = (project or os.environ.get("TASKFACTORY_GCP_PROJECT")
                   or os.environ.get("GOOGLE_CLOUD_PROJECT"))
        location = (location or os.environ.get("TASKFACTORY_GCP_LOCATION")
                    or os.environ.get("GOOGLE_CLOUD_LOCATION") or "us-central1")
        if not project:
            raise RuntimeError("Set TASKFACTORY_GCP_PROJECT (and optionally TASKFACTORY_GCP_LOCATION) in .env.")
        self.project, self.location = project, location
        self._client = genai.Client(vertexai=True, project=project, location=location)

    def _call(self, model: str, system: str, user: str, temperature: float) -> tuple[str, int, int]:
        from google.genai import types

        resp = self._client.models.generate_content(
            model=model.split("/", 1)[-1],
            contents=user,
            config=types.GenerateContentConfig(system_instruction=system, temperature=temperature,
                                               response_mime_type="application/json"),
        )
        usage = getattr(resp, "usage_metadata", None)
        tin = getattr(usage, "prompt_token_count", 0) or 0
        tout = (getattr(usage, "candidates_token_count", 0) or 0) + (getattr(usage, "thoughts_token_count", 0) or 0)
        cands = getattr(resp, "candidates", None) or []
        self.last_finish_reason = str(getattr(cands[0], "finish_reason", None)) if cands else "NO_CANDIDATES"
        return resp.text or "", tin, tout  # thinking tokens are billed as output, so they count toward caps


class LiteLLMClient(LLMClient):
    provider = "litellm"

    def _call(self, model: str, system: str, user: str, temperature: float) -> tuple[str, int, int]:
        import litellm  # optional dependency

        resp = litellm.completion(model=model, temperature=temperature,
                                  messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        usage = getattr(resp, "usage", None)
        return (resp.choices[0].message.content or "", getattr(usage, "prompt_tokens", 0) or 0,
                getattr(usage, "completion_tokens", 0) or 0)


Responder = Callable[[str, str, str], "dict | str"]  # (stage, system, user) -> JSON dict or raw text


class FakeClient(LLMClient):
    """Scripted model for tests. `script` maps stage name -> list of responses (consumed in order) or a
    callable. Raises if a stage has no response left, so tests notice unexpected calls."""

    provider = "fake"

    def __init__(self, script: dict[str, list | Responder], tracker: CostTracker, models: dict[str, str] | None = None):
        aliases = ["planner", "spec_writer", "coder", "test_writer", "reviewer", "repair", "cheap_dev"]
        super().__init__(models or {a: f"fake/{a}" for a in aliases}, tracker)
        self.script = {k: (list(v) if isinstance(v, list) else v) for k, v in script.items()}
        self.calls: list[str] = []
        self._stage = "-"

    def complete_json(self, alias, system, user, *, task_id="-", stage="-", temperature=0.2):
        self._stage = stage
        return super().complete_json(alias, system, user, task_id=task_id, stage=stage, temperature=temperature)

    def _call(self, model: str, system: str, user: str, temperature: float) -> tuple[str, int, int]:
        stage = self._stage
        self.calls.append(stage)
        entry = self.script.get(stage)
        if entry is None:
            raise KeyError(f"FakeClient: no scripted response for stage '{stage}'")
        if callable(entry):
            out = entry(stage, system, user)
        else:
            if not entry:
                raise KeyError(f"FakeClient: scripted responses for stage '{stage}' are used up")
            out = entry.pop(0)
        text = out if isinstance(out, str) else json.dumps(out)
        return text, len(system + user) // 4, len(text) // 4


def make_client(kind: str, models: dict[str, str], tracker: CostTracker, prices: dict | None = None,
                cache_dir: Path | None = Path(".tf_cache")) -> LLMClient:
    if kind == "vertex":
        return VertexClient(models, tracker, prices, cache_dir)
    if kind == "litellm":
        return LiteLLMClient(models, tracker, prices, cache_dir)
    raise ValueError(f"Unknown LLM backend '{kind}' (use vertex or litellm; FakeClient is for tests)")
