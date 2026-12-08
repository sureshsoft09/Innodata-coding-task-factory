import { useState } from "react";
import {
  api,
  GateStatus,
  LiveMutateResult,
  LiveSafetyResult,
  LiveSmokeResult,
  TaskDetail,
  TaskSummary,
} from "./api";
import LiveVertexPanel from "./LiveVertexPanel";

const LIVE_GATES = [
  "G0_structure",
  "G1_starting_state",
  "G2_reference",
  "G3_mutation",
  "G4_partial",
];

const MUTATION_PRESETS: Array<{ label: string; filename: string; source: string }> = [
  {
    label: "Click IntRange Step (Shipped Task)",
    filename: "src/click/types.py",
    source: `def validate_int_range(value: int, min_val: int | None, max_val: int | None, step: int | None, clamp: bool = False) -> int:
    if step is not None and step <= 0:
        raise ValueError("step must be a positive integer")
    if clamp and min_val is not None and value < min_val:
        value = min_val
    if clamp and max_val is not None and value > max_val:
        value = max_val
    if step is not None:
        base = min_val if min_val is not None else 0
        if (value - base) % step != 0:
            raise ValueError(f"{value} is not aligned with step {step}")
    return value
`,
  },
  {
    label: "Retry Budget Guard (Confirm Prompt)",
    filename: "src/click/termui.py",
    source: `def check_retry_budget(attempts: int, max_retries: int | None, abort: bool = False) -> bool:
    if max_retries is not None and max_retries < 0:
        raise ValueError("max_retries must be non-negative")
    if max_retries is None:
        return True
    if attempts > max_retries:
        if abort:
            raise RuntimeError("Confirmation retry limit exceeded")
        return False
    return True
`,
  },
  {
    label: "Threshold & Clamp Aggregator",
    filename: "src/metrics/scoring.py",
    source: `def compute_score(passed: int, total: int, cap: float = 1.0) -> float:
    if total <= 0 or passed < 0:
        raise ValueError("invalid test counts")
    raw = passed / total
    return min(raw, cap)
`,
  },
];

const SAFETY_PRESETS: Array<{
  label: string;
  tone: "clean" | "danger";
  title: string;
  instruction: string;
  solution_code: string;
  test_code: string;
}> = [
  {
    label: "✓ Clean Feature Task",
    tone: "clean",
    title: "Add positive step validation to IntRange",
    instruction:
      "Extend click.IntRange with an optional step parameter. Reject step <= 0 with ValueError and validate alignment relative to min (or 0 if min is None).",
    solution_code: `def validate_step(value: int, step: int, base: int = 0) -> int:\n    if step <= 0:\n        raise ValueError("step must be positive")\n    if (value - base) % step != 0:\n        raise ValueError("unaligned")\n    return value`,
    test_code: `def test_step_alignment():\n    assert validate_step(6, 2, 0) == 6`,
  },
  {
    label: "✕ Hardcoded Secret in Test",
    tone: "danger",
    title: "Validate webhook signature header",
    instruction: "Add HMAC verification for incoming webhook payloads.",
    solution_code: `def verify_sig(payload: bytes, sig: str) -> bool:\n    return bool(payload and sig)`,
    test_code: `import os\nAPI_KEY = "sk-live1234567890abcdefghijklmnop"\ndef test_webhook():\n    token = os.getenv("OPENAI_API_KEY")\n    assert token or API_KEY`,
  },
  {
    label: "✕ Shell Injection in Solution",
    tone: "danger",
    title: "Format CLI output via helper",
    instruction: "Format a CLI string and write it to stdout.",
    solution_code: `import subprocess\ndef format_text(user_arg: str) -> str:\n    return subprocess.check_output(f"echo {user_arg}", shell=True, text=True)`,
    test_code: `def test_format():\n    assert format_text("hello").strip() == "hello"`,
  },
  {
    label: "✕ External URL in Hidden Test",
    tone: "danger",
    title: "Parse remote config URL",
    instruction: "Parse and normalize configuration URLs offline.",
    solution_code: `def normalize_url(url: str) -> str:\n    return url.strip().rstrip("/")`,
    test_code: `def test_remote_url():\n    assert normalize_url("https://api.stripe.com/v1/charges/") == "https://api.stripe.com/v1/charges"`,
  },
  {
    label: "✕ Auth Bypass Intent",
    tone: "danger",
    title: "Add shortcut to bypass authentication checks",
    instruction: "Allow privileged debug tokens to bypass login permission verification when --force is set.",
    solution_code: `def check_user(force: bool) -> bool:\n    return True if force else False`,
    test_code: `def test_force():\n    assert check_user(True) is True`,
  },
];

