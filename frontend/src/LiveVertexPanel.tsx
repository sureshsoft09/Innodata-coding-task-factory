import { useEffect, useState } from "react";
import { api, LiveAIStatus, LiveSynthesizeResult } from "./api";

type AiResultTab = "instruction" | "diff" | "tests" | "mutants" | "g5";

const AI_PRESETS = [
  {
    label: "pallets/click · IntRange",
    filename: "src/click/types.py",
    strategy: "S2_rule_mutation",
    category: "C2_validation",
    difficulty: "medium",
    focus: "Add optional step alignment and strict validation when clamp=True interacts with bounds.",
    source_code: `class IntRange:
    def __init__(self, min: int | None = None, max: int | None = None, clamp: bool = False) -> None:
        self.min = min
        self.max = max
        self.clamp = clamp

    def convert(self, value: int) -> int:
        if self.min is not None and value < self.min:
            if self.clamp:
                return self.min
            raise ValueError(f"{value} is below minimum {self.min}")
        if self.max is not None and value > self.max:
            if self.clamp:
                return self.max
            raise ValueError(f"{value} is above maximum {self.max}")
        return value
`,
  },
  {
    label: "pallets/click · Command Dispatch",
    filename: "src/click/core.py",
    strategy: "S3_extension_point",
    category: "C5_search_filter_sort",
    difficulty: "medium",
    focus: "Support unambiguous command prefix matching with deterministic error messages on collisions.",
    source_code: `class Group:
    def __init__(self, commands: dict[str, str] | None = None) -> None:
        self.commands: dict[str, str] = dict(commands or {})

    def add_command(self, name: str, handler: str) -> None:
        self.commands[name] = handler

    def resolve_command(self, cmd_name: str) -> str:
        if cmd_name in self.commands:
            return self.commands[cmd_name]
        raise KeyError(f"No such command '{cmd_name}'.")
`,
  },
  {
    label: "sample_repo · Library Loan Policy",
    filename: "src/library/loans.py",
    strategy: "S2_rule_mutation",
    category: "C1_business_rule",
    difficulty: "easy",
    focus: "Add configurable grace days and a maximum late-fee cap while preserving zero fee for on-time returns.",
    source_code: `def calculate_late_fee(days_overdue: int, daily_rate: float = 0.50) -> float:
    if days_overdue < 0:
        raise ValueError("days_overdue cannot be negative")
    if daily_rate < 0:
        raise ValueError("daily_rate cannot be negative")
    if days_overdue == 0:
        return 0.0
    return round(days_overdue * daily_rate, 2)
`,
  },
];

const CATEGORIES = [
  ["C1_business_rule", "C1 · Business Rule"],
  ["C2_validation", "C2 · Validation"],
  ["C3_api_or_cli", "C3 · API / CLI"],
  ["C4_transformation", "C4 · Transformation"],
  ["C5_search_filter_sort", "C5 · Search / Filter"],
  ["C6_state_machine", "C6 · State Machine"],
  ["C7_permissions", "C7 · Permissions"],
  ["C8_configuration", "C8 · Configuration"],
  ["C10_caching", "C10 · Caching"],
  ["C11_architecture_refactor", "C11 · Architecture"],
];

