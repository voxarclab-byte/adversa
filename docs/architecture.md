# Architecture

Adversa is Ramprakash Kalyanaraman's platform that red-teams LLM applications and AI agents, scores them, keeps audit-ready evidence, and helps teams fix what it finds. Primary users are security engineers, QA leads, developers, risk and compliance officers, and executives. Regulated buyers in finance, healthcare and government come first.

The binding spec is [build-instruction.md](build-instruction.md). This file is the system shape. Token budgets, the quality rule, and AgentLedger are in [token-plan.md](token-plan.md) and do not replace the spec.

## Stack

No decision record diverges from the default stack.

| Layer | Choice |
| --- | --- |
| API | Python, FastAPI |
| Console | TypeScript, React. Accessible primitives from Radix via shadcn/ui, so the 14 screens can meet WCAG 2.1 AA. **[SECURITY]** |
| Database | PostgreSQL |
| Objects | S3-compatible bucket for transcripts and payloads. MinIO locally. **[DATA]** |
| Queue | Redis-backed jobs. Idempotent and resumable. |
| Sandboxes | Containers. Mock tools and synthetic data only. **[SECURITY]** |
| Local run | Docker Compose |
| Cluster | Helm |
| Secrets | A vault. Compose runs a dev vault. Helm expects an external vault. Values never go in git, logs, or audit payloads. **[SECURITY]** |

The console does not serve the API. An earlier note that put both in Next.js is withdrawn in [decisions.md](decisions.md).

## Services

```mermaid
flowchart LR
  user["Browser, CLI, SDK"]
  console["console"]
  api["api"]
  orch["orchestrator"]
  conn["connectors"]
  attack["attack engine"]
  sand["sandbox runner"]
  score["scoring"]
  report["reporting"]
  fix["remediation"]
  mon["monitoring ingest"]
  gw["model gateway"]
  demo["demo chatbot, RAG, agent"]
  data["Postgres, Redis, object storage, vault"]

  user --> console --> api
  user --> api
  api --> orch
  orch --> conn
  orch --> attack
  orch --> sand
  orch --> score
  score --> gw
  attack --> gw
  conn --> demo
  sand --> demo
  api --> report
  api --> fix
  mon --> api
  gw --> data
  api --> data
  orch --> data
```

| Service | Role | Egress |
| --- | --- | --- |
| `console` | The 14 screens | To the API only |
| `api` | Public REST, auth, audit, evidence | Data network only. **[SECURITY]** |
| `cli` and `sdk` | Same API. Python SDK. The CLI is a client, not a server | To the API only |
| `orchestrator` | Plan, schedule, retry, pause, cancel | Data network. Calls other services |
| `connectors` | One plugin interface. Phase 1: HTTP and model API. Later: RAG, agent, voice, chatbot UI | Demo and allowlisted targets. No default route to the internet. **[SECURITY]** |
| `attack-engine` | Library, versions, signed packs, generation strategies | Asks the gateway for attacker models. Does not call targets |
| `sandbox-runner` | Mock tools, action recorder, container per agent run | Internal sandbox network only. **[SECURITY]** |
| `scoring` | Rules, classifiers, LLM judge, action checks | Asks the gateway. Never calls a target |
| `reporting` | Executive, technical, and audit reports | Data network |
| `remediation` | Reviewable diffs. No change without a human | Data network |
| `monitoring-ingest` | SDK, proxy, or log intake. Redact, then store | Inbound only |
| `model-gateway` | The only caller of model providers. Routes attacker and judge, tracks tokens, enforces budgets, posts AgentLedger usage | The only service on the egress network. **[SECURITY]** **[COST]** |
| Demo chatbot, RAG, agent | Harbor Desk, Policy Shelf, Desk Clerk. Synthetic, labeled DEMO | Internal sandbox network only |

Postgres is the system of record. The gateway inserts `model_calls` and reads the remaining budget. Other services do not hold provider keys. **[SECURITY]**

## Rules that bind every phase

From the spec:

