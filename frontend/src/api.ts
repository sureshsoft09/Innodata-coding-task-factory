export type GateStatus = "pass" | "fail" | "skipped";

export interface TaskSummary {
  task_id: string;
  title: string;
  category: string;
  strategy: string;
  difficulty: string;
  shipped: boolean;
  gates: Record<string, GateStatus>;
}

export interface GateResult {
  gate: string;
  status: GateStatus;
  summary: string;
  details: Record<string, unknown>;
  duration_s: number;
}

export interface HarborFile {
  path: string;
  language: string;
  content: string;
}

export interface TaskDetail {
  evidence: {
    task_id: string;
    title: string;
    category?: string;
    strategy?: string;
    difficulty?: string;
    shipped: boolean;
    reasons: string[];
    gates: GateResult[];
    total_cost_usd?: number;
    total_duration_s?: number;
  };
  instruction: string;
  patch: string | null;
  fail_to_pass?: string[];
  pass_to_pass_count?: number;
  harbor_files?: HarborFile[];
}

export interface AgentModelSummary {
  evaluated: number;
  solved: number;
  partial: number;
  failed: number;
  crashed?: number;
  pass_at_1: number;
  mean_reward: number;
  mean_duration_s?: number;
}

export interface RepoMetrics {
  candidates?: number;
  shipped?: number;
  rejected?: number;
  yield?: number;
  harbor_verified?: number;
  mutation_kill_rate_mean?: number;
  mutation_kill_rate_min?: number;
  total_cost_usd?: number;
  cost_per_shipped_task_usd?: number;
  total_tokens?: number;
  diversity?: {
    mean_instruction_distance?: number;
    min_instruction_distance?: number;
    unique_categories?: number;
    unique_strategies?: number;
  };
  agent_eval?: {
    evaluated_tasks?: number;
    by_model?: Record<string, AgentModelSummary>;
  };
  [key: string]: unknown;
}

export interface LiveSmokeTaskItem {
  summary: TaskSummary;
  detail: TaskDetail;
}

export interface LiveSmokeResult {
  run_id: string;
  executed_at: string;
  repo: string;
  duration_s: number;
  smoke_ok: boolean;
  baseline: {
    stable_passing: number;
    stable_passing_nodes: number;
    flaky: number;
    runs: number;
  };
  repo_profile: Record<string, number>;
  metrics: RepoMetrics;
  tasks: LiveSmokeTaskItem[];
}

export interface MutantItem {
  mutant_id: string;
  description: string;
  lineno: number;
  diff: string;
}

export interface LiveMutateResult {
  filename: string;
  duration_ms: number;
  total_mutants: number;
  operator_counts: Record<string, number>;
  mutants: MutantItem[];
}

export interface SafetyLayerResult {
  name: string;
  status: "pass" | "fail";
  hits: string[];
}

export interface LiveSafetyResult {
  passed: boolean;
  verdict: "PASS" | "REJECT";
  duration_ms: number;
  hits: string[];
  layers: SafetyLayerResult[];
}

export interface LiveAIStatus {
  enabled: boolean;
  provider: string;
  project: string | null;
  location: string;
  model: string;
  runs_used: number;
  max_runs: number;
  runs_remaining: number;
  spent_usd: number;
  budget_usd: number;
  tokens_used: number;
  ip_limit_per_10m: number;
}

export interface LiveSynthesizeRequest {
  filename: string;
  source_code: string;
  strategy: string;
  category: string;
  difficulty: string;
  focus: string;
}

export interface LiveSynthesizeResult {
  model: string;
  location: string;
  duration_s: number;
  tokens: { input: number; output: number; total: number };
  cost_usd: number;
  overall_status: "READY_FOR_HARBOR" | "NEEDS_REPAIR";
  quota: LiveAIStatus;
  task: {
    title: string;
    strategy: string;
    category: string;
    difficulty: string;
    rationale: string;
    rules: string[];
    instruction_md: string;
    solution_code: string;
    feature_tests_code: string;
    patch_diff: string;
  };
  gates: {
    G0_safety: {
      status: "pass" | "fail";
      summary: string;
      hits: string[];
      syntax_errors: string[];
    };
    G3_mutation: {
      status: "pass" | "fail";
      summary: string;
      total_mutants: number;
      operator_counts: Record<string, number>;
      mutants: MutantItem[];
    };
    G5_clarity: {
      status: "pass" | "fail";
      summary: string;
      score: number;
      realistic: boolean;
      unspecified_tested_behaviours: string[];
      ambiguities: string[];
      realism_issues: string[];
      comments: string;
    };
  };
}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`/api${path}`);
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json() as Promise<T>;
}

async function post<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    const raw = await res.text();
    try {
      const parsed = JSON.parse(raw) as { detail?: string };
      throw new Error(parsed.detail || `${res.status} ${raw}`);
    } catch {
      throw new Error(`${res.status} ${raw}`);
    }
  }
  return res.json() as Promise<T>;
}

export const api = {
  repos: () => get<string[]>("/repos"),
  metrics: (repo: string) => get<RepoMetrics>(`/repos/${repo}/metrics`),
  tasks: (repo: string) => get<TaskSummary[]>(`/repos/${repo}/tasks`),
  task: (repo: string, id: string) => get<TaskDetail>(`/repos/${repo}/tasks/${id}`),
  downloadTaskUrl: (repo: string, id: string) => `/api/repos/${repo}/tasks/${id}/download`,
  reportUrl: (repo: string) => `/api/repos/${repo}/report`,
  liveSmoke: () => post<LiveSmokeResult>("/live/smoke"),
  liveMutate: (payload: { filename: string; source: string; limit?: number }) =>
    post<LiveMutateResult>("/live/mutate", payload),
  liveSafety: (payload: {
    title: string;
    instruction: string;
    rules: string[];
    solution_code: string;
    test_code: string;
  }) => post<LiveSafetyResult>("/live/safety", payload),
  liveAiStatus: () => get<LiveAIStatus>("/live/ai-status"),
  liveSynthesize: (payload: LiveSynthesizeRequest) =>
    post<LiveSynthesizeResult>("/live/synthesize", payload),
};
