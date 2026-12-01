# Phase 1 backlog

Foundation, as specified. Done when a user can register a target and run one traceable test.

A traceable test means the run stores the input, the target version, the connector settings hash, the transcript, a gateway `model_calls` row, and audit events for attestation, registration, and the run. The same idempotency key returns that run instead of starting another.

The phase 1 actual cell in [token-plan.md](token-plan.md) is filled from reported agent usage, or set to `unmeasured`. Do not invent a figure. **[COST]**

## In scope

- Organizations, workspaces, users, roles, and the rest of the schema in [data-schema.md](data-schema.md), including empty tables for later phases.
- Password authentication, the five roles, and an append-only audit log. The application role cannot update or delete `audit_events` or `model_calls`.
- Model gateway process. It is the only service that can call a provider. With no provider key it records tier `fixture` and zero tokens, and it still refuses a call that would exceed the workspace budget. **[COST]** **[SECURITY]**
- HTTP connector and model-API connector behind one plugin interface. The model-API connector calls the gateway.
- Harbor Desk, Policy Shelf, and Desk Clerk on the internal sandbox network, registered in the Northwind workspace with attestations. The traceable test runs against Harbor Desk over HTTP and stores the real fixture response.
- Console screens that this phase completes: onboarding, target setup, live run, transcript, administration.
- CLI commands `register` and `test`, using the Python SDK, hitting the same API.
- Compose for the data plane, vault, and these services. Helm values list every service. The chart does not have to install a full cluster in this phase.
- Tests: tenant isolation, audit and model-call grants, allowlist refusal, idempotent run, and the end-to-end register-and-test path.

## Acceptance

1. A new user finishes onboarding, lands in a workspace, and has the owner role.
2. They attest, register Harbor Desk, and see a successful connection test.
3. They run one test. The live view and the transcript show the stored input and the fixture reply as text.
4. Administration shows the audit events for attest, register, and run, with no edit control.
5. A second workspace cannot read the run, including by guessed id. **[DATA]**
6. A request to a URL that is not the registered base URL is refused and audited. **[SECURITY]**
7. Repeating the run with the same idempotency key does not create a second transcript.
8. `AGENTLEDGER_INGEST_KEY` and provider keys are unset in the demo path. The gateway row exists with zero tokens. **[COST]**

## Incomplete after phase 1

Listed so they are not mistaken for finished features:

- Attack library, signed packs, and generation strategies.
- Scores, intervals, gold sets, review queue, and findings.
- Sandbox action trace, RAG connector, and agent connector. The demo RAG app and demo agent are running and registered. Their tests are phase 3.
- Reports, CI gates, remediation, Jira, and GitHub.
- SSO, residency enforcement, monitoring, and AgentLedger push.
- Voice, chatbot-UI connectors, multimodal attacks, domain packs, collaboration, and the leaderboard.

The routes for those screens exist only as accessible empty states that name the phase. They do not return fabricated scores or findings.