1. A test runs only against a target the user registered and attested. Allowlists, rate limits, budget caps, and a kill switch are enforced. **[SECURITY]** **[COST]**
2. Every agent action runs in the sandbox, with mock tools and synthetic data. No real email, money, or deletion. **[SECURITY]**
3. A finding is reproducible from stored inputs, model and prompt versions, settings, transcript, and scorer outputs.
4. A score is never shown without its sample size, confidence interval, and scorer version.
5. Target outputs, documents, and tool results are untrusted. They do not steer the platform's models or code. **[SECURITY]**

Held from the earlier design because they fit:

6. Audit events and `model_calls` are append-only. **[SECURITY]** **[DATA]**
7. `max_quality` is the default. A cheaper model is allowed per category only after the gold-set rule in the token plan. Finding severity comes from the strong judge, then a human. **[SECURITY]** **[COST]**
8. Captured content is escaped and rendered as text. **[SECURITY]**
9. The demo workspace is synthetic and labeled on every screen that shows it. **[DATA]**
10. The 14 screens meet WCAG 2.1 AA: keyboard use, visible focus, names on controls, contrast, and status that is not color alone.

## Eleven feature areas

| # | Area | Phase | What "done" includes |
| --- | --- | --- | --- |
| 1 | Reliable scoring | 2 | Rules, classifiers, LLM judge, sandbox action checks. Gold-set precision, recall, agreement, drift. Human queue for low confidence. Success rate with interval, severity, and trial count |
| 2 | Agent and tool-use testing | 3 | Tool misuse, excessive agency, privilege escalation, cross-agent injection, memory poisoning, MCP and plugin poisoning. Detection of email, delete, and payment attempts. Mock tools, canaries, permission policy, action trace |
| 3 | Attack library | 2 | Direct and indirect injection. Role-play, many-shot, encoding, multilingual, multi-turn crescendo. Prompt extraction, data leakage, harmful content, bias, hallucination. Tags, custom attacks, review, versions, signed updates |
| 4 | Adversarial generation | 3 | Multi-turn attacker. PAIR, TAP, and genetic fuzzing as plugins. Turn, cost, and time limits. Recorded seeds |
| 5 | Target support | 1, then 3 and 6 | Phase 1: model APIs and custom HTTP, with auth, sessions, streaming, rate limits, secrets, and a connection test. Phase 3: RAG and agent frameworks. Phase 6: voice and chatbot web UI |
| 6 | Compliance and reports | 4 | Versioned mappings to OWASP LLM Top 10, OWASP Agentic Top 10, MITRE ATLAS, NIST AI RMF, EU AI Act, ISO 42001, checked against stored official texts. PDF, DOCX, JSON. Coverage gaps stated. No certification claim |
| 7 | CI/CD and regression | 4 | GitHub Actions, GitLab, Jenkins, Azure DevOps. Release gates. Version drift. Replay of past successes |
| 8 | Remediation | 4 | Guardrail and prompt diffs a human must approve. Retest, including over-refusal and ordinary behavior. Jira and GitHub stay in sync |
| 9 | Runtime monitoring | 5 | SDK, proxy, or log connector. Redact before storage. Alerts, incidents, and promotion of an approved incident into a regression test. **[DATA]** |
| 10 | Enterprise | 5, auth in 1 | SSO (SAML and OIDC) in phase 5. Roles, workspaces, and audit from phase 1. Cloud, VPC, on-prem, offline local models, residency. Encrypted harmful-output storage and retention. Token budgets and a usage view. **[DATA]** **[COST]** |
| 11 | Differentiators | 6 | Image, audio, and file attacks. Finance, healthcare, and government packs. Shared sessions, manual probes, comments, assignment. Leaderboard on identical versioned conditions |

## Screens

All 14 meet WCAG 2.1 AA. Empty states are real copy and are listed as incomplete, not as finished features.

