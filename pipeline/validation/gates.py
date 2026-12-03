"""C-08: validation gates G0-G6. Every candidate task must pass these before it is shipped.

G0 structure, leaks & safety | G1 starting state: regression passes, feature tests FAIL
G2 reference solution        | G3 mutation testing         | G4 partial solutions
G5 clarity review (LLM)      | G5b Harbor nop/oracle check | G6 agent solvability
"""
from __future__ import annotations

import json
import shutil
import time
from collections.abc import Callable
from pathlib import Path

from ..adapters import TestAdapter, TestReport
from ..ingestion import Baseline
from ..models import GateResult, GateStatus, RepoConfig, RunConfig, TaskDraft
from ..utils.executor import Executor
from ..utils.workspace import new_workspace, read_tree, write_files
from .leak_detector import detect_leaks, missing_interfaces
from .mutation import changed_lines, generate_mutants
from .safety import screen_draft

Reviewer = Callable[[TaskDraft], GateResult]


class Validator:
    def __init__(self, cfg: RunConfig, repo_cfg: RepoConfig, adapter: TestAdapter, executor: Executor,
                 baseline: Baseline, work_dir: Path, reviewer: Reviewer | None = None):
        self.cfg = cfg
        self.repo_cfg = repo_cfg
        self.adapter = adapter
        self.executor = executor
        self.baseline = baseline
        self.flaky = set(baseline.flaky)
        self.work_dir = work_dir
        self.reviewer = reviewer

    # ------------------------------------------------------------------ helpers
    def _run(self, ws: Path, selectors: list[str]) -> TestReport:
        return self.adapter.run(self.executor, ws, selectors, self.cfg.test_timeout_s)

    def _run_variants(self, ws: Path, selectors: list[str], variants: list[tuple[str, dict[str, str]]],
                      restore: dict[str, str]) -> dict[str, bool]:
        """Run each variant against `selectors` in one process (batch_runner.py). Returns id -> caught.

        A variant counts as caught when the tests fail, error, or hang (timeout). After a timeout the batch
        resumes with the remaining variants.
        """
        shutil.copy(Path(__file__).with_name("batch_runner.py"), ws / ".tf_batch_runner.py")
        spec, results = ws / ".tf_spec.json", ws / ".tf_results.jsonl"
        spec.write_text(json.dumps({"selectors": selectors, "restore": restore,
                                    "variants": [{"id": i, "files": f} for i, f in variants]}), encoding="utf-8")
        results.unlink(missing_ok=True)
        started: set[str] = set()
        exit_codes: dict[str, int] = {}
        for _attempt in range(len(variants) + 1):
            remaining = len(variants) - len(started)
            self.executor.run(["python", ".tf_batch_runner.py", spec.name, results.name], ws,
                              max(60, 15 * remaining))
            if results.exists():
                for line in results.read_text(encoding="utf-8").splitlines():
                    rec = json.loads(line)
                    started.add(rec["id"])
                    if rec["status"] == "done":
                        exit_codes[rec["id"]] = rec["exit_code"]
            if len(started) >= len(variants):
                break
        write_files(ws, restore)  # a timeout may have left a variant on disk
        for p in (spec, results, ws / ".tf_batch_runner.py"):
            p.unlink(missing_ok=True)
        # done -> caught if tests did not pass; started but not done -> hung -> caught; never started -> not caught
        return {i: (exit_codes[i] != 0) if i in exit_codes else (i in started) for i, _ in variants}

    def _regression_selectors(self, ws: Path) -> list[str]:
        return [s for s in self.repo_cfg.regression_tests if (ws / s.split("::")[0]).exists()]

    def _dedup_selectors(self, reg_sel: list[str], feat_files: list[str]) -> list[str]:
        """Avoid double-collecting feature test files already inside a regression directory selector."""
        out = list(reg_sel)
        reg_dirs = {s.rstrip("/") for s in reg_sel if "::" not in s and not s.endswith(".py")}
        for f in feat_files:
            if f in out:
                continue
            if any(f.startswith(d + "/") for d in reg_dirs):
                continue
            out.append(f)
        return out

    @staticmethod
    def _gate(name: str, ok: bool, summary: str, start: float, **details) -> GateResult:
        return GateResult(gate=name, status=GateStatus.PASS if ok else GateStatus.FAIL, summary=summary,
                          details=details, duration_s=round(time.monotonic() - start, 2))

    @staticmethod
    def _skip(name: str, why: str) -> GateResult:
        return GateResult(gate=name, status=GateStatus.SKIPPED, summary=why)

    # ------------------------------------------------------------------ main entry
    def validate(self, draft: TaskDraft, starting_dir: Path) -> tuple[list[GateResult], bool, list[str]]:
        starting = read_tree(starting_dir)
        results: list[GateResult] = [self.g0_structure(draft, starting)]
        ws = new_workspace(starting_dir, self.work_dir, f"val_{draft.candidate.task_id}")
        guard_nodes: set[str] = set()
        try:
            if results[-1].status == GateStatus.PASS:
                g1 = self.g1_starting_state(draft, ws)
                results.append(g1)
                guard_nodes = set(g1.details.get("feature_already_passing_nodes") or [])
            if results[-1].status == GateStatus.PASS:
                results.append(self.g2_reference(draft, ws, guard_nodes))
            if results[-1].status == GateStatus.PASS:
                results.append(self.g3_mutation(draft, ws, starting))
                results.append(self.g4_partials(draft, ws))
                results.append(self.g5_clarity(draft))
            done = {r.gate for r in results}
            for g in ("G1_starting_state", "G2_reference", "G3_mutation", "G4_partial", "G5_clarity"):
                if g not in done:
                    results.append(self._skip(g, "not run: an earlier gate failed"))
            results.append(self._skip("G6_agents", "run separately with `taskfactory evaluate` (Harbor + agents)"))
        finally:
            shutil.rmtree(ws, ignore_errors=True)
        return results, *self._decide(results)

    def _decide(self, results: list[GateResult]) -> tuple[bool, list[str]]:
        reasons = [f"{r.gate}: {r.summary}" for r in results if r.status == GateStatus.FAIL]
        by = {r.gate: r for r in results}
        for g in ("G0_structure", "G1_starting_state", "G2_reference", "G3_mutation"):
            if by[g].status != GateStatus.PASS and not any(x.startswith(g) for x in reasons):
                reasons.append(f"{g}: {by[g].summary}")
        if self.cfg.require_llm_gates:
            for g in ("G4_partial", "G5_clarity"):
                if by[g].status == GateStatus.SKIPPED:
                    reasons.append(f"{g}: required but skipped")
        return not reasons, reasons

    # ------------------------------------------------------------------ gates
    def g0_structure(self, draft: TaskDraft, starting: dict[str, str]) -> GateResult:
        t = time.monotonic()
        problems: list[str] = []
        if len(draft.instruction.strip()) < 80:
            problems.append("instruction too short")
        if not draft.candidate.rules:
            problems.append("candidate has no explicit rules")
        if not draft.solution_files:
            problems.append("no solution files")
        if not draft.feature_test_files:
            problems.append("no feature tests")
        leaks = detect_leaks(starting, draft)
        missing = missing_interfaces(starting, draft)
        if missing:
            problems.append(f"tests use interfaces not named in instruction: {missing}")
        safety = screen_draft(draft)
        ok = not problems and not leaks and not safety
        summary = "structure ok, no leaks, safety screen clean" if ok else "; ".join(safety + problems + leaks)
        return self._gate("G0_structure", ok, summary, t, problems=problems, leaks=leaks, safety=safety)

    def g1_starting_state(self, draft: TaskDraft, ws: Path) -> GateResult:
        t = time.monotonic()
        reg_sel = self._regression_selectors(ws)
        reg = self._run(ws, reg_sel) if reg_sel else TestReport()
        broken = sorted(reg.not_passed - self.flaky)
        write_files(ws, draft.feature_test_files)
        feat = self._run(ws, list(draft.feature_test_files))
        n = max(1, len(feat.cases))
        fail_ratio = len(feat.not_passed) / n
        already_passing = sorted(feat.passed)
        already_passing_nodes = sorted(k for k, v in feat.node_cases.items() if v == "passed")
        failing_nodes = sorted(k for k, v in feat.node_cases.items() if v in ("failed", "error"))
        # Feature tests that already pass are moved to pass_to_pass.json as guard tests during packaging,
        # so Harbor nop reward is guaranteed to be 0.0 as long as fail_to_pass is non-empty.
        ok = (not broken and not reg.timed_out and bool(feat.not_passed)
              and fail_ratio >= self.cfg.min_feature_fail_ratio)
        if broken:
            summary = f"{len(broken)} regression tests fail on the starting state"
        elif not feat.not_passed or fail_ratio < self.cfg.min_feature_fail_ratio:
            summary = (f"only {fail_ratio:.0%} of feature tests fail before the change, need "
                       f"{self.cfg.min_feature_fail_ratio:.0%} (feature exists or tests weak)")
        else:
            guards = f", {len(already_passing)} guard tests moved to pass_to_pass" if already_passing else ""
            summary = (f"regression {len(reg.passed)} pass; {len(feat.not_passed)}/{len(feat.cases)} feature "
                       f"tests fail before the change{guards}")
        return self._gate(
            "G1_starting_state", ok, summary, t,
            regression_counts=reg.counts(), regression_broken=broken,
            feature_counts=feat.counts(), feature_fail_ratio=round(fail_ratio, 3),
            feature_already_passing=already_passing,
            feature_already_passing_nodes=already_passing_nodes,
            feature_failing_nodes=failing_nodes,
        )

    def g2_reference(self, draft: TaskDraft, ws: Path, guard_nodes: set[str] | None = None) -> GateResult:
        t = time.monotonic()
        write_files(ws, draft.solution_files)
        reg_sel = self._regression_selectors(ws)
        feat_sel = list(draft.feature_test_files)
        selectors = self._dedup_selectors(reg_sel, feat_sel)
        runs = []
        last_all_nodes: dict[str, str] = {}
        for _ in range(max(1, self.cfg.reference_runs)):
            rep = self._run(ws, selectors)
            last_all_nodes = rep.node_cases
            runs.append({
                "failing": sorted(rep.not_passed - self.flaky),
                "counts": rep.counts(),
                "timed_out": rep.timed_out,
                "all_ok": bool(rep.cases) and not (rep.not_passed - self.flaky) and not rep.timed_out,
                "tail": "" if rep.all_passed else rep.raw_output[-1500:],
            })

        # Partition exact pytest node IDs for SWE-bench-style fail_to_pass.json & pass_to_pass.json
        feat_file_set = set(feat_sel)
        guards = guard_nodes or set()
        feat_passing_nodes = sorted(
            nid for nid, st in last_all_nodes.items()
            if st == "passed" and nid.split("::", 1)[0] in feat_file_set
        )
        fail_to_pass_nodes = [nid for nid in feat_passing_nodes if nid not in guards]
        pass_to_pass_nodes = sorted(
            (set(self.baseline.stable_passing_nodes) | guards)
            - set(fail_to_pass_nodes)
        )

        ok = all(r["all_ok"] for r in runs) and (bool(fail_to_pass_nodes) or not last_all_nodes)
        if not all(r["all_ok"] for r in runs):
            summary = f"reference fails: {runs[-1]['failing'][:5]}"
        elif last_all_nodes and not fail_to_pass_nodes:
            summary = "no fail_to_pass feature tests collected (all feature tests already passed at G1)"
        else:
            summary = (f"reference passes all tests in {len(runs)}/{len(runs)} runs "
                       f"({len(fail_to_pass_nodes)} fail_to_pass, {len(pass_to_pass_nodes)} pass_to_pass)")
        return self._gate(
            "G2_reference", ok, summary, t,
            runs=runs,
            fail_to_pass=fail_to_pass_nodes,
            pass_to_pass=pass_to_pass_nodes,
        )

    def g3_mutation(self, draft: TaskDraft, ws: Path, starting: dict[str, str]) -> GateResult:
        t = time.monotonic()
        feature_sel = list(draft.feature_test_files)
        mutants = []
        for rel, src in draft.solution_files.items():
            if rel.endswith(".py") and rel not in draft.feature_test_files:
                try:
                    mutants += generate_mutants(rel, src, changed_lines(starting.get(rel), src))
                except SyntaxError:
                    continue
        if len(mutants) > self.cfg.max_mutants:
            step = len(mutants) / self.cfg.max_mutants
            mutants = [mutants[int(i * step)] for i in range(self.cfg.max_mutants)]
        if not mutants:
            return self._gate("G3_mutation", False, "no mutants could be generated", t)
        outcome = self._run_variants(ws, feature_sel, [(m.mutant_id, {m.file: m.source}) for m in mutants],
                                     draft.solution_files)
        killed, survivors = 0, []
        for m in mutants:
            if outcome[m.mutant_id]:
                killed += 1
            else:
                survivors.append({"id": m.mutant_id, "line": m.lineno, "change": m.description})
        rate = killed / len(mutants)
        ok = rate >= self.cfg.mutation_kill_threshold
        summary = f"kill rate {rate:.0%} ({killed}/{len(mutants)}), threshold {self.cfg.mutation_kill_threshold:.0%}"
        return self._gate("G3_mutation", ok, summary, t, mutants=len(mutants), killed=killed,
                          kill_rate=round(rate, 3), survivors=survivors)

    def g4_partials(self, draft: TaskDraft, ws: Path) -> GateResult:
        if not draft.partial_solutions:
            return self._skip("G4_partial", "no partial solutions provided")
        t = time.monotonic()
        feature_sel = list(draft.feature_test_files)
        outcome = self._run_variants(ws, feature_sel, list(draft.partial_solutions.items()), draft.solution_files)
        results = {name: "caught" if outcome[name] else "NOT caught" for name in draft.partial_solutions}
        missed = [k for k, v in results.items() if v != "caught"]
        ok = not missed
        summary = (f"all {len(results)} partial solutions caught" if ok else f"partial solutions pass tests: {missed}")
        return self._gate("G4_partial", ok, summary, t, partials=results)

    def g5_clarity(self, draft: TaskDraft) -> GateResult:
        if self.reviewer is None:
            return self._skip("G5_clarity", "LLM clarity reviewer not configured")
        return self.reviewer(draft)
