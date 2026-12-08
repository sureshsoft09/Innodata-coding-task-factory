// Task Factory Verification & Benchmark Inspection Console (Innodata AI Hackathon — Track 1).
import { useEffect, useMemo, useState } from "react";
import { api, GateStatus, RepoMetrics, TaskDetail, TaskSummary } from "./api";
import LiveLab from "./LiveLab";

const GATES = [
  "G0_structure",
  "G1_starting_state",
  "G2_reference",
  "G3_mutation",
  "G4_partial",
  "G5_clarity",
  "G5b_harbor",
  "G6_agents",
];

type AppView = "benchmark" | "lab";
type FilterMode = "all" | "shipped" | "rejected";
type ModalTab = "overview" | "instruction" | "gates" | "diff" | "harbor";

function formatCategory(cat?: string): string {
  if (!cat) return "-";
  return cat
    .replace("C11_architecture_refactor", "C11 arch refactor")
    .replace("C5_search_filter_sort", "C5 search/filter")
    .replace(/_/g, " ");
}

function formatStrategyShort(strategy?: string): string {
  if (!strategy) return "-";
  if (strategy.startsWith("S2")) return "S2";
  if (strategy.startsWith("S3")) return "S3";
  return strategy.split("_")[0];
}

function formatStrategy(strategy?: string): string {
  if (!strategy) return "-";
  if (strategy.startsWith("S2")) return "S2 · Rule Mutation";
  if (strategy.startsWith("S3")) return "S3 · Extension Point";
  return strategy.replace(/_/g, " ");
}