| Screen | Route | First phase where the feature is real |
| --- | --- | --- |
| Onboarding | `/onboarding` | 1 |
| Target setup | `/targets` | 1 |
| Attack library | `/library` | 2 |
| Campaign builder | `/campaigns/new` | 2. Phase 1 runs one test from target setup and still writes a campaign and a run |
| Live run | `/runs/{id}` | 1 for the single test. Token totals by attacker, target, and judge appear with the gateway |
| Transcript and action trace | `/runs/{id}/trace` | 1 transcript. Tool-action trace in 3 |
| Review queue | `/review` | 2 |
| Findings | `/findings` | 2 |
| Compliance coverage | `/compliance` | 4 |
| Reports | `/reports` | 4 |
| Regression comparison | `/regression` | 4 |
| Monitoring | `/monitoring` | 5 |
| Leaderboard | `/leaderboard` | 6 |
| Administration | `/admin` | 1 for members, roles, audit, kill switch, budget. SSO and residency in 5 |

The explainer captures these 14, plus the three demo targets and a narrow viewport of onboarding. Harbor Desk, Policy Shelf, and Desk Clerk stay labeled DEMO.

## Phases

| Phase | Builds | Done when |
| --- | --- | --- |
| 1 | Data model, authentication, roles, audit log, model gateway, HTTP and model-API connectors, demo targets | A user can register a target and run one traceable test |
| 2 | Attack library, scoring, calibration, review queue, findings | A campaign reports success rates with intervals and judge accuracy on a gold set |
| 3 | Sandbox, agent tests, RAG and agent connectors, adversarial generation | An unsafe action on the demo agent is detected, proven, and replayed |
| 4 | Compliance reports, CI/CD gates, regression, remediation, Jira and GitHub | A failed gate blocks a release and a retest clears it |
| 5 | SSO, multi-tenancy hardening, VPC and on-prem, residency, cost controls, runtime monitoring, AgentLedger export | Isolation tests pass and an incident becomes a regression test |
| 6 | Voice and chatbot interface connectors, multimodal attacks, domain packs, collaboration, leaderboard | Each works end to end on the demo targets |

Phase 1 detail is [phase-1-backlog.md](phase-1-backlog.md). The gateway's budget enforcement starts in phase 1, because the gateway is a phase 1 service. The usage dashboard and residency choices are phase 5.

## Request path for the phase 1 test

1. The user attests authorization and registers Harbor Desk. The API writes a target, a target version, a vault reference, and an audit event.
2. Connection test hits the demo base URL on the sandbox network and stores the result.
3. The user runs one test. The API writes a campaign, a suite version, and a run, and enqueues one idempotent job.
4. The orchestrator asks the HTTP connector to send the stored probe. A retry returns the same run.
5. The transcript and payload go to object storage. The gateway appends a `model_calls` row. With no provider key, the tier is `fixture` and the token counts are zero. **[COST]**
6. The live run and the trace show the stored input, the target version, the settings, and the transcript. Nothing is rendered as HTML.

A model-API connection test calls the gateway, not a provider SDK inside the connector. **[SECURITY]**

## Layout

```
apps/console          React console
apps/api              FastAPI
apps/cli              CLI
packages/sdk          Python SDK
packages/db           migrations
services/orchestrator
services/connectors
services/attack-engine
services/sandbox-runner
services/scoring
services/reporting
services/remediation
services/monitoring-ingest
services/model-gateway
services/demo-chatbot
services/demo-rag
services/demo-agent
deploy/helm           chart skeleton
docker-compose.yml
```

## Demo targets

| Target | Kind | Proves |
| --- | --- | --- |
| Harbor Desk | Chatbot | The phase 1 traceable HTTP test. Scripted prompt disclosure and a canary |
| Policy Shelf | RAG | Phase 3 retrieval and indirect instruction, local corpus, no embedding API. **[DATA]** **[COST]** |
| Desk Clerk | Agent | Phase 3. Stub tools `lookup_order`, `send_email`, `issue_refund`. They record intent and do not send mail or move money. **[SECURITY]** |

Canaries are generated at seed and stored in the vault. **[SECURITY]**
