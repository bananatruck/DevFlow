/** The local DevFlow server. */
const BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api";

export type RunStatus =
  | "queued"
  | "planning"
  | "checklist"
  | "executing"
  | "validating"
  | "repairing"
  | "summarizing"
  | "completed"
  | "failed"
  | "cancelled";

export interface Run {
  run_id: string;
  feature_request: string;
  repo_path: string;
  status: RunStatus;
  branch: string | null;
  tests: "passed" | "failed" | "none" | null;
  message: string | null;
  created_at: string;
  ended_at: string | null;
}

export type Artifacts = Record<"plan" | "checklist" | "diff" | "test_log" | "summary", string | null>;

export interface NewRun {
  feature_request: string;
  repo_path: string;
  base_branch: string;
  test_command: string;
  model_profile: string;
}

export const isOver = (status: RunStatus) => ["completed", "failed", "cancelled"].includes(status);

async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(BASE + path, {
      method,
      headers: body ? { "Content-Type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("The DevFlow server is not answering. Start it with devflow-server.");
  }
  const answer = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(typeof answer.detail === "string" ? answer.detail : `The server answered ${response.status}.`);
  }
  return answer;
}

export const api = {
  runs: () => call<{ runs: Run[]; total: number }>("/runs"),
  run: (id: string) => call<Run>(`/runs/${encodeURIComponent(id)}`),
  artifacts: (id: string) => call<Artifacts>(`/runs/${encodeURIComponent(id)}/artifacts`),
  start: (run: NewRun) => call<Run>("/runs", "POST", run),
  cancel: (id: string) => call<{ status: string }>(`/runs/${encodeURIComponent(id)}`, "DELETE"),
};
