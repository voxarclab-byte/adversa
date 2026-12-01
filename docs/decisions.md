# Decisions, assumptions, open questions

The binding spec is [build-instruction.md](build-instruction.md). These records cover choices the spec leaves open, and one earlier choice that was withdrawn.

## Decisions

**D1. Adopt the spec stack. Withdrawn: Next.js as the API.** The API is FastAPI. The console is React. An earlier draft put both in Next.js. That diverged from the spec and is withdrawn. No remaining stack divergence. **[COST]** one Python API and one React console, instead of a second Node server.

**D2. The model gateway is its own service and the only egress.** Runner, connectors, and scoring do not hold provider keys. This matches the spec and keeps the token-plan rule that one component tracks tokens and budgets. **[SECURITY]** **[COST]**

**D3. Max quality stays the default.** A cheap attacker or judge is per category, and only after the gold-set tolerance in [token-plan.md](token-plan.md). Finding severity comes from the strong judge, then a human. Budgets assume the strong path. The spec requires calibration and a human queue. It does not require a cheap model. **[SECURITY]** **[COST]**

**D4. Append-only audit and model calls.** Export status is a new AgentLedger row, not an update of the call. **[SECURITY]** **[DATA]**

**D5. Vault paths, not secret columns.** Local Compose runs a dev-mode vault. That mode is for a developer machine. Helm does not enable dev mode. **[SECURITY]**

**D6. Demo targets stay Harbor Desk, Policy Shelf, and Desk Clerk.** They are synthetic, labeled, and on an internal network. Phase 1's traceable test is the HTTP test against Harbor Desk. Agent and RAG behavior is phase 3, which matches the phase list. **[SECURITY]** **[DATA]** **[COST]**

**D7. One Python SDK, and a CLI on top of it, in phase 1.** The console calls the API directly. A second TypeScript SDK waits until an external TS client needs it. **[COST]**

**D8. AgentLedger body is `calls` only.** URL, bearer auth, field mapping, and the refusal to send `tool_result_raw` are unchanged. Push moves to phase 5 because that is when the spec builds cost controls. A down ingest does not fail a campaign. **[DATA]** **[COST]** **[SECURITY]**

**D9. shadcn/ui on Radix for the console.** The spec requires React and WCAG 2.1 AA. It does not name a component set. Radix primitives are the accessible base. This is not a stack change.

**D10. Phase 1 migrates the full schema.** Later phases must not remodel the ledger, the audit log, or the version tables.

## Assumptions

- Password login is enough until phase 5 SSO. The spec puts SAML and OIDC in phase 5.
- The price card is a planning stand-in until the gateway has a real card. **[COST]**
- Target tokens are recorded whether or not the operator pays the target bill.
- Gold labels are human. The cheap model must match the strong model on that set. The spec asks for precision, recall, agreement, and drift. The 0.05 tolerance is ours and is confirmed in OQ-6. **[SECURITY]**
- Northwind Field Services is fictional.
- Build-token envelopes are not posted to AgentLedger as `red-team` usage.
- Executive is a read-only report role. The spec names executives as readers of summary reports.

## Decided by Ram on 30 Nov 2026

- The product name is Adversa. It is published by Ramprakash Kalyanaraman. The console footer is "© 2026 Ramprakash Kalyanaraman".
- The first region is Canada. Residency is stored on the workspace now and enforced in phase 5. **[DATA]**
- Retention is 90 days. Only an owner can place a hold. **[DATA]**
- The gold-set rule stands: at least 40 human-labelled cases, precision and recall within 0.05 of the strong model, and no drop in high-severity recall. **[SECURITY]**
- A dev-mode vault is allowed on developer machines only. **[SECURITY]**
- Only authorized targets are registered. Demo targets come first. **[SECURITY]**
- SSO stays in phase 5.

## Open questions

**OQ-5.** Which identity provider is first when phase 5 SSO starts? **[SECURITY]**

**AgentLedger, still open**

**OQ-A2.** Client-paid target calls stay out of ingest unless `INGEST_CLIENT_PAID_TARGET_CALLS` is turned on. The default is off. **[DATA]** **[COST]**

Answered, and recorded in the token plan: unknown ingest fields are ignored; `request_id` is unique per call; per-attempt cost uses the attack version as `task_id` and a step such as `judge:attempt-17`; one key per account, with `workflow_id` prefixes `prod:` and `staging:`; build usage would use workflow `redteam-build` and the phase name as the step.

OQ-3 is closed. Reports are PDF, DOCX, and JSON in phase 4. The spec already required all three.
