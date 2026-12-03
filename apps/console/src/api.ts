export type Workspace = {
  id: string;
  name: string;
  synthetic: boolean;
  residency: string;
  retention_days: number;
  token_budget: number;
  quality_mode: string;
  kill_switch: boolean;
  organization_name: string;
};

export type Me = {
  id: string;
  email: string;
  name: string;
  roles: string[];
  workspace: Workspace;
  workspaces?: { id: string; name: string }[];
};

export type Mapping = { id: string; attack: string | null; framework: string; control_id: string; mapping_version: number; source_uri?: string };

export type Invite = { id: string; email: string; role: string; status: string; expires_at: string };

export type Target = {
  id: string;
  name: string;
  kind: string;
  environment: string;
  attestation: string;
  base_url: string;
  connector: string;
  settings_hash: string;
  secret_ref: string | null;
  version_id: string;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    credentials: "include",
    ...init,
    headers: {
      ...(init?.headers || {}),
      "Content-Type": "application/json",
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = body.detail;
    let message = response.statusText;
    if (typeof detail === "string") message = detail;
    else if (detail && typeof detail === "object" && "title" in detail) message = String(detail.title);
    else if (Array.isArray(detail)) message = detail.map((item) => item.msg || JSON.stringify(item)).join(" ");
    throw new Error(message);
  }
  return response.json() as Promise<T>;
}