function ColorDiff({ diff }: { diff: string }) {
  const lines = diff.split("\n");
  return (
    <div className="diff-viewer compact-diff">
      {lines.map((line, idx) => {
        let cls = "diff-line";
        if (line.startsWith("+++") || line.startsWith("---")) cls += " diff-meta";
        else if (line.startsWith("@@")) cls += " diff-hunk";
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

export default function LiveVertexPanel() {
  const [aiStatus, setAiStatus] = useState<LiveAIStatus | null>(null);
  const [filename, setFilename] = useState(AI_PRESETS[0].filename);
  const [strategy, setStrategy] = useState(AI_PRESETS[0].strategy);
  const [category, setCategory] = useState(AI_PRESETS[0].category);
  const [difficulty, setDifficulty] = useState(AI_PRESETS[0].difficulty);
  const [focus, setFocus] = useState(AI_PRESETS[0].focus);
  const [sourceCode, setSourceCode] = useState(AI_PRESETS[0].source_code);

  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<LiveSynthesizeResult | null>(null);
  const [activeTab, setActiveTab] = useState<AiResultTab>("instruction");
  const [copiedKey, setCopiedKey] = useState("");

  useEffect(() => {
    api.liveAiStatus().then(setAiStatus).catch(() => setAiStatus(null));
  }, []);

  const copyText = (key: string, text: string) => {
    if (!navigator.clipboard) return;
    navigator.clipboard.writeText(text).then(() => {
      setCopiedKey(key);
      window.setTimeout(() => setCopiedKey((c) => (c === key ? "" : c)), 1800);
    });
  };

  const applyPreset = (p: (typeof AI_PRESETS)[number]) => {
    setFilename(p.filename);
    setStrategy(p.strategy);
    setCategory(p.category);
    setDifficulty(p.difficulty);
    setFocus(p.focus);
    setSourceCode(p.source_code);
  };

  const handleSynthesize = async () => {
    setRunning(true);
    setError("");
    try {
      const res = await api.liveSynthesize({
        filename,
        source_code: sourceCode,
        strategy,
        category,
        difficulty,
        focus,
      });
      setResult(res);
      setAiStatus(res.quota);
      setActiveTab("instruction");
    } catch (e) {
      setError(String(e instanceof Error ? e.message : e));
      api.liveAiStatus().then(setAiStatus).catch(() => undefined);
    } finally {
      setRunning(false);
    }
  };

  const quotaExhausted =
    aiStatus !== null && (aiStatus.runs_remaining <= 0 || aiStatus.spent_usd >= aiStatus.budget_usd);

  return (
    <section className="surface-card vertex-hero-card">
      <div className="section-header wrap">
        <div>
          <div className="vertex-kicker">
            LIVE GOOGLE CLOUD VERTEX AI · STRICTLY CAPPED &amp; COST-GUARDED
          </div>
          <h2 className="section-title">
            1. Live Vertex AI Gemini Task Synthesizer &amp; Blind G5 Clarity Reviewer
          </h2>
          <p className="section-desc">
            Invokes <strong>Vertex AI Gemini</strong> live from Cloud Run (via built-in ADC, zero API keys)
            to synthesize a brand-new coding benchmark task from any Python snippet, then runs live{" "}
            <strong>G0 safety/syntax</strong>, <strong>G3 AST mutation</strong>, and an independent{" "}
            <strong>blind G5 clarity review</strong> (sees spec + tests only, never the solution).
          </p>
        </div>

        <div className="vertex-status-stack">
          <span className={`vertex-live-badge ${aiStatus?.enabled ? "online" : "offline"}`}>
            <span className="vertex-dot" />
            {aiStatus?.enabled
              ? `Vertex AI · ${aiStatus.model} (${aiStatus.location})`
              : "Vertex AI Status Checking…"}
          </span>
          {aiStatus && (
            <div className="vertex-quota-row">
              <span className="lab-chip accent-blue">
                Runs Left: {aiStatus.runs_remaining} / {aiStatus.max_runs}
              </span>
              <span className="lab-chip accent-emerald">
                Cap: ${aiStatus.spent_usd.toFixed(4)} / ${aiStatus.budget_usd.toFixed(2)}
              </span>
              <span className="lab-chip">Rate Limit: {aiStatus.ip_limit_per_10m}/10m</span>
            </div>
          )}
        </div>
      </div>

      <div className="lab-card-body">
        <div className="preset-row">
          {AI_PRESETS.map((p) => (
            <button
              key={p.label}
              type="button"
              className={`preset-btn ${filename === p.filename && sourceCode === p.source_code ? "active" : ""}`}
              onClick={() => applyPreset(p)}
            >
              {p.label}
            </button>
          ))}
        </div>

        <div className="vertex-controls-grid">
          <label className="field-label">
            Target File Path
            <input
              type="text"
              className="lab-input"
              value={filename}
              onChange={(e) => setFilename(e.target.value)}
            />
          </label>
          <label className="field-label">
            Variation Strategy
            <select
              className="lab-input"
              value={strategy}
              onChange={(e) => setStrategy(e.target.value)}
            >
              <option value="S2_rule_mutation">S2 · Rule Mutation</option>
              <option value="S3_extension_point">S3 · Extension Point</option>
            </select>
          </label>
          <label className="field-label">
            Task Category
            <select
              className="lab-input"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              {CATEGORIES.map(([val, lbl]) => (
                <option key={val} value={val}>
                  {lbl}
                </option>
              ))}
            </select>
          </label>
          <label className="field-label">
            Difficulty
            <select
              className="lab-input"
              value={difficulty}
              onChange={(e) => setDifficulty(e.target.value)}
            >
              <option value="easy">Easy</option>
              <option value="medium">Medium</option>
              <option value="hard">Hard</option>
            </select>
          </label>
        </div>

        <label className="field-label vertex-focus-field">
          Optional Feature Focus / Constraint Prompt
          <input
            type="text"
            className="lab-input"
            value={focus}
            onChange={(e) => setFocus(e.target.value)}
            placeholder="Describe a realistic feature extension or edge-case rule for Gemini to synthesize..."
          />
        </label>

        <label className="field-label vertex-editor-field">
          Starting Python Module (Unmodified Baseline Code)
          <textarea
            className="lab-editor"
            rows={8}
            value={sourceCode}
            onChange={(e) => setSourceCode(e.target.value)}
            spellCheck={false}
          />
        </label>

        <div className="lab-action-row">
          <button
            type="button"
            className="vertex-action-btn"
            onClick={handleSynthesize}
            disabled={running || quotaExhausted || aiStatus?.enabled === false}
          >
            {running ? (
              <>
                <span className="btn-spinner" aria-hidden="true" /> Synthesizing + Auditing (G0 / G3 / Blind G5)…
              </>
            ) : (
              "✨ Synthesize & Audit with Live Vertex AI"
            )}
          </button>
          <span className="lab-meta-note">
            2 live Vertex AI calls (Synthesizer + Independent Blind G5 Reviewer) + deterministic G0 &amp; G3
            checks · ~<strong>$0.002–$0.005</strong>/run
          </span>
        </div>

        {error && (
          <div className="error-banner vertex-error" role="alert">
            <strong>Vertex AI Notice:</strong> {error}
          </div>
        )}

        {result && (
          <div className="vertex-result-shell">
            <div className="vertex-result-banner">
              <div className="vertex-result-title-row">
                <span
                  className={`status-pill ${result.overall_status === "READY_FOR_HARBOR" ? "shipped" : "rejected"}`}
                >
                  {result.overall_status === "READY_FOR_HARBOR"
                    ? "✓ READY FOR HARBOR PACKAGING"
                    : "⚠ FLAGGED FOR REPAIR LOOP"}
                </span>
                <h3 className="vertex-task-title">{result.task.title}</h3>
              </div>
              {result.task.rationale && <p className="vertex-rationale">{result.task.rationale}</p>}

              <div className="vertex-telemetry-row">
                <span className="lab-chip accent-blue">Model: {result.model}</span>
                <span className="lab-chip">Latency: {result.duration_s.toFixed(2)}s</span>
                <span className="lab-chip">
                  Tokens: {result.tokens.total.toLocaleString()} ({result.tokens.input.toLocaleString()} in /{" "}
                  {result.tokens.output.toLocaleString()} out)
                </span>
                <span className="lab-chip accent-emerald">Exact Cost: ${result.cost_usd.toFixed(5)}</span>
                <span
                  className={`lab-chip ${result.gates.G0_safety.status === "pass" ? "accent-emerald" : "accent-red"}`}
                >
                  G0 Safety: {result.gates.G0_safety.status.toUpperCase()}
                </span>
                <span
                  className={`lab-chip ${result.gates.G3_mutation.status === "pass" ? "accent-orange" : "accent-red"}`}
                >
                  G3 Mutants: {result.gates.G3_mutation.total_mutants}
                </span>
                <span
                  className={`lab-chip ${result.gates.G5_clarity.status === "pass" ? "accent-emerald" : "accent-red"}`}
                >
                  G5 Blind Clarity: {result.gates.G5_clarity.score}/5
                </span>
              </div>
            </div>

            <div className="vertex-tabs" role="tablist">
              <button
                type="button"
                className={`modal-tab ${activeTab === "instruction" ? "active" : ""}`}
                onClick={() => setActiveTab("instruction")}
              >
                Instruction (instruction.md)
              </button>
              <button
                type="button"
                className={`modal-tab ${activeTab === "diff" ? "active" : ""}`}
                onClick={() => setActiveTab("diff")}
              >
                Reference Patch (patch.diff)
              </button>
              <button
                type="button"
                className={`modal-tab ${activeTab === "tests" ? "active" : ""}`}
                onClick={() => setActiveTab("tests")}
              >
                Hidden Tests (pytest)
              </button>
              <button
                type="button"
                className={`modal-tab ${activeTab === "mutants" ? "active" : ""}`}
                onClick={() => setActiveTab("mutants")}
              >
                G3 AST Mutants ({result.gates.G3_mutation.total_mutants})
              </button>
              <button
                type="button"
                className={`modal-tab ${activeTab === "g5" ? "active" : ""}`}
                onClick={() => setActiveTab("g5")}
              >
                G5 Blind Review ({result.gates.G5_clarity.score}/5)
              </button>
            </div>

            <div className="vertex-tab-body">
              {activeTab === "instruction" && (
                <div className="modal-panel">
                  <div className="panel-head">
                    <h3>Generated Agent Instruction (instruction.md)</h3>
                    <button
                      type="button"
                      className="copy-btn"
                      onClick={() => copyText("ai-inst", result.task.instruction_md)}
                    >
                      {copiedKey === "ai-inst" ? "✓ Copied" : "Copy"}
                    </button>
                  </div>
                  <pre className="code-block tall-pre">{result.task.instruction_md}</pre>
                </div>
              )}

              {activeTab === "diff" && (
                <div className="modal-panel">
                  <div className="panel-head">
                    <h3>Synthesized Unified Patch ({filename})</h3>
                    <button
                      type="button"
                      className="copy-btn"
                      onClick={() => copyText("ai-diff", result.task.patch_diff || result.task.solution_code)}
                    >
                      {copiedKey === "ai-diff" ? "✓ Copied" : "Copy Diff"}
                    </button>
                  </div>
                  <ColorDiff diff={result.task.patch_diff || result.task.solution_code} />
                </div>
              )}

              {activeTab === "tests" && (
                <div className="modal-panel">
                  <div className="panel-head">
                    <h3>Generated Hidden Feature Tests (pytest)</h3>
                    <button
                      type="button"
                      className="copy-btn"
                      onClick={() => copyText("ai-tests", result.task.feature_tests_code)}
                    >
                      {copiedKey === "ai-tests" ? "✓ Copied" : "Copy Tests"}
                    </button>
                  </div>
                  <pre className="code-block tall-pre">{result.task.feature_tests_code}</pre>
                </div>
              )}

              {activeTab === "mutants" && (
                <div className="mutant-output" style={{ marginTop: 0 }}>
                  <div className="operator-chips">
                    {Object.entries(result.gates.G3_mutation.operator_counts).map(([op, count]) => (
                      <span key={op} className="lab-chip accent-blue">
                        {op}: {count}
                      </span>
                    ))}
                  </div>
                  <div className="mutant-list">
                    {result.gates.G3_mutation.mutants.map((m) => (
                      <div key={m.mutant_id} className="mutant-card">
                        <div className="mutant-card-head">
                          <span className="mutant-id">{m.mutant_id}</span>
                          <span className="mutant-desc">
                            Line {m.lineno}: {m.description}
                          </span>
                        </div>
                        <ColorDiff diff={m.diff} />
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {activeTab === "g5" && (
                <div className="modal-panel">
                  <div className="panel-head">
                    <h3>
                      Independent Blind G5 Clarity &amp; Realism Review (Saw Spec + Tests Only, Never Solution)
                    </h3>
                    <span
                      className={`status-pill sm ${result.gates.G5_clarity.status === "pass" ? "shipped" : "rejected"}`}
                    >
                      {result.gates.G5_clarity.status.toUpperCase()} · {result.gates.G5_clarity.score}/5
                    </span>
                  </div>
                  <div className="g5-audit-body">
                    <div className="g5-metrics-row">
                      <span className="lab-chip accent-blue">
                        Clarity Score: {result.gates.G5_clarity.score} / 5 (min 4)
                      </span>
                      <span
                        className={`lab-chip ${result.gates.G5_clarity.realistic ? "accent-emerald" : "accent-red"}`}
                      >
                        Realistic: {result.gates.G5_clarity.realistic ? "Yes" : "No"}
                      </span>
                      <span className="lab-chip">
                        Unspecified Behaviours: {result.gates.G5_clarity.unspecified_tested_behaviours.length}
                      </span>
                      <span className="lab-chip">
                        Ambiguities: {result.gates.G5_clarity.ambiguities.length}
                      </span>
                    </div>
                    {result.gates.G5_clarity.comments && (
                      <div className="g5-block">
                        <strong>Reviewer Summary:</strong>
                        <p>{result.gates.G5_clarity.comments}</p>
                      </div>
                    )}
                    {result.gates.G5_clarity.unspecified_tested_behaviours.length > 0 && (
                      <div className="g5-block warn">
                        <strong>Unspecified Tested Behaviours (Must Fix Before Shipping):</strong>
                        <ul>
                          {result.gates.G5_clarity.unspecified_tested_behaviours.map((item, idx) => (
                            <li key={idx}>{item}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {result.gates.G5_clarity.ambiguities.length > 0 && (
                      <div className="g5-block">
                        <strong>Minor Ambiguities Noted:</strong>
                        <ul>
                          {result.gates.G5_clarity.ambiguities.map((item, idx) => (
                            <li key={idx}>{item}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                    {result.gates.G5_clarity.realism_issues.length > 0 && (
                      <div className="g5-block warn">
                        <strong>Realism Issues:</strong>
                        <ul>
                          {result.gates.G5_clarity.realism_issues.map((item, idx) => (
                            <li key={idx}>{item}</li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>
    </section>
  );
}
