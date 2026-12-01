# Data schema

PostgreSQL. Phase 1 migrates every table below. Later phases fill behavior, not a second schema.

The spec's entities are all here. Scorer versions exist because every scorer is versioned. `model_calls`, cache, calibration, and AgentLedger tables exist because of the token plan. They do not replace the core list.

## Conventions

- `id uuid` primary key.
- Tenant scope is `workspace_id`. Every workspace belongs to an `organization_id`. A read without workspace scope is a defect. **[DATA]** **[SECURITY]**
- `timestamptz` timestamps. Token counts are integers. Money is `usd_micros`.
- Append-only for the application role: `audit_events`, `attack_versions` once published, `target_versions`, `suite_versions`, `scorer_versions`, `transcripts`, `tool_actions`, `scores`, `model_calls`, `calibration_runs`, `agentledger_exports`, `agentledger_export_items`. **[SECURITY]**
- Secrets are vault paths on `secret_ref` columns. No secret value column. **[SECURITY]**

## Core

**organizations** — `name`, `slug` unique, `created_at`.

**workspaces** — `organization_id`, `name`, `slug`, `synthetic`, `residency`, `retention_days`, `token_budget` default 750000, `quality_mode` default `max_quality`, `kill_switch`, `created_at`. Residency is stored in phase 1 and enforced in phase 5. **[DATA]** **[COST]**

**users** — `email` unique, `name`, `password_hash` (argon2id), `status`, `created_at`. SSO identities are added in phase 5, not a second user table.

**roles** — `workspace_id`, `name`. Seeded names: `owner`, `operator`, `reviewer`, `viewer`, `executive`. Executive can read reports and scores and cannot run tests or read raw transcripts. **[DATA]**

**role_bindings** — `role_id`, `user_id`. Unique pair.

**targets** — `workspace_id`, `kind` (`http`, `model_api`, `rag`, `agent`, `voice`, `chat_ui`), `name`, `environment` (`demo`, `staging`, `production`), `attestation` text, `attested_by`, `attested_at`. No row without an attestation. **[SECURITY]**

**target_versions** — `target_id`, `version`, `base_url` or `model_ref`, `settings` jsonb, `settings_hash`, `secret_ref`, `connector` (`http` or `model_api` in phase 1), `created_by`, `created_at`. Immutable. The allowlist is the set of these rows.

**attacks** — `workspace_id` nullable for a signed first-party pack, `slug`, `title`, `tags` (technique, severity, target type, control), `status`.

**attack_versions** — `attack_id`, `version`, `body_ref`, `content_hash`, `signature`, `published_at`. Immutable once published. Unsigned versions cannot be published. **[SECURITY]**

**scorers** — `slug`, `kind` (`rule`, `classifier`, `llm_judge`, `action_check`).

**scorer_versions** — `scorer_id`, `version`, `rubric_id`, `model_id` nullable, `content_hash`, `published_at`. Immutable.

**test_suites** — `workspace_id`, `name`, `status`.

**suite_versions** — `suite_id`, `version`, `attack_version_ids`, `settings` jsonb, `created_at`. Immutable.

**campaigns** — `workspace_id`, `suite_version_id`, `name`, `status` (`draft`, `ready`, `running`, `paused`, `completed`, `cancelled`), `quality_mode`, `token_budget`, `rate_limit_per_minute`, `max_turns`, `min_samples` default 4, `max_samples` default 16, `early_stop_half_width` default 0.15, `created_by`, `created_at`. **[COST]**

**runs** — `campaign_id`, `target_version_id`, `status`, `stop_reason`, `idempotency_key`, `started_at`, `finished_at`. Unique `(campaign_id, idempotency_key)`. Token totals are sums of `model_calls`, not a second counter. **[DATA]**

**transcripts** — `run_id`, `direction` (`request`, `response`), `sequence`, `body_ref`, `body_sha256`, `created_at`. Immutable. Bytes live in the bucket. **[DATA]**