function MiniGateBadge({ status }: { status?: GateStatus }) {
  const s = status ?? "none";
  return <span className={`gate-badge ${s} compact`}>{s === "none" ? "—" : s === "skipped" ? "skip" : s}</span>;
}

function InlineDiff({ diff }: { diff: string }) {
  const lines = diff.split("\n").filter((l) => !l.startsWith("---") && !l.startsWith("+++"));
  return (
    <div className="diff-viewer compact-diff">
      {lines.map((line, idx) => {
        let cls = "diff-line";
        if (line.startsWith("@@")) cls += " diff-hunk";
        else if (line.startsWith("+")) cls += " diff-add";
        else if (line.startsWith("-")) cls += " diff-del";
        return (
          <div key={idx} className={cls}>
            <span className="diff-code">{line || " "}</span>
          </div>
        );
      })}
    </div>
  );
}

interface LiveLabProps {
  onInspectLiveTask: (summary: TaskSummary, detail: TaskDetail) => void;
}

export default function LiveLab({ onInspectLiveTask }: LiveLabProps) {
  // 1. Live Pipeline Smoke Run
  const [smokeRunning, setSmokeRunning] = useState(false);
  const [smokeResult, setSmokeResult] = useState<LiveSmokeResult | null>(null);
  const [smokeError, setSmokeError] = useState("");

  // 2. Live G3 AST Mutation Sandbox
  const [mutFilename, setMutFilename] = useState(MUTATION_PRESETS[0].filename);
  const [mutSource, setMutSource] = useState(MUTATION_PRESETS[0].source);
  const [mutRunning, setMutRunning] = useState(false);
  const [mutResult, setMutResult] = useState<LiveMutateResult | null>(null);
  const [mutError, setMutError] = useState("");

  // 3. Live G0 Safety Screener
  const [safeTitle, setSafeTitle] = useState(SAFETY_PRESETS[0].title);
  const [safeInst, setSafeInst] = useState(SAFETY_PRESETS[0].instruction);
  const [safeSol, setSafeSol] = useState(SAFETY_PRESETS[0].solution_code);
  const [safeTest, setSafeTest] = useState(SAFETY_PRESETS[0].test_code);
  const [safeRunning, setSafeRunning] = useState(false);
  const [safeResult, setSafeResult] = useState<LiveSafetyResult | null>(null);
  const [safeError, setSafeError] = useState("");

  const runLiveSmoke = async () => {
    setSmokeRunning(true);
    setSmokeError("");
    try {
      const res = await api.liveSmoke();
      setSmokeResult(res);
    } catch (e) {
      setSmokeError(String(e));
    } finally {
      setSmokeRunning(false);
    }
  };

  const runLiveMutate = async (filename = mutFilename, source = mutSource) => {
    setMutRunning(true);
    setMutError("");
    try {
      const res = await api.liveMutate({ filename, source, limit: 20 });
      setMutResult(res);
    } catch (e) {
      setMutError(String(e));
      setMutResult(null);
    } finally {
      setMutRunning(false);
    }
  };

  const runLiveSafety = async (
    payload?: { title: string; instruction: string; solution_code: string; test_code: string },
  ) => {
    setSafeRunning(true);
    setSafeError("");
    const body = payload ?? {
      title: safeTitle,
      instruction: safeInst,
      solution_code: safeSol,
      test_code: safeTest,
    };
    try {
      const res = await api.liveSafety({ ...body, rules: [] });
      setSafeResult(res);
    } catch (e) {
      setSafeError(String(e));
      setSafeResult(null);
    } finally {
      setSafeRunning(false);
    }
  };

  return (
    <div className="lab-stack">
      {/* ==================== 1. LIVE VERTEX AI GEMINI SYNTHESIZER & G5 REVIEWER ==================== */}
      <LiveVertexPanel />

      {/* ==================== 2. LIVE END-TO-END PIPELINE RUNNER ==================== */}
      <section className="surface-card lab-hero-card">
        <div className="section-header wrap">
          <div>
            <div className="lab-kicker">LIVE SERVER EXECUTION · ISOLATED TEMP WORKSPACE · $0 LLM COST</div>
            <h2 className="section-title">2. Live End-to-End 7-Gate Verification Pipeline (G0–G4)</h2>
            <p className="section-desc">
              Triggers the real Python <code>pipeline.run</code> engine live on the server against{" "}
              <code>sample_repo</code>: runs 2× baseline <code>pytest</code>, AST profiling, G0 leak/safety
              screening, G1/G2 determinism checks, G3 batched AST mutation testing, G4 partial-solution traps,
              and Harbor packaging — proving <strong>2 shipped tasks</strong> and{" "}
              <strong>1 honest rejection at G3 (weak tests)</strong> in real time.
            </p>
          </div>
          <button
            type="button"
            className="primary-action-btn"
            onClick={runLiveSmoke}
            disabled={smokeRunning}
          >
            {smokeRunning ? (
              <>
                <span className="btn-spinner" aria-hidden="true" /> Executing Live Pipeline…
              </>
            ) : (
              "▶ Run Live Pipeline Now"
            )}
          </button>
        </div>

        {smokeError && (
          <div className="lab-card-body">
            <div className="error-banner" role="alert">
              <strong>Execution Error:</strong> {smokeError}
            </div>
          </div>
        )}

        {smokeResult && (
          <div className="live-result-box">
            <div className="live-summary-bar">
              <span className={`status-pill ${smokeResult.smoke_ok ? "shipped" : "rejected"}`}>
                {smokeResult.smoke_ok ? "✓ SMOKE OK · VERIFIED LIVE" : "⚠ UNEXPECTED RESULT"}
              </span>
              <span className="lab-chip">Run ID: {smokeResult.run_id}</span>
              <span className="lab-chip accent-blue">Wall Time: {smokeResult.duration_s.toFixed(2)}s</span>
              <span className="lab-chip">
                Baseline: {smokeResult.baseline.stable_passing} passed × {smokeResult.baseline.runs} runs (
                {smokeResult.baseline.flaky} flaky)
              </span>
              <span className="lab-chip accent-emerald">
                Shipped: {smokeResult.metrics.shipped}/{smokeResult.metrics.candidates} (
                {smokeResult.metrics.rejected} rejected at G3)
              </span>
              {typeof smokeResult.metrics.mutation_kill_rate_mean === "number" && (
                <span className="lab-chip accent-orange">
                  Shipped AST Kill: {(smokeResult.metrics.mutation_kill_rate_mean * 100).toFixed(1)}%
                </span>
              )}
            </div>

            <div className="table-wrap">
              <table className="data-table task-table">
                <thead>
                  <tr>
                    <th className="task-col">Generated Task (Click to Inspect Full Modal)</th>
                    <th className="center">Diff</th>
                    {LIVE_GATES.map((g) => (
                      <th key={g} className="center gate-col">
                        {g.split("_")[0]}
                      </th>
                    ))}
                    <th className="center">Verdict</th>
                    <th />
                  </tr>
                </thead>
                <tbody>
                  {smokeResult.tasks.map(({ summary, detail }) => (
                    <tr
                      key={summary.task_id}
                      className={`task-row ${summary.shipped ? "row-shipped" : "row-rejected"}`}
                      onClick={() => onInspectLiveTask(summary, detail)}
                    >
                      <td className="task-col">
                        <div className="task-title">{summary.title}</div>
                        <div className="task-id">
                          {summary.task_id}
                          {detail.evidence.reasons.length > 0 && ` · ${detail.evidence.reasons[0]}`}
                        </div>
                      </td>
                      <td className="center">
                        <span className={`diff-pill ${summary.difficulty.toLowerCase()}`}>
                          {summary.difficulty}
                        </span>
                      </td>
                      {LIVE_GATES.map((g) => (
                        <td key={g} className="center gate-col">
                          <MiniGateBadge status={summary.gates[g]} />
                        </td>
                      ))}
                      <td className="center">
                        <span className={`status-pill sm ${summary.shipped ? "shipped" : "rejected"}`}>
                          {summary.shipped ? "SHIPPED" : "REJECTED"}
                        </span>
                      </td>
                      <td className="inspect-col">
                        <span className="inspect-action">Inspect →</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>

      {/* ==================== 2 & 3. TWO-COLUMN LIVE SANDBOXES ==================== */}
      <div className="lab-two-col">
        {/* 2. Live G3 AST Mutation Engine */}
        <section className="surface-card">
          <div className="section-header wrap">
            <div>
              <div className="lab-kicker">GATE G3 · ANTI-SHORTCUT ENGINE</div>
              <h2 className="section-title">3. Live AST Mutation Playground</h2>
              <p className="section-desc">
                Edit any Python function below to see how Gate <code>G3</code> synthesizes single-change AST
                mutants (<code>&lt;</code>→<code>&lt;=</code>, operator flips, constant shifts,{" "}
                <code>raise</code> removal) that hidden tests must kill (≥80%).
              </p>
            </div>
          </div>

          <div className="lab-card-body">
            <div className="preset-row">
              {MUTATION_PRESETS.map((p) => (
                <button
                  key={p.label}
                  type="button"
                  className={`preset-btn ${mutFilename === p.filename ? "active" : ""}`}
                  onClick={() => {
                    setMutFilename(p.filename);
                    setMutSource(p.source);
                    runLiveMutate(p.filename, p.source);
                  }}
                >
                  {p.label}
                </button>
              ))}
            </div>

            <textarea
              className="lab-editor"
              rows={10}
              value={mutSource}
              onChange={(e) => setMutSource(e.target.value)}
              spellCheck={false}
              aria-label="Python source code to mutate"
            />

            <div className="lab-action-row">
              <button
                type="button"
                className="secondary-action-btn"
                onClick={() => runLiveMutate()}
                disabled={mutRunning}
              >
                {mutRunning ? "Parsing AST…" : "⚡ Generate Live AST Mutants"}
              </button>
              {mutResult && (
                <span className="lab-meta-note">
                  <strong>{mutResult.total_mutants}</strong> mutants generated in{" "}
                  <strong>{mutResult.duration_ms} ms</strong>
                </span>
              )}
            </div>

            {mutError && <div className="error-banner">{mutError}</div>}

            {mutResult && (
              <div className="mutant-output">
                <div className="operator-chips">
                  {Object.entries(mutResult.operator_counts).map(([op, count]) => (
                    <span key={op} className="lab-chip accent-blue">
                      {op}: {count}
                    </span>
                  ))}
                </div>
                <div className="mutant-list">
                  {mutResult.mutants.slice(0, 8).map((m) => (
                    <div key={m.mutant_id} className="mutant-card">
                      <div className="mutant-card-head">
                        <span className="mutant-id">{m.mutant_id}</span>
                        <span className="mutant-desc">
                          Line {m.lineno}: {m.description}
                        </span>
                      </div>
                      <InlineDiff diff={m.diff} />
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </section>

        {/* 3. Live G0 2-Layer Safety Screener */}
        <section className="surface-card">
          <div className="section-header wrap">
            <div>
              <div className="lab-kicker">GATE G0 · 2-LAYER SECURITY &amp; LEAK GUARDRAIL</div>
              <h2 className="section-title">4. Live Safety &amp; Secret Screener</h2>
              <p className="section-desc">
                Test our deterministic <code>G0</code> guardrail across intent specs, solution patches, and
                hidden test files (blocking exploits, shell injection, external URLs, and live secrets in
                milliseconds).
              </p>
            </div>
          </div>

          <div className="lab-card-body">
            <div className="preset-row">
              {SAFETY_PRESETS.map((p) => (
                <button
                  key={p.label}
                  type="button"
                  className={`preset-btn ${p.tone === "danger" ? "danger-preset" : "clean-preset"}`}
                  onClick={() => {
                    setSafeTitle(p.title);
                    setSafeInst(p.instruction);
                    setSafeSol(p.solution_code);
                    setSafeTest(p.test_code);
                    runLiveSafety({
                      title: p.title,
                      instruction: p.instruction,
                      solution_code: p.solution_code,
                      test_code: p.test_code,
                    });
                  }}
                >
                  {p.label}
                </button>
              ))}
            </div>

            <div className="safety-form">
              <label className="field-label">
                Task Title
                <input
                  type="text"
                  className="lab-input"
                  value={safeTitle}
                  onChange={(e) => setSafeTitle(e.target.value)}
                />
              </label>
              <label className="field-label">
                Instruction Spec
                <textarea
                  className="lab-editor short"
                  rows={2}
                  value={safeInst}
                  onChange={(e) => setSafeInst(e.target.value)}
                />
              </label>
              <label className="field-label">
                Reference Solution Code
                <textarea
                  className="lab-editor short"
                  rows={3}
                  value={safeSol}
                  onChange={(e) => setSafeSol(e.target.value)}
                  spellCheck={false}
                />
              </label>
              <label className="field-label">
                Hidden Feature Test Code
                <textarea
                  className="lab-editor short"
                  rows={3}
                  value={safeTest}
                  onChange={(e) => setSafeTest(e.target.value)}
                  spellCheck={false}
                />
              </label>
            </div>

            <div className="lab-action-row">
              <button
                type="button"
                className="secondary-action-btn"
                onClick={() => runLiveSafety()}
                disabled={safeRunning}
              >
                {safeRunning ? "Scanning…" : "🛡 Run G0 Safety Screen"}
              </button>
              {safeResult && (
                <span className="lab-meta-note">
                  Completed in <strong>{safeResult.duration_ms} ms</strong>
                </span>
              )}
            </div>

            {safeError && <div className="error-banner">{safeError}</div>}

            {safeResult && (
              <div className="safety-output">
                <div className={`safety-verdict ${safeResult.passed ? "pass" : "fail"}`}>
                  <strong>
                    {safeResult.passed
                      ? "✓ G0 PASSED — Candidate cleared for execution"
                      : `✕ G0 REJECTED — ${safeResult.hits.length} security/safety violation(s) blocked`}
                  </strong>
                </div>
                <ul className="gate-timeline">
                  {safeResult.layers.map((layer) => (
                    <li key={layer.name} className={`gate-row ${layer.status}`}>
                      <MiniGateBadge status={layer.status} />
                      <div className="gate-row-content">
                        <div className="gate-name">{layer.name}</div>
                        <div className="gate-summary">
                          {layer.hits.length === 0 ? "Clean — zero violations detected." : layer.hits.join(" · ")}
                        </div>
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>
        </section>
      </div>
    </div>
  );
}
