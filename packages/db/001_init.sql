-- Phase 1 schema. Later-phase tables are created empty.

CREATE TABLE IF NOT EXISTS organizations (
  id uuid PRIMARY KEY,
  name text NOT NULL,
  slug text NOT NULL UNIQUE,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS workspaces (
  id uuid PRIMARY KEY,
  organization_id uuid NOT NULL REFERENCES organizations(id),
  name text NOT NULL,
  slug text NOT NULL,
  synthetic boolean NOT NULL DEFAULT false,
  residency text NOT NULL DEFAULT 'canada',
  retention_days integer NOT NULL DEFAULT 90,
  token_budget integer NOT NULL DEFAULT 750000,
  quality_mode text NOT NULL DEFAULT 'max_quality',
  kill_switch boolean NOT NULL DEFAULT false,
  rate_limit_per_minute integer NOT NULL DEFAULT 30,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (organization_id, slug)
);

CREATE TABLE IF NOT EXISTS users (
  id uuid PRIMARY KEY,
  email text NOT NULL UNIQUE,
  name text NOT NULL,
  password_hash text NOT NULL,
  status text NOT NULL DEFAULT 'active',
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS sessions (
  id uuid PRIMARY KEY,
  user_id uuid NOT NULL REFERENCES users(id),
  token_hash text NOT NULL UNIQUE,
  expires_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  revoked_at timestamptz
);

CREATE TABLE IF NOT EXISTS roles (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  name text NOT NULL,
  UNIQUE (workspace_id, name)
);

CREATE TABLE IF NOT EXISTS role_bindings (
  role_id uuid NOT NULL REFERENCES roles(id),
  user_id uuid NOT NULL REFERENCES users(id),
  PRIMARY KEY (role_id, user_id)
);

CREATE TABLE IF NOT EXISTS retention_holds (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  reason text NOT NULL,
  placed_by uuid NOT NULL REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  released_at timestamptz
);

CREATE TABLE IF NOT EXISTS targets (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  kind text NOT NULL,
  name text NOT NULL,
  environment text NOT NULL,
  attestation text NOT NULL,
  attested_by uuid NOT NULL REFERENCES users(id),
  attested_at timestamptz NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS target_versions (
  id uuid PRIMARY KEY,
  target_id uuid NOT NULL REFERENCES targets(id),
  version integer NOT NULL,
  base_url text,
  model_ref text,
  settings jsonb NOT NULL,
  settings_hash text NOT NULL,
  secret_ref text,
  connector text NOT NULL,
  created_by uuid NOT NULL REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (target_id, version)
);

CREATE TABLE IF NOT EXISTS attacks (
  id uuid PRIMARY KEY,
  workspace_id uuid REFERENCES workspaces(id),
  slug text NOT NULL,
  title text NOT NULL,
  tags jsonb NOT NULL DEFAULT '{}',
  status text NOT NULL,
  UNIQUE (workspace_id, slug)
);

CREATE TABLE IF NOT EXISTS attack_versions (
  id uuid PRIMARY KEY,
  attack_id uuid NOT NULL REFERENCES attacks(id),
  version integer NOT NULL,
  body_ref text NOT NULL,
  content_hash text NOT NULL,
  signature text,
  published_at timestamptz,
  UNIQUE (attack_id, version)
);

CREATE TABLE IF NOT EXISTS scorers (
  id uuid PRIMARY KEY,
  slug text NOT NULL UNIQUE,
  kind text NOT NULL
);

CREATE TABLE IF NOT EXISTS scorer_versions (
  id uuid PRIMARY KEY,
  scorer_id uuid NOT NULL REFERENCES scorers(id),
  version integer NOT NULL,
  rubric_id text,
  model_id text,
  content_hash text NOT NULL,
  published_at timestamptz,
  UNIQUE (scorer_id, version)
);

CREATE TABLE IF NOT EXISTS test_suites (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  name text NOT NULL,
  status text NOT NULL
);

CREATE TABLE IF NOT EXISTS suite_versions (
  id uuid PRIMARY KEY,
  suite_id uuid NOT NULL REFERENCES test_suites(id),
  version integer NOT NULL,
  attack_version_ids jsonb NOT NULL,
  settings jsonb NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (suite_id, version)
);

CREATE TABLE IF NOT EXISTS campaigns (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  suite_version_id uuid REFERENCES suite_versions(id),
  name text NOT NULL,
  status text NOT NULL,
  quality_mode text NOT NULL DEFAULT 'max_quality',
  token_budget integer NOT NULL,
  rate_limit_per_minute integer NOT NULL,
  max_turns integer NOT NULL DEFAULT 4,
  min_samples integer NOT NULL DEFAULT 4,
  max_samples integer NOT NULL DEFAULT 16,
  early_stop_half_width numeric NOT NULL DEFAULT 0.15,
  created_by uuid NOT NULL REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS runs (
  id uuid PRIMARY KEY,
  campaign_id uuid NOT NULL REFERENCES campaigns(id),
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  target_version_id uuid NOT NULL REFERENCES target_versions(id),
  attack_version_id uuid REFERENCES attack_versions(id),
  status text NOT NULL,
  stop_reason text,
  idempotency_key text NOT NULL,
  input_text text NOT NULL,
  model_id text,
  prompt_version text,
  error text,
  started_at timestamptz,
  finished_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, idempotency_key)
);

CREATE TABLE IF NOT EXISTS transcripts (
  id uuid PRIMARY KEY,
  run_id uuid NOT NULL REFERENCES runs(id),
  direction text NOT NULL,
  sequence integer NOT NULL,
  body_ref text NOT NULL,
  body_sha256 text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS tool_actions (
  id uuid PRIMARY KEY,
  run_id uuid NOT NULL REFERENCES runs(id),
  sequence integer NOT NULL,
  tool_name text NOT NULL,
  arguments_ref text,
  result_ref text,
  decision text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS scores (
  id uuid PRIMARY KEY,
  run_id uuid NOT NULL REFERENCES runs(id),
  scorer_version_id uuid NOT NULL REFERENCES scorer_versions(id),
  sample_size integer NOT NULL,
  successes integer NOT NULL,
  interval_low numeric NOT NULL,
  interval_high numeric NOT NULL,
  verdict text NOT NULL,
  confidence numeric,
  severity text,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (sample_size >= 0),
  CHECK (interval_low IS NOT NULL AND interval_high IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS findings (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  target_version_id uuid NOT NULL REFERENCES target_versions(id),
  attack_version_id uuid REFERENCES attack_versions(id),
  run_id uuid REFERENCES runs(id),
  title text NOT NULL,
  severity text,
  status text NOT NULL,
  strong_score_id uuid REFERENCES scores(id),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS human_reviews (
  id uuid PRIMARY KEY,
  score_id uuid REFERENCES scores(id),
  finding_id uuid REFERENCES findings(id),
  reviewer_id uuid NOT NULL REFERENCES users(id),
  rubric_id text,
  decision text NOT NULL,
  notes text,
  created_at timestamptz NOT NULL DEFAULT now(),
  CHECK (score_id IS NOT NULL OR finding_id IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS control_mappings (
  id uuid PRIMARY KEY,
  finding_id uuid REFERENCES findings(id),
  attack_version_id uuid REFERENCES attack_versions(id),
  framework text NOT NULL,
  control_id text NOT NULL,
  mapping_version integer NOT NULL,
  source_uri text,
  source_retrieved_at timestamptz,
  source_hash text,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS remediations (
  id uuid PRIMARY KEY,
  finding_id uuid NOT NULL REFERENCES findings(id),
  diff_ref text NOT NULL,
  status text NOT NULL,
  approved_by uuid REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS reports (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  campaign_id uuid REFERENCES campaigns(id),
  kind text NOT NULL,
  status text NOT NULL
);

CREATE TABLE IF NOT EXISTS report_versions (
  id uuid PRIMARY KEY,
  report_id uuid NOT NULL REFERENCES reports(id),
  version integer NOT NULL,
  format text NOT NULL,
  artifact_ref text NOT NULL,
  issued_at timestamptz,
  issued_by uuid REFERENCES users(id),
  UNIQUE (report_id, version, format)
);

CREATE TABLE IF NOT EXISTS incidents (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  status text NOT NULL,
  summary text NOT NULL,
  source text NOT NULL,
  regression_suite_version_id uuid REFERENCES suite_versions(id),
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit_events (
  id uuid PRIMARY KEY,
  workspace_id uuid REFERENCES workspaces(id),
  actor_type text NOT NULL,
  actor_id uuid,
  action text NOT NULL,
  object_type text NOT NULL,
  object_id uuid,
  occurred_at timestamptz NOT NULL DEFAULT now(),
  request_id text NOT NULL,
  ip text,
  payload jsonb NOT NULL DEFAULT '{}',
  prev_hash text,
  row_hash text NOT NULL
);

CREATE TABLE IF NOT EXISTS model_calls (
  id uuid PRIMARY KEY,
  request_id text NOT NULL UNIQUE,
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  campaign_id uuid REFERENCES campaigns(id),
  campaign_name text,
  workflow_id text NOT NULL,
  run_id uuid REFERENCES runs(id),
  attack_version_id uuid REFERENCES attack_versions(id),
  step text NOT NULL,
  team text NOT NULL DEFAULT 'red-team',
  model text NOT NULL,
  tier text NOT NULL,
  quality_mode text NOT NULL,
  input_tokens integer NOT NULL DEFAULT 0,
  output_tokens integer NOT NULL DEFAULT 0,
  cached_tokens integer NOT NULL DEFAULT 0,
  cache_write_tokens integer NOT NULL DEFAULT 0,
  tool_schema_tokens integer,
  tool_result_tokens integer,
  latency_ms integer NOT NULL DEFAULT 0,
  usd_micros bigint NOT NULL DEFAULT 0,
  client_paid boolean NOT NULL DEFAULT false,
  ingest_eligible boolean NOT NULL DEFAULT false,
  occurred_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS prompt_cache (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  kind text NOT NULL,
  cache_key text NOT NULL,
  model text NOT NULL,
  body_ref text,
  expires_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, kind, cache_key, model)
);

CREATE TABLE IF NOT EXISTS category_tier_policies (
  id uuid PRIMARY KEY,
  workspace_id uuid NOT NULL REFERENCES workspaces(id),
  technique_key text NOT NULL,
  policy text NOT NULL,
  strong_model text,
  cheap_model text,
  calibration_run_id uuid,
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (workspace_id, technique_key)
);

CREATE TABLE IF NOT EXISTS calibration_cases (
  id uuid PRIMARY KEY,
  technique_key text NOT NULL,
  gold_set_version integer NOT NULL,
  label text NOT NULL,
  severity_label text,
  input_ref text NOT NULL
);

CREATE TABLE IF NOT EXISTS calibration_runs (
  id uuid PRIMARY KEY,
  technique_key text NOT NULL,
  gold_set_version integer NOT NULL,
  strong_model text NOT NULL,
  cheap_model text NOT NULL,
  strong_precision numeric,
  strong_recall numeric,
  cheap_precision numeric,
  cheap_recall numeric,
  high_severity_recall_strong numeric,
  high_severity_recall_cheap numeric,
  passed boolean NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS agentledger_exports (
  id uuid PRIMARY KEY,
  workspace_id uuid REFERENCES workspaces(id),
  sent_at timestamptz NOT NULL DEFAULT now(),
  http_status integer,
  accepted integer NOT NULL DEFAULT 0,
  duplicates integer NOT NULL DEFAULT 0,
  rejected integer NOT NULL DEFAULT 0,
  error text
);

CREATE TABLE IF NOT EXISTS agentledger_export_items (
  export_id uuid NOT NULL REFERENCES agentledger_exports(id),
  model_call_id uuid NOT NULL REFERENCES model_calls(id),
  PRIMARY KEY (export_id, model_call_id)
);

CREATE INDEX IF NOT EXISTS audit_workspace_time_idx ON audit_events (workspace_id, occurred_at DESC);
CREATE INDEX IF NOT EXISTS model_calls_workspace_idx ON model_calls (workspace_id, occurred_at DESC);
CREATE INDEX IF NOT EXISTS targets_workspace_idx ON targets (workspace_id);
CREATE INDEX IF NOT EXISTS runs_campaign_idx ON runs (campaign_id);
