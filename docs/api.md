# REST API

FastAPI. Base path `/api/v1`. JSON. Cookie session for the console. Bearer API token for the CLI and SDK. The phase is when the route becomes a real feature. Until then it returns `404` with a problem body that says the phase, so a shell is not described as finished.

## Conventions

- Errors are `application/problem+json` with `request_id` and, for a refusal, `reason` of `attestation`, `allowlist`, `budget`, `rate_limit`, `kill_switch`, or `scope`.
- Lists use `limit` and `cursor`.
- `POST /campaigns/{id}/runs` requires `Idempotency-Key`. The same key returns the same run. **[SECURITY]**
- Workspace comes from the session or the token, not from an unchecked body field. Another workspace's id is `404`. **[DATA]**
- Responses never include vault values, password hashes, or `AGENTLEDGER_INGEST_KEY`. **[SECURITY]**
- Captured bodies are returned as text fields, with a content type the console must not parse as HTML. **[SECURITY]**

## Phase 1

| Method | Path | Who | Behavior |
| --- | --- | --- | --- |
| `GET` | `/health` | public | Process up. No secrets |
| `POST` | `/session` | credentials | Password login. Hosted: limited per email and per IP |
| `POST` | `/onboarding` | public | Create a workspace and become its owner. Hosted: limited per IP and per day |
| `GET` | `/demo` | public | Whether the demo sandbox is on |
| `POST` | `/demo` | public | Private synthetic sandbox with a finished starter campaign. One-day session. Same limits as onboarding |
| `POST` | `/session/workspace` | user | Switch the session to another workspace the user belongs to |
| `POST` | `/members` | owner | Create an invite (email, role). Returns a one-time link. Creates no account and sets no password |
| `GET` | `/members/invites` | owner | Invites and their status |
| `POST` | `/invites/accept` | invited person | Signed in as the invited email, or a new person who sets their own password. Never adds an existing account without its own sign-in |
| `POST` | `/campaigns/starter` | owner, operator | Starter campaign against Harbor Desk |
| `GET` | `/reports/{id}?format=pdf\|docx\|json` | member | Download with a file name and content type |
| `DELETE` | `/session` | user | |
| `GET` | `/me` | user | User, workspace, roles |
| `POST` | `/workspaces` | first owner, during onboarding | |
| `GET` | `/audit-events` | owner, operator, reviewer | No update route |
| `POST` | `/targets` | owner, operator | Requires `attestation`. Writes target, version, vault ref, audit |
| `GET` | `/targets` | member | |
| `GET` | `/targets/{id}` | member | Viewer does not receive `secret_ref` |
| `POST` | `/targets/{id}/versions` | owner, operator | New immutable version |
| `POST` | `/targets/{id}/connection-test` | owner, operator | HTTP or model API. Model API goes through the gateway |
| `POST` | `/targets/{id}/tests` | owner, operator | The one traceable test. Creates suite version, campaign, run, job |
| `GET` | `/runs/{id}` | member | Status, target version, settings hash, transcript refs, token sums |
| `GET` | `/runs/{id}/transcript` | owner, operator, reviewer | Raw text. Viewer gets the redacted form |
| `PATCH` | `/workspaces/{id}` | owner | Kill switch, token budget, rate limit. Audited. **[COST]** |

Service routes, not on the public host:

| Method | Path | Caller |
| --- | --- | --- |
| `POST` | `/internal/runs/{id}/claim` | orchestrator. Re-checks attestation, allowlist, budget, kill switch |
| `POST` | `/internal/runs/{id}/transcript` | connector. Stores bytes and hash |
| `POST` | `/internal/model-calls` | gateway. Insert only |
| `GET` | `/internal/budgets/{campaign_id}` | gateway. Remaining tokens |

## Later phases

Phase 2: `/attacks`, `/attack-versions`, `/campaigns`, `/campaigns/{id}/runs`, `/scores`, `/review`, `/findings`. A score response without `sample_size`, `interval_low`, `interval_high`, and `scorer_version` is a defect.

Phase 3: `/runs/{id}/tool-actions`, sandbox job controls, generation strategy on the campaign (`pair`, `tap`, `genetic`), RAG and agent connector settings on target versions.

Phase 4: `/control-mappings`, `/reports`, `/remediations`, `/gates`. Gate failure is a `409` the CI plugin treats as a failed check. Report issue refuses findings that are not confirmed, and the body includes coverage gaps.

Phase 5: `/sso`, `/incidents`, `/monitoring/events`, `/exports/agentledger`, `/usage`. Ingest redacts before storage. AgentLedger `POST` is server-side only, to `AGENTLEDGER_INGEST_URL`, bearer key from the environment. **[SECURITY]** **[DATA]**

Phase 6: `/leaderboard`, collaboration comments and assignments, multimodal payload upload, domain-pack install.

There is no route that accepts an arbitrary URL to probe. The connector will call only a `target_versions.base_url`. **[SECURITY]**