function formatTokens(n?: number): string {
  if (typeof n !== "number" || !Number.isFinite(n)) return "";
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M tokens`;
  if (n >= 1_000) return `${Math.round(n / 1_000)}k tokens`;
  return `${n} tokens`;
}

function formatDuration(seconds?: number): string {
  if (typeof seconds !== "number" || !Number.isFinite(seconds) || seconds <= 0) return "";
  if (seconds >= 60) {
    const mins = Math.floor(seconds / 60);
    const secs = Math.round(seconds % 60);
    return `${mins}m ${secs}s`;
  }
  return `${seconds.toFixed(1)}s`;
}

function GateBadge({ status, compact = false }: { status?: GateStatus; compact?: boolean }) {
  const s = status ?? "none";
  const label = s === "none" ? "—" : compact && s === "skipped" ? "skip" : s;
  return (
    <span className={`gate-badge ${s}${compact ? " compact" : ""}`} title={s}>
      {label}
    </span>
  );
}

function DifficultyBadge({ difficulty }: { difficulty?: string }) {
  const level = (difficulty ?? "medium").toLowerCase();
  return <span className={`diff-pill ${level}`}>{level}</span>;
}

function DiffViewer({ patch }: { patch: string }) {
  const lines = patch.split("\n");
  return (
    <div className="diff-viewer" role="region" aria-label="Reference patch diff">
      {lines.map((line, i) => {
        let cls = "diff-line";
        if (line.startsWith("+++") || line.startsWith("---") || line.startsWith("diff --git")) {
          cls += " diff-meta";
        } else if (line.startsWith("@@")) {
          cls += " diff-hunk";
        } else if (line.startsWith("+")) {
          cls += " diff-add";
        } else if (line.startsWith("-")) {
          cls += " diff-del";
        }
        return (
          <div key={i} className={cls}>
            <span className="diff-ln">{i + 1}</span>
            <span className="diff-code">{line || " "}</span>
          </div>
        );
      })}
    </div>
  );
}

interface TaskModalProps {
  detail: TaskDetail;
  summary: TaskSummary | null;
  downloadUrl?: string;
  onClose: () => void;
}

function TaskModal({ detail, summary, downloadUrl, onClose }: TaskModalProps) {
  const [tab, setTab] = useState<ModalTab>("overview");
  const [copied, setCopied] = useState<string>("");
  const harborFiles = detail.harbor_files ?? [];
  const [selectedHarborPath, setSelectedHarborPath] = useState<string>(harborFiles[0]?.path ?? "");

  useEffect(() => {
    setSelectedHarborPath(harborFiles[0]?.path ?? "");
    setTab("overview");
  }, [detail.evidence.task_id]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [onClose]);

  const copyText = (key: string, text: string) => {
    if (!navigator.clipboard) return;
    navigator.clipboard.writeText(text).then(() => {
      setCopied(key);
      window.setTimeout(() => setCopied((c) => (c === key ? "" : c)), 1800);
    });
  };

  const ev = detail.evidence;
  const difficulty = ev.difficulty ?? summary?.difficulty;
  const category = ev.category ?? summary?.category;
  const strategy = ev.strategy ?? summary?.strategy;
  const f2pCount = detail.fail_to_pass?.length ?? 0;
  const p2pCount = detail.pass_to_pass_count ?? 0;

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="task-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="modal-shell">
        <div className={`modal-header ${ev.shipped ? "is-shipped" : "is-rejected"}`}>
          <div className="modal-title-group">
            <div className="modal-chips">
              <span className={`status-pill ${ev.shipped ? "shipped" : "rejected"}`}>
                {ev.shipped ? "✓ SHIPPED" : "✕ REJECTED"}
              </span>
              {difficulty && <DifficultyBadge difficulty={difficulty} />}
              {category && <span className="meta-chip">{formatCategory(category)}</span>}
              {strategy && <span className="meta-chip subtle">{formatStrategy(strategy)}</span>}
              {typeof ev.total_cost_usd === "number" && (
                <span className="meta-chip cost">${ev.total_cost_usd.toFixed(2)} LLM</span>
              )}
            </div>
            <h2 id="task-modal-title">{ev.title}</h2>
            <div className="modal-task-id">{ev.task_id}</div>
          </div>

          <div className="modal-header-actions">
            {downloadUrl && (
              <a
                href={downloadUrl}
                className="download-zip-btn"
                download
                title="Download complete Harbor 0.25.0 task folder (.zip)"
              >
                ⬇ Harbor .zip
              </a>
            )}
            <button
              type="button"
              className="modal-close-btn"
              onClick={onClose}
              aria-label="Close task inspector"
              title="Close (Esc)"
            >
              <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">
                <path
                  d="M6 6l12 12M18 6L6 18"
                  stroke="currentColor"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                />
              </svg>
            </button>
          </div>
        </div>

        <div className="modal-tabs" role="tablist">
          <button
            type="button"
            role="tab"
            aria-selected={tab === "overview"}
            className={`modal-tab ${tab === "overview" ? "active" : ""}`}
            onClick={() => setTab("overview")}
          >
            Overview (Split)
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === "instruction"}
            className={`modal-tab ${tab === "instruction" ? "active" : ""}`}
            onClick={() => setTab("instruction")}
          >
            Instruction Spec
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === "gates"}
            className={`modal-tab ${tab === "gates" ? "active" : ""}`}
            onClick={() => setTab("gates")}
          >
            Gate Evidence ({ev.gates.length})
          </button>
          {detail.patch && (
            <button
              type="button"
              role="tab"
              aria-selected={tab === "diff"}
              className={`modal-tab ${tab === "diff" ? "active" : ""}`}
              onClick={() => setTab("diff")}
            >
              Reference Patch Diff
            </button>
          )}
          {harborFiles.length > 0 && (
            <button
              type="button"
              role="tab"
              aria-selected={tab === "harbor"}
              className={`modal-tab ${tab === "harbor" ? "active" : ""}`}
              onClick={() => setTab("harbor")}
            >
              Harbor 0.25 Package ({harborFiles.length})
            </button>
          )}
        </div>

        <div className="modal-body">
          {ev.reasons.length > 0 && (
            <div className="reject-banner" role="alert">
              <strong>Rejection Reason:</strong> {ev.reasons.join(" · ")}
            </div>
          )}

          {tab === "overview" && (
            <div className="modal-split-grid">
              <div className="modal-panel">
                <div className="panel-head">
                  <h3>Agent Instruction (instruction.md)</h3>
                  {detail.instruction && (
                    <button
                      type="button"
                      className="copy-btn"
                      onClick={() => copyText("inst", detail.instruction)}
                    >
                      {copied === "inst" ? "✓ Copied" : "Copy"}
                    </button>
                  )}
                </div>
                <pre className="code-block instruction-pre">
                  {detail.instruction || "No instruction artifact recorded."}
                </pre>
              </div>

              <div className="modal-right-stack">
                <div className="modal-panel">
                  <div className="panel-head">
                    <h3>7-Gate Verification Audit (G0–G6)</h3>
                  </div>
                  <ul className="gate-timeline">
                    {ev.gates.map((g) => (
                      <li key={g.gate} className={`gate-row ${g.status}`}>
                        <GateBadge status={g.status} />
                        <div className="gate-row-content">
                          <div className="gate-row-top">
                            <span className="gate-name">{g.gate}</span>
                            {g.duration_s > 0 && (
                              <span className="gate-time">{formatDuration(g.duration_s)}</span>
                            )}
                          </div>
                          <div className="gate-summary">{g.summary}</div>
                        </div>
                      </li>
                    ))}
                  </ul>
                </div>

                {f2pCount > 0 && (
                  <div className="modal-panel">
                    <div className="panel-head">
                      <h3>
                        SWE-bench Test Split{" "}
                        <span className="split-pill">
                          {f2pCount} fail_to_pass · {p2pCount.toLocaleString()} pass_to_pass
                        </span>
                      </h3>
                    </div>
                    <pre className="code-block compact-pre">{detail.fail_to_pass!.join("\n")}</pre>
                  </div>
                )}

                {detail.patch && (
                  <div className="modal-panel">
                    <div className="panel-head">
                      <h3>Reference Patch (solution/patch.diff)</h3>
                      <button
                        type="button"
                        className="copy-btn"
                        onClick={() => copyText("diff", detail.patch!)}
                      >
                        {copied === "diff" ? "✓ Copied" : "Copy Diff"}
                      </button>
                    </div>
                    <DiffViewer patch={detail.patch} />
                  </div>
                )}
              </div>
            </div>
          )}

          {tab === "instruction" && (
            <div className="modal-panel">
              <div className="panel-head">
                <h3>Agent Instruction (instruction.md — ONLY file exposed to evaluated models)</h3>
                {detail.instruction && (
                  <button
                    type="button"
                    className="copy-btn"
                    onClick={() => copyText("inst", detail.instruction)}
                  >
                    {copied === "inst" ? "✓ Copied" : "Copy"}
                  </button>
                )}
              </div>
              <pre className="code-block tall-pre">
                {detail.instruction || "No instruction artifact recorded."}
              </pre>
            </div>
          )}

          {tab === "gates" && (
            <div className="modal-panel">
              <div className="panel-head">
                <h3>Detailed Gate-by-Gate Audit Trail</h3>
              </div>
              <ul className="gate-timeline">
                {ev.gates.map((g) => (
                  <li key={g.gate} className={`gate-row ${g.status}`}>
                    <GateBadge status={g.status} />
                    <div className="gate-row-content">
                      <div className="gate-row-top">
                        <span className="gate-name">{g.gate}</span>
                        {g.duration_s > 0 && (
                          <span className="gate-time">{formatDuration(g.duration_s)}</span>
                        )}
                      </div>
                      <div className="gate-summary">{g.summary}</div>
                    </div>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {tab === "diff" && detail.patch && (
            <div className="modal-panel">
              <div className="panel-head">
                <h3>Reference Patch (solution/patch.diff)</h3>
                <button
                  type="button"
                  className="copy-btn"
                  onClick={() => copyText("diff", detail.patch!)}
                >
                  {copied === "diff" ? "✓ Copied" : "Copy Diff"}
                </button>
              </div>
              <DiffViewer patch={detail.patch} />
            </div>
          )}

          {tab === "harbor" && harborFiles.length > 0 && (() => {
            const activeFile =
              harborFiles.find((f) => f.path === selectedHarborPath) ?? harborFiles[0];
            return (
              <div className="modal-panel">
                <div className="panel-head wrap">
                  <div className="harbor-file-pills" role="tablist" aria-label="Harbor package files">
                    {harborFiles.map((f) => (
                      <button
                        key={f.path}
                        type="button"
                        className={`harbor-file-pill ${activeFile.path === f.path ? "active" : ""}`}
                        onClick={() => setSelectedHarborPath(f.path)}
                      >
                        {f.path}
                      </button>
                    ))}
                  </div>
                  <button
                    type="button"
                    className="copy-btn"
                    onClick={() => copyText(`harbor:${activeFile.path}`, activeFile.content)}
                  >
                    {copied === `harbor:${activeFile.path}` ? "✓ Copied" : "Copy File"}
                  </button>
                </div>
                <pre className="code-block tall-pre">{activeFile.content}</pre>
              </div>
            );
          })()}
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const [view, setView] = useState<AppView>("benchmark");
  const [repos, setRepos] = useState<string[]>([]);
  const [repo, setRepo] = useState<string>("");
  const [metrics, setMetrics] = useState<RepoMetrics | null>(null);
  const [tasks, setTasks] = useState<TaskSummary[]>([]);
  const [detail, setDetail] = useState<TaskDetail | null>(null);
  const [detailDownloadUrl, setDetailDownloadUrl] = useState<string | undefined>(undefined);
  const [selectedSummary, setSelectedSummary] = useState<TaskSummary | null>(null);
  const [loadingTaskId, setLoadingTaskId] = useState<string>("");
  const [filter, setFilter] = useState<FilterMode>("all");
  const [search, setSearch] = useState<string>("");
  const [error, setError] = useState<string>("");

  useEffect(() => {
    api
      .repos()
      .then((r) => {
        setRepos(r);
        if (r.length) setRepo(r[0]);
      })
      .catch((e) => setError(String(e)));
  }, []);

  useEffect(() => {
    if (!repo) return;
    setDetail(null);
    setSelectedSummary(null);
    setError("");
    api.metrics(repo).then(setMetrics).catch(() => setMetrics(null));
    api.tasks(repo).then(setTasks).catch((e) => setError(String(e)));
  }, [repo]);

  const openTask = (task: TaskSummary) => {
    setLoadingTaskId(task.task_id);
    setSelectedSummary(task);
    api
      .task(repo, task.task_id)
      .then((d) => {
        setDetail(d);
        setDetailDownloadUrl(api.downloadTaskUrl(repo, task.task_id));
      })
      .catch((e) => setError(String(e)))
      .finally(() => setLoadingTaskId(""));
  };

  const openLiveTask = (summary: TaskSummary, liveDetail: TaskDetail) => {
    setSelectedSummary(summary);
    setDetail(liveDetail);
    setDetailDownloadUrl(undefined);
  };

  const filteredTasks = useMemo(() => {
    const q = search.trim().toLowerCase();
    return tasks.filter((t) => {
      if (filter === "shipped" && !t.shipped) return false;
      if (filter === "rejected" && t.shipped) return false;
      if (!q) return true;
      return (
        t.title.toLowerCase().includes(q) ||
        t.task_id.toLowerCase().includes(q) ||
        t.category.toLowerCase().includes(q) ||
        t.strategy.toLowerCase().includes(q) ||
        t.difficulty.toLowerCase().includes(q)
      );
    });
  }, [tasks, filter, search]);

  const shippedCount = useMemo(() => tasks.filter((t) => t.shipped).length, [tasks]);
  const rejectedCount = tasks.length - shippedCount;

  const modelEntries = useMemo(() => {
    const byModel = metrics?.agent_eval?.by_model;
    if (!byModel) return [];
    return Object.entries(byModel).sort((a, b) => (b[1].pass_at_1 ?? 0) - (a[1].pass_at_1 ?? 0));
  }, [metrics]);

  const separationPp = useMemo(() => {
    if (modelEntries.length < 2) return null;
    const rates = modelEntries.map(([, s]) => Math.round((s.pass_at_1 ?? 0) * 100));
    return Math.max(...rates) - Math.min(...rates);
  }, [modelEntries]);

  const yieldPct =
    typeof metrics?.yield === "number" ? `${Math.round(metrics.yield * 100)}%` : "—";
  const killPct =
    typeof metrics?.mutation_kill_rate_mean === "number"
      ? `${(metrics.mutation_kill_rate_mean * 100).toFixed(1)}%`
      : "—";
  const killMinPct =
    typeof metrics?.mutation_kill_rate_min === "number"
      ? `${(metrics.mutation_kill_rate_min * 100).toFixed(1)}%`
      : null;
  const costPerTask =
    typeof metrics?.cost_per_shipped_task_usd === "number"
      ? `$${metrics.cost_per_shipped_task_usd.toFixed(2)}`
      : typeof metrics?.total_cost_usd === "number" && metrics.shipped
        ? `$${(metrics.total_cost_usd / metrics.shipped).toFixed(2)}`
        : "—";
  const totalCostStr =
    typeof metrics?.total_cost_usd === "number" ? `$${metrics.total_cost_usd.toFixed(2)} total` : "";
  const diversityMean =
    typeof metrics?.diversity?.mean_instruction_distance === "number"
      ? metrics.diversity.mean_instruction_distance.toFixed(3)
      : "—";

  return (
    <div className="page-shell">
      <header className="hero-banner">
        <div className="hero-inner">
          <div className="hero-brand">
            <div className="hero-logo" aria-hidden="true">
              <svg viewBox="0 0 36 36" width="38" height="38">
                <defs>
                  <linearGradient id="tfLogoGrad" x1="0" y1="0" x2="1" y2="1">
                    <stop offset="0%" stopColor="#38BDF8" />
                    <stop offset="100%" stopColor="#E86A17" />
                  </linearGradient>
                </defs>
                <rect width="36" height="36" rx="10" fill="rgba(255,255,255,0.12)" stroke="url(#tfLogoGrad)" strokeWidth="1.6" />
                <path
                  d="M12 13l-4.5 5 4.5 5M24 13l4.5 5-4.5 5M20 11l-4 14"
                  fill="none"
                  stroke="#FFFFFF"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </div>
            <div>
              <div className="hero-eyebrow">
                <span className="eyebrow-pill">INNODATA AI HACKATHON · TRACK 1</span>
                <span className="eyebrow-team">Team Technosapiens</span>
              </div>
              <h1 className="hero-title">Coding Task Factory</h1>
              <p className="hero-subtitle">
                Automated Harbor 0.25.0 Benchmark &amp; RLVR Verification Console
              </p>
            </div>
          </div>

          <div className="hero-controls">
            <div className="repo-selector-box">
              <span className="repo-selector-label">Target Repository</span>
              <div className="repo-select-wrap">
                <svg className="repo-icon" viewBox="0 0 20 20" width="16" height="16" aria-hidden="true">
                  <path
                    d="M4 3.5A1.5 1.5 0 0 1 5.5 2h9A1.5 1.5 0 0 1 16 3.5v13a1.5 1.5 0 0 1-1.5 1.5h-9A1.5 1.5 0 0 1 4 16.5v-13zm3 2.5h6M7 10h6M7 14h4"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.6"
                    strokeLinecap="round"
                  />
                </svg>
                <select
                  aria-label="Target repository"
                  className="repo-select"
                  value={repo}
                  onChange={(e) => setRepo(e.target.value)}
                  disabled={repos.length === 0}
                >
                  {repos.length === 0 ? (
                    <option value="">No repositories found</option>
                  ) : (
                    repos.map((r) => (
                      <option key={r} value={r}>
                        {r.replace(/_/g, "/")}
                      </option>
                    ))
                  )}
                </select>
                <svg className="repo-chevron" viewBox="0 0 20 20" width="16" height="16" aria-hidden="true">
                  <path
                    d="M5.5 7.75L10 12.25l4.5-4.5"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.9"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </div>
            </div>

            <div className="live-pill">
              <span className="live-dot" />
              Harbor 0.25.0 Verified
            </div>
          </div>
        </div>
        <div className="brand-gradient-strip" />
      </header>

      <nav className="subnav-bar" aria-label="Workspace navigation">
        <div className="subnav-inner">
          <div className="subnav-tabs" role="tablist">
            <button
              type="button"
              role="tab"
              aria-selected={view === "benchmark"}
              className={`subnav-tab ${view === "benchmark" ? "active" : ""}`}
              onClick={() => setView("benchmark")}
            >
              Production Benchmark ({repo ? repo.replace(/_/g, "/") : "pallets/click"})
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={view === "lab"}
              className={`subnav-tab ${view === "lab" ? "active" : ""}`}
              onClick={() => setView("lab")}
            >
              ⚡ Live Engine Lab
              <span className="subnav-badge">RUN LIVE</span>
            </button>
          </div>

          <div className="subnav-links">
            {repo && (
              <a
                href={api.reportUrl(repo)}
                target="_blank"
                rel="noreferrer"
                className="subnav-link"
              >
                Audit Report (HTML) ↗
              </a>
            )}
            <a href="/docs" target="_blank" rel="noreferrer" className="subnav-link">
              API Docs (/docs) ↗
            </a>
            <a
              href="https://github.com/sureshsoft09/Innodata-coding-task-factory"
              target="_blank"
              rel="noreferrer"
              className="subnav-link"
            >
              GitHub Repo ↗
            </a>
          </div>
        </div>
      </nav>

      <main className="main-container">
        {view === "lab" ? (
          <LiveLab onInspectLiveTask={openLiveTask} />
        ) : (
          <>
        {error && (
          <div className="error-banner" role="alert">
            <strong>Connection Error:</strong> {error} — ensure the FastAPI backend is running on port{" "}
            <code>8000</code> and pipeline output exists.
          </div>
        )}

        {metrics && (
          <section className="kpi-grid" aria-label="Pipeline metrics">
            <article className="kpi-card accent-emerald">
              <div className="kpi-label">Shipped / Candidates</div>
              <div className="kpi-value">
                {metrics.shipped ?? "-"}
                <span className="kpi-denom"> / {metrics.candidates ?? "-"}</span>
              </div>
              <div className="kpi-sub">
                {yieldPct} yield · {metrics.rejected ?? 0} honest rejects
              </div>
            </article>

            <article className="kpi-card accent-cobalt">
              <div className="kpi-label">Harbor 0.25 Verified</div>
              <div className="kpi-value">
                {metrics.harbor_verified ?? "-"}
                <span className="kpi-denom"> / {metrics.shipped ?? "-"}</span>
              </div>
              <div className="kpi-sub">nop = 0.0 · oracle = 1.0</div>
            </article>

            <article className="kpi-card accent-orange">
              <div className="kpi-label">AST Mutation Kill</div>
              <div className="kpi-value">{killPct}</div>
              <div className="kpi-sub">
                {killMinPct ? `Min ${killMinPct} · 5× batched AST` : "5× batched AST runner"}
              </div>
            </article>

            <article className="kpi-card accent-indigo">
              <div className="kpi-label">Diversity Distance</div>
              <div className="kpi-value">{diversityMean}</div>
              <div className="kpi-sub">
                {metrics.diversity?.unique_categories ?? "-"} categories ·{" "}
                {metrics.diversity?.unique_strategies ?? "-"} strategies
              </div>
            </article>

            <article className="kpi-card accent-teal">
              <div className="kpi-label">Cost / Shipped Task</div>
              <div className="kpi-value">{costPerTask}</div>
              <div className="kpi-sub">
                {totalCostStr}
                {metrics.total_tokens ? ` · ${formatTokens(metrics.total_tokens)}` : ""}
              </div>
            </article>
          </section>
        )}

        {modelEntries.length > 0 && (
          <section className="surface-card">
            <div className="section-header">
              <div>
                <h2 className="section-title">G6 Coding Agent Evaluation (Harbor 0.25.0)</h2>
                <p className="section-desc">
                  Blind Dockerized grading from <code>instruction.md</code> alone with fractional RLVR
                  verifier rewards (<code>0.0 → 1.0</code>).
                </p>
              </div>
              {separationPp !== null && (
                <span className="highlight-pill">+{separationPp} pp Pass@1 Separation</span>
              )}
            </div>

            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Agent / Model</th>
                    <th className="num">Trials</th>
                    <th className="num">Solved (1.0)</th>
                    <th className="num">Partial</th>
                    <th className="num">Failed (0.0)</th>
                    <th>Pass@1</th>
                    <th>Mean Reward</th>
                    <th className="num">Avg Time</th>
                  </tr>
                </thead>
                <tbody>
                  {modelEntries.map(([label, s]) => {
                    const passPct = Math.round((s.pass_at_1 ?? 0) * 100);
                    const rewardNum = typeof s.mean_reward === "number" ? s.mean_reward : 0;
                    const rewardPct = Math.round(rewardNum * 100);
                    return (
                      <tr key={label}>
                        <td>
                          <span className="model-name">{label}</span>
                        </td>
                        <td className="num">{s.evaluated}</td>
                        <td className="num">
                          <span className="count-chip green">{s.solved}</span>
                        </td>
                        <td className="num">
                          <span className={`count-chip ${s.partial > 0 ? "amber" : "neutral"}`}>
                            {s.partial}
                          </span>
                        </td>
                        <td className="num">
                          <span className={`count-chip ${s.failed > 0 ? "red" : "neutral"}`}>
                            {s.failed}
                          </span>
                        </td>
                        <td>
                          <div className="metric-bar-cell">
                            <span className="metric-bar-val">{passPct}%</span>
                            <div className="progress-track">
                              <div
                                className={`progress-fill ${passPct >= 80 ? "emerald" : "cobalt"}`}
                                style={{ width: `${passPct}%` }}
                              />
                            </div>
                          </div>
                        </td>
                        <td>
                          <div className="metric-bar-cell">
                            <span className="metric-bar-val">{rewardNum.toFixed(3)}</span>
                            <div className="progress-track">
                              <div
                                className={`progress-fill ${rewardPct >= 80 ? "teal" : "orange"}`}
                                style={{ width: `${rewardPct}%` }}
                              />
                            </div>
                          </div>
                        </td>
                        <td className="num muted-text">
                          {s.mean_duration_s ? formatDuration(s.mean_duration_s) : "—"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>
        )}

        <section className="surface-card">
          <div className="section-header wrap">
            <div>
              <h2 className="section-title">7-Gate Verification Matrix (G0–G6)</h2>
              <p className="section-desc">
                Click any shipped or rejected task row to inspect full specs, gate timings, SWE-bench
                splits, and syntax-colored reference diffs.
              </p>
            </div>

            <div className="table-toolbar">
              <div className="filter-pills" role="group" aria-label="Filter tasks by shipping status">
                <button
                  type="button"
                  className={`filter-pill ${filter === "all" ? "active" : ""}`}
                  onClick={() => setFilter("all")}
                >
                  All <span className="pill-count">{tasks.length}</span>
                </button>
                <button
                  type="button"
                  className={`filter-pill ${filter === "shipped" ? "active" : ""}`}
                  onClick={() => setFilter("shipped")}
                >
                  Shipped <span className="pill-count">{shippedCount}</span>
                </button>
                <button
                  type="button"
                  className={`filter-pill ${filter === "rejected" ? "active" : ""}`}
                  onClick={() => setFilter("rejected")}
                >
                  Rejected <span className="pill-count">{rejectedCount}</span>
                </button>
              </div>

              <div className="search-wrap">
                <svg className="search-icon" viewBox="0 0 20 20" width="15" height="15" aria-hidden="true">
                  <circle cx="9" cy="9" r="5.5" fill="none" stroke="currentColor" strokeWidth="1.7" />
                  <path d="M13.5 13.5L17 17" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
                </svg>
                <input
                  type="search"
                  className="search-input"
                  placeholder="Search task, category, difficulty..."
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
              </div>
            </div>
          </div>

          <div className="table-wrap">
            <table className="data-table task-table">
              <thead>
                <tr>
                  <th className="task-col">Task</th>
                  <th>Category</th>
                  <th className="center">Diff</th>
                  <th className="center">Strat</th>
                  {GATES.map((g) => (
                    <th key={g} className="center gate-col" title={g}>
                      {g.split("_")[0]}
                    </th>
                  ))}
                  <th className="center">Status</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {filteredTasks.length === 0 ? (
                  <tr>
                    <td colSpan={GATES.length + 6} className="empty-state">
                      No tasks match your current filter.
                    </td>
                  </tr>
                ) : (
                  filteredTasks.map((t) => {
                    const isLoading = loadingTaskId === t.task_id;
                    return (
                      <tr
                        key={t.task_id}
                        onClick={() => openTask(t)}
                        className={`task-row ${t.shipped ? "row-shipped" : "row-rejected"}`}
                        tabIndex={0}
                        onKeyDown={(e) => {
                          if (e.key === "Enter" || e.key === " ") {
                            e.preventDefault();
                            openTask(t);
                          }
                        }}
                      >
                        <td className="task-col">
                          <div className="task-title" title={t.title}>
                            {t.title}
                          </div>
                          <div className="task-id">{t.task_id}</div>
                        </td>
                        <td>
                          <span className="cat-chip" title={t.category.replace(/_/g, " ")}>
                            {formatCategory(t.category)}
                          </span>
                        </td>
                        <td className="center">
                          <DifficultyBadge difficulty={t.difficulty} />
                        </td>
                        <td className="center">
                          <span className="strat-badge" title={formatStrategy(t.strategy)}>
                            {formatStrategyShort(t.strategy)}
                          </span>
                        </td>
                        {GATES.map((g) => (
                          <td key={g} className="center gate-col">
                            <GateBadge status={t.gates[g]} compact />
                          </td>
                        ))}
                        <td className="center">
                          <span className={`status-pill sm ${t.shipped ? "shipped" : "rejected"}`}>
                            {t.shipped ? "SHIPPED" : "REJECTED"}
                          </span>
                        </td>
                        <td className="inspect-col">
                          <span className="inspect-action">{isLoading ? "…" : "View →"}</span>
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
        </section>
          </>
        )}
      </main>

      {detail && (
        <TaskModal
          detail={detail}
          summary={selectedSummary}
          downloadUrl={detailDownloadUrl}
          onClose={() => {
            setDetail(null);
            setDetailDownloadUrl(undefined);
            setSelectedSummary(null);
          }}
        />
      )}
    </div>
  );
}
