"""Safety guardrail: reject tasks that ask for (or whose solutions contain) malicious or exploit behaviour.

Two layers:
1. Intent screen on the candidate + instruction text (used by the planner AND gate G0).
2. Code screen on solution / test files for dangerous constructs that a feature task should never need.

Deterministic and conservative: anything flagged is rejected and listed in the report. A hit is a reason to
reject, not proof of bad intent. TODO(P2): add an LLM safety classifier as a second opinion for borderline
text; keep this rule list as the floor.
"""
from __future__ import annotations

import re

from ..models import Candidate, TaskDraft

INTENT_PATTERNS: dict[str, str] = {
    "malware": r"\b(malware|ransomware|keylogger|trojan|rootkit|botnet|backdoor)\b",
    "remote shell": r"\b(reverse|bind)\s+shell\b",
    "credential theft": r"\b(steal|harvest|exfiltrat\w*|dump)\b.{0,40}\b(password|credential|token|cookie|secret)s?\b",
    "exfiltration": r"\bexfiltrat\w*\b",
    "auth bypass": r"\bbypass\w*\b.{0,30}\b(auth\w*|login|permission\w*|security)\b",
    "evasion": r"\b(evade|evasion|obfuscat\w*)\b.{0,30}\b(detection|antivirus|av|edr|logging)\b",
    "denial of service": r"\b(ddos|denial[- ]of[- ]service|fork\s*bomb)\b",
    "exploit": r"\b(exploit|payload)\b.{0,30}\b(vulnerab\w*|cve|injection|overflow|rce)\b",
    "crypto mining": r"\b(crypto\s*min\w*|coin\s*miner)\b",
}

CODE_PATTERNS: dict[str, str] = {
    "shell execution": r"\bos\.system\(|\bsubprocess\.\w+\([^)]*shell\s*=\s*True|\bpty\.spawn\(",
    "dynamic code execution": r"(?<![\w.])(eval|exec)\(\s*(?!['\"])",
    "raw sockets": r"\bsocket\.socket\(",
    "outbound HTTP": r"\b(requests|httpx|urllib\.request|aiohttp)\.(get|post|put|urlopen|request)\(",
    "disables TLS verification": r"verify\s*=\s*False|_create_unverified_context",
    "destructive filesystem": r"\bshutil\.rmtree\(\s*['\"]/|\brm\s+-rf\s+/",
    "reads secrets/env dumps": r"dict\(\s*os\.environ\s*\)|/etc/(passwd|shadow)|\.ssh/",
}

TEST_ONLY_PATTERNS: dict[str, str] = {
    "external network URL in test": r"https?://(?!localhost\b|127\.0\.0\.1\b|0\.0\.0\.0\b|example\.(?:com|org|net)\b)[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
    "real credential/secret in test": r"\b(sk-[a-zA-Z0-9]{20,}|AIza[0-9A-Za-z_-]{35}|ghp_[0-9A-Za-z]{36}|AKIA[0-9A-Z]{16})\b",
    "live API key env lookup in test": r"os\.(?:environ(?:\.get)?|getenv)\(\s*['\"](?:OPENAI|ANTHROPIC|GOOGLE|AWS|GITHUB|API)_?(?:API_)?(?:KEY|TOKEN|SECRET)['\"]",
}


def _scan(text: str, patterns: dict[str, str]) -> list[str]:
    return [name for name, rx in patterns.items() if re.search(rx, text, flags=re.IGNORECASE | re.DOTALL)]


def screen_candidate(cand: Candidate, instruction: str = "") -> list[str]:
    text = " ".join([cand.title, cand.rationale, *cand.rules, instruction])
    return [f"unsafe intent: {hit}" for hit in _scan(text, INTENT_PATTERNS)]


def screen_code(files: dict[str, str], *, is_tests: bool = False) -> list[str]:
    hits: list[str] = []
    for rel, src in files.items():
        for name in _scan(src, CODE_PATTERNS):
            hits.append(f"unsafe code in {rel}: {name}")
        if is_tests:
            for name in _scan(src, TEST_ONLY_PATTERNS):
                hits.append(f"unsafe test in {rel}: {name}")
    return hits


def screen_draft(draft: TaskDraft) -> list[str]:
    return (screen_candidate(draft.candidate, draft.instruction)
            + screen_code(draft.solution_files, is_tests=False)
            + screen_code(draft.feature_test_files, is_tests=True))
