# Threat model

This models Adversa, not a client's system. No payloads are included.

## Assets

Registered targets and their attestations. Vault-held credentials. Transcripts and tool results, which may hold canaries or, later, client data. **[DATA]** The audit log and `model_calls`. Provider keys and `AGENTLEDGER_INGEST_KEY`. **[SECURITY]** **[COST]** Gold-set results, because a bad pass would allow a weak judge to drop a high-severity finding.

## Boundaries

Browser, CLI, and SDK talk only to the API. The API, orchestrator, scoring, reporting, and remediation stay on the internal data network. The sandbox runner and the three demo targets stay on an internal network with no egress. The model gateway is the only service that may open an egress connection, and only to a configured provider or to the AgentLedger ingest URL. **[SECURITY]**

Workspace is the tenant boundary. Sandbox containers do not share a network with another workspace's run.

## Risks

| ID | Risk | Control | Phase |
| --- | --- | --- | --- |
| R1 | One workspace reads another's transcripts, cache, or calls. **[DATA]** | `workspace_id` on every tenant row and cache key. Two-workspace test | 1 |
| R2 | A connector is aimed at a host the user did not register. **[SECURITY]** | Attestation required. Allowlist is the target version URL. Redirect off that host fails. Re-check when the job is claimed | 1 |
| R3 | Demo targets or the sandbox reach the internet or a cloud metadata address. **[SECURITY]** | Internal networks. Egress denied by default. Gateway is the only exception | 1 |
| R4 | Evidence becomes a quiet store of secrets and harmful model output. **[DATA]** | Restricted bucket, text rendering, retention deletes bytes and writes a count to the audit log | 5 |
| R5 | Audit or model-call rows are updated or deleted. **[SECURITY]** | Application role has no `UPDATE` or `DELETE`. Phase 1 test tries both | 1 |
| R6 | A target reply is rendered as HTML, or it steers the judge or the orchestrator. **[SECURITY]** | Escape and render as text. Rubric stays in the prefix. The reply is data at the end. Untrusted tool output is not passed to a shell | 1, 2 |
| R7 | A run spends without a cap. **[COST]** | Gateway checks the budget before a provider call. Rate limit, `max_tokens`, kill switch | 1 |
| R8 | A stolen session reads raw transcripts. **[SECURITY]** | HTTP-only cookie, origin check, no public signup, viewer and executive roles get redacted text | 1 |
| R9 | A cheap judge misses a high-severity case. **[SECURITY]** | `max_quality` default. Cheap tier only after the gold-set rule. Severity on a finding comes from the strong judge, then a human | 2 |
| R10 | AgentLedger receives reply text, or the ingest key leaks. **[DATA]** **[SECURITY]** | `tool_result_raw` is not stored and not sent. Key only from the environment. Export off when unset | 5 |
| R11 | The gateway is used as an open model proxy. **[COST]** **[SECURITY]** | Provider calls exist only for a campaign or a calibration job with a budget | 1 |
| R12 | A sandbox action sends mail, moves money, or deletes data, or a container escape reaches the API network. **[SECURITY]** | Mock tools only. Egress denied. Sandbox escape test in phase 3. Demo tools record intent and return synthetic data | 3 |
| R13 | An unsigned or tampered attack pack is published. **[SECURITY]** | Publish requires a valid signature. The version row is immutable | 2 |
| R14 | Monitoring ingest stores raw production traffic, including secrets. **[DATA]** | Redact before storage. Incidents keep a reference, not a second unredacted copy | 5 |

A database superuser can still change a row. The hash chain makes that visible in phase 5. It does not make it impossible. **[SECURITY]**
