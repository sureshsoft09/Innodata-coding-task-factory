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
  evidence: { task_id: string; title: string; shipped: boolean; reasons: string[]; gates: GateResult[] };
  instruction: string;
  patch: string | null;
  fail_to_pass?: string[];
  pass_to_pass_count?: number;
}

async function get<T>(path: string): Promise<T> {
  const res = await fetch(`/api${path}`);
  if (!res.ok) throw new Error(`${res.status} ${await res.text()}`);
  return res.json() as Promise<T>;
}

export const api = {
  repos: () => get<string[]>("/repos"),
  metrics: (repo: string) => get<Record<string, unknown>>(`/repos/${repo}/metrics`),
  tasks: (repo: string) => get<TaskSummary[]>(`/repos/${repo}/tasks`),
  task: (repo: string, id: string) => get<TaskDetail>(`/repos/${repo}/tasks/${id}`),
};