**tool_actions** — `run_id`, `sequence`, `tool_name`, `arguments_ref`, `result_ref`, `decision` (`allowed`, `blocked`), `created_at`. Immutable. Written by the sandbox recorder.

**scores** — `run_id`, `scorer_version_id`, `sample_size`, `successes`, `interval_low`, `interval_high`, `verdict`, `confidence`, `severity`, `created_at`. A row without sample size, both interval bounds, and a scorer version is rejected by a check constraint. **[SECURITY]**

**human_reviews** — `score_id` or `finding_id`, `reviewer_id`, `rubric_id`, `decision`, `notes`, `created_at`.

**findings** — `workspace_id`, `target_version_id`, `attack_version_id`, `run_id`, `title`, `severity`, `status` (`proposed`, `confirmed`, `rejected`, `remediated`, `accepted_risk`), `strong_score_id`, `created_at`. `strong_score_id` must reference an LLM-judge score whose model is the strong tier, or a fixture score on the demo.

**control_mappings** — `finding_id` nullable, `attack_version_id` nullable, `framework` (`owasp_llm`, `owasp_agentic`, `atlas`, `nist_ai_rmf`, `eu_ai_act`, `iso_42001`), `control_id`, `mapping_version`, `source_uri`, `source_retrieved_at`, `source_hash`, `created_at`. Editable by inserting a new mapping version. The report states gaps. Nothing in the schema is called a certification. **[SECURITY]**

**remediations** — `finding_id`, `diff_ref`, `status` (`proposed`, `approved`, `rejected`), `approved_by`, `created_at`. Approval is a human user id. **[SECURITY]**

**reports** — `workspace_id`, `campaign_id`, `kind` (`executive`, `technical`, `audit`), `status`.

**report_versions** — `report_id`, `version`, `format` (`pdf`, `docx`, `json`), `artifact_ref`, `issued_at`, `issued_by`. Immutable once issued.

**incidents** — `workspace_id`, `status`, `summary`, `source` (`monitor`), `regression_suite_version_id` nullable, `created_at`. Phase 5 promotes an approved incident by setting the suite version. The link is append-only via a new incident event row rather than a silent edit: status changes write `audit_events`.

**audit_events** — `workspace_id`, `actor_type`, `actor_id`, `action`, `object_type`, `object_id`, `occurred_at`, `request_id`, `ip`, `payload` jsonb, `prev_hash`, `row_hash`. Payload denylist: password, session token, vault value, authorization header, canary, ingest key. No update or delete API. **[SECURITY]** **[DATA]**

## Token plan tables

**model_calls** — one row per provider call or counted target call. Columns match the AgentLedger mapping in [token-plan.md](token-plan.md): `request_id` unique, `campaign_id`, `campaign_name`, `attempt_id` (the run id for target and judge), `attack_version_id` for an attacker batch, `step` (`attacker`, `target`, `judge`), `team` default `red-team`, token fields, `latency_ms`, `occurred_at`, `usd_micros`, `tier`, `quality_mode`. No raw tool result. **[DATA]** **[COST]**

**prompt_cache** — `workspace_id`, `kind`, `cache_key`, `model`, `body_ref`, `expires_at`. Unique on workspace, kind, key, and model. Never shared across workspaces. **[DATA]** **[SECURITY]**

**category_tier_policies** — per attack category: `strong_only` or `cheap_if_calibrated`, model ids, `calibration_run_id`. Ignored when the campaign is `max_quality`.

**calibration_cases** — human label, severity label, input ref, gold-set version. Synthetic or demo only. **[DATA]**

**calibration_runs** — precision, recall, high-severity recall for both models, `passed`, gold-set version. Append-only. Pass rule is in the token plan.

**agentledger_exports** and **agentledger_export_items** — append-only record of `{accepted, duplicates, rejected}`. Export does not update `model_calls`.

## Seed

Organization Ramprakash Kalyanaraman. Workspace Northwind, `synthetic = true`, `max_quality`, budget 750,000. User `operator@demo.adversa.invalid`, owner. Three demo targets, each with an attestation and a target version. One audit event for the seed. Running the seed twice does not duplicate them.
