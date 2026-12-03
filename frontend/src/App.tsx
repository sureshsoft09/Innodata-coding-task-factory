// C-14 dashboard (first version): repo picker, metrics, task table, task detail with gate evidence.
// TODO(P4-2): runs page with live progress (SSE), charts (Recharts), diff viewer, agent results.
import { useEffect, useState } from "react";
import { api, GateStatus, TaskDetail, TaskSummary } from "./api";

const GATES = ["G0_structure", "G1_starting_state", "G2_reference", "G3_mutation", "G4_partial", "G5_clarity", "G5b_harbor", "G6_agents"];

function Badge({ status }: { status?: GateStatus }) {
  return <span className={`badge ${status ?? "none"}`}>{status ?? "-"}</span>;
}

export default function App() {
  const [repos, setRepos] = useState<string[]>([]);
  const [repo, setRepo] = useState<string>("");
  const [metrics, setMetrics] = useState<Record<string, unknown> | null>(null);
  const [tasks, setTasks] = useState<TaskSummary[]>([]);
  const [detail, setDetail] = useState<TaskDetail | null>(null);
  const [error, setError] = useState<string>("");

  useEffect(() => {
    api.repos().then((r) => { setRepos(r); if (r.length) setRepo(r[0]); }).catch((e) => setError(String(e)));
  }, []);

  useEffect(() => {
    if (!repo) return;
    setDetail(null);
    api.metrics(repo).then(setMetrics).catch(() => setMetrics(null));
    api.tasks(repo).then(setTasks).catch((e) => setError(String(e)));
  }, [repo]);

  return (
    <div className="app">
      <header>
        <h1>Task Factory</h1>
        <select value={repo} onChange={(e) => setRepo(e.target.value)}>
          {repos.map((r) => <option key={r}>{r}</option>)}
        </select>
      </header>
      {error && <p className="error">{error} - is the API running on port 8000 and has the pipeline run?</p>}

      {metrics && (
        <section className="cards">
          {["candidates", "shipped", "rejected", "yield", "harbor_verified", "mutation_kill_rate_mean", "total_cost_usd"].map((k) => (
            <div className="card" key={k}><div className="label">{k.replace(/_/g, " ")}</div><div className="value">{String(metrics[k] ?? "-")}</div></div>
          ))}
        </section>
      )}

      {Boolean(metrics?.agent_eval && (metrics.agent_eval as { by_model?: Record<string, unknown> }).by_model) && (
        <section>
          <h2>G6 Coding Agent Evaluation (Harbor 0.25)</h2>
          <table>
            <thead>
              <tr><th>Agent / Model</th><th>Evaluated</th><th>Solved (1.0)</th><th>Partial</th><th>Failed (0.0)</th><th>Pass@1</th><th>Mean Reward</th></tr>
            </thead>
            <tbody>
              {Object.entries((metrics!.agent_eval as { by_model: Record<string, Record<string, number>> }).by_model).map(([label, s]) => (
                <tr key={label}>
                  <td><b>{label}</b></td>
                  <td>{s.evaluated}</td>
                  <td>{s.solved}</td>
                  <td>{s.partial}</td>
                  <td>{s.failed}</td>
                  <td><b>{Math.round((s.pass_at_1 ?? 0) * 100)}%</b></td>
                  <td>{s.mean_reward ?? "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      )}

      <section>
        <table>
          <thead>
            <tr><th>Task</th><th>Category</th><th>Strategy</th>{GATES.map((g) => <th key={g}>{g.split("_")[0]}</th>)}<th>Shipped</th></tr>
          </thead>
          <tbody>
            {tasks.map((t) => (
              <tr key={t.task_id} onClick={() => api.task(repo, t.task_id).then(setDetail)} className="clickable">
                <td>{t.title}<div className="muted">{t.task_id}</div></td>
                <td>{t.category}</td><td>{t.strategy}</td>
                {GATES.map((g) => <td key={g}><Badge status={t.gates[g]} /></td>)}
                <td>{t.shipped ? "YES" : "no"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      {detail && (
        <section className="detail">
          <h2>{detail.evidence.title} - {detail.evidence.shipped ? "SHIPPED" : "REJECTED"}</h2>
          {detail.evidence.reasons.length > 0 && <p className="error">{detail.evidence.reasons.join("; ")}</p>}
          <div className="grid">
            <div><h3>Instruction</h3><pre>{detail.instruction}</pre></div>
            <div>
              <h3>Gate evidence</h3>
              <ul>{detail.evidence.gates.map((g) => <li key={g.gate}><Badge status={g.status} /> <b>{g.gate}</b> {g.summary}</li>)}</ul>
              {detail.fail_to_pass && detail.fail_to_pass.length > 0 && (
                <><h3>SWE-bench Test Split ({detail.fail_to_pass.length} fail_to_pass / {detail.pass_to_pass_count ?? 0} pass_to_pass)</h3>
                <pre>{detail.fail_to_pass.join("\n")}</pre></>
              )}
              {detail.patch && <><h3>Reference patch</h3><pre>{detail.patch}</pre></>}
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