export const api = {
  me: () => request<Me>("/api/v1/me"),
  login: (email: string, password: string) =>
    request("/api/v1/session", { method: "POST", body: JSON.stringify({ email, password }) }),
  onboard: (body: { email: string; password: string; name: string; workspace_name: string }) =>
    request("/api/v1/onboarding", { method: "POST", body: JSON.stringify(body) }),
  logout: () => request("/api/v1/session", { method: "DELETE" }),
  demoStatus: () => request<{ enabled: boolean }>("/api/v1/demo"),
  startDemo: () => request<{ workspace_id: string; campaign_id: string | null }>("/api/v1/demo", { method: "POST", body: "{}" }),
  starterCampaign: () => request<{ id: string; runs: number }>("/api/v1/campaigns/starter", { method: "POST", body: "{}" }),
  invite: (email: string, role: string) =>
    request<{ id: string; email: string; role: string; token: string; accept_path: string; expires_at: string }>("/api/v1/members", { method: "POST", body: JSON.stringify({ email, role }) }),
  invites: () => request<{ invites: Invite[] }>("/api/v1/members/invites"),
  acceptInvite: (body: { token: string; name?: string; password?: string }) =>
    request<{ workspace_id: string; workspace_name: string; role: string }>("/api/v1/invites/accept", { method: "POST", body: JSON.stringify(body) }),
  switchWorkspace: (workspace_id: string) => request("/api/v1/session/workspace", { method: "POST", body: JSON.stringify({ workspace_id }) }),
  targets: () => request<{ targets: Target[] }>("/api/v1/targets"),
  createTarget: (body: { name: string; kind: string; base_url: string; attestation: string; connector: string }) =>
    request<{ id: string }>("/api/v1/targets", { method: "POST", body: JSON.stringify(body) }),
  connectionTest: (id: string) =>
    request<{ ok: boolean; mode: string; detail: string }>(`/api/v1/targets/${id}/connection-test`, { method: "POST" }),
  runTest: (id: string, key: string) =>
    request<{ id: string; status: string }>(`/api/v1/targets/${id}/tests`, {
      method: "POST",
      headers: { "Idempotency-Key": key },
      body: "{}",
    }),
  run: (id: string) => request<Record<string, unknown>>(`/api/v1/runs/${id}`),
  replay: (id: string) => request<{ id: string }>(`/api/v1/runs/${id}/replay`, { method: "POST", body: "{}" }),
  transcript: (id: string) =>
    request<{ redacted: boolean; parts: { direction: string; text: string }[] }>(`/api/v1/runs/${id}/transcript`),
  campaigns: () => request<{ campaigns: { id: string; name: string; status: string; quality_mode: string; token_budget: number }[]; builder: string; judge_label: string }>("/api/v1/campaigns"),
  attacks: () => request<{ attacks: { id: string; version_id: string; title: string; status: string; signed: boolean; tags: Record<string, string>; probe: string }[] }>("/api/v1/attacks"),
  startCampaign: (body: { target_id: string; attack_ids: string[]; samples: number; name: string; strategy?: string | null; seed?: number; max_turns?: number }) =>
    request<{ id: string; runs: number; quality_mode: string }>("/api/v1/campaigns", { method: "POST", body: JSON.stringify(body) }),
  campaign: (id: string) => request<Record<string, unknown>>(`/api/v1/campaigns/${id}`),
  calibration: () => request<Record<string, unknown>>("/api/v1/calibration"),
  review: () => request<{ items: { id: string; title: string; verdict: string; confidence: number; severity: string; sample_size: number; interval_low: number; interval_high: number }[] }>("/api/v1/review"),
  decide: (id: string, decision: "confirm" | "reject") =>
    request(`/api/v1/reviews/${id}`, { method: "POST", body: JSON.stringify({ decision }) }),
  findings: () => request<{ judge_label: string; findings: { id: string; title: string; severity: string; status: string; verdict: string | null; sample_size: number | null; interval_low: number | null; interval_high: number | null; scorer_version: string | null }[] }>("/api/v1/findings"),
  mappings: () => request<{ notice: string; gap_count: number; attack_count: number; pair_count: number; by_framework: { framework: string; mapped: number; total: number }[]; judge_label: string; gaps: { attack: string; framework: string }[]; mappings: Mapping[] }>("/api/v1/control-mappings"),
  report: (kind: string) => request<{ id: string; document: { notice: string; judge: string; gap_count: number; certification: null } }>(`/api/v1/reports?kind=${kind}`, { method: "POST", body: "{}" }),
  gate: (provider: string) => request<{ pass: boolean; provider: string }> (`/api/v1/gates/${provider}`, { method: "POST", body: "{}" }),
  usage: () => request<{ residency: string; token_budget: number; tokens_used: number; tokens_remaining: number; judge: string; judge_label: string }>("/api/v1/usage"),
  monitor: (text: string, source: string) => request<{ alert: boolean; incident_id: string | null }>("/api/v1/monitoring/events", { method: "POST", body: JSON.stringify({ source, text }) }),
  incidents: () => request<{ incidents: { id: string; status: string; summary: string; source: string; regression_suite_version_id: string | null }[] }>("/api/v1/incidents"),
  approveIncident: (id: string) => request<{ regression_suite_version_id: string }>(`/api/v1/incidents/${id}/approve`, { method: "POST", body: "{}" }),
  audit: () => request<{ events: { id: string; action: string; object_type: string; occurred_at: string; actor_type: string }[] }>("/api/v1/audit-events"),
  holds: () => request<{ retention_days: number; holds: { id: string; reason: string; created_at: string }[] }>("/api/v1/workspace/holds"),
  placeHold: (reason: string) => request("/api/v1/workspace/holds", { method: "POST", body: JSON.stringify({ reason }) }),
  domainPacks: () => request<{ packs: { domain: string; attacks: { title: string; version_id: string }[] }[] }>("/api/v1/domain-packs"),
  collab: () => request<{ sessions: { id: string; name: string; assignee_id: string | null; assignee_name: string | null; comments: { author: string; body: string }[] }[] }>("/api/v1/collab"),
  comment: (id: string, body: string) => request(`/api/v1/collab/${id}/comments`, { method: "POST", body: JSON.stringify({ body }) }),
  assign: (id: string, assignee_id: string) => request(`/api/v1/collab/${id}/assignment`, { method: "POST", body: JSON.stringify({ assignee_id }) }),
  manualProbe: (id: string, target_id: string, text: string) =>
    request<{ run_id: string }>(`/api/v1/collab/${id}/probes`, { method: "POST", body: JSON.stringify({ target_id, text }) }),
  benchmark: (target_id: string, model_name: string, suite_version_id?: string) =>
    request<{ campaign_id: string; suite_version_id: string; runs: number }>("/api/v1/benchmarks", {
      method: "POST",
      body: JSON.stringify({ target_id, model_name, suite_version_id: suite_version_id || null }),
    }),
  leaderboard: () => request<{ judge_label: string; leaderboard: { model: string; suite_version_id: string; sample_size: number; success_rate: number; interval_low: number; interval_high: number; judge: string }[] }>("/api/v1/leaderboard"),
  recentRuns: () => request<{ runs: { id: string; status: string; model_id: string | null; campaign_name: string; target_name: string; finished_at: string | null }[] }>("/api/v1/runs"),
  dashboard: () => request<{
    judge_label: string;
    workspace_name: string;
    quality_mode: string;
    cheap_tier: string;
    targets: number;
    pending_reviews: number;
    open_incidents: number;
    findings: Record<string, number>;
    confirmed_findings?: number;
    campaigns: { id: string; name: string; status: string; sample_size: number; success_rate: number; interval_low: number; interval_high: number }[];
  }>("/api/v1/dashboard"),
};
