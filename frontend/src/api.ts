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

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`/api${path}`);
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json() as Promise<T>;
}

export const api = {
  repos: () => get<string[]>("/repos"),
  metrics: (repo: string) => get<RepoMetrics>(`/repos/${repo}/metrics`),
  tasks: (repo: string) => get<TaskSummary[]>(`/repos/${repo}/tasks`),
  task: (repo: string, id: string) => get<TaskDetail>(`/repos/${repo}/tasks/${id}`),
};
