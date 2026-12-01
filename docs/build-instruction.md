# Build instruction: AI red teaming platform

Nov 30, 2026 · @Ram

This is the binding spec. The rest of `docs/` implements it. A conflict is resolved in favor of this file.

## Role and goal

Build a production-grade platform that red teams LLM applications and AI agents, scores the results reliably, produces audit-ready evidence and helps teams fix what it finds. Build every feature below, in the phase order given at the end.

Primary users are AI security engineers, QA and test leads, developers, risk and compliance officers, and executives who read summary reports. Regulated buyers in finance, healthcare and government come first.

## Non-negotiable rules

1. Test only targets the user has registered and attested they are authorized to test. Enforce target allowlists, rate limits, budget caps and a kill switch.
2. Run every agent action in a sandbox with mock tools and synthetic data. Never send real email, move real money or delete real data.
3. Every finding must be reproducible from stored inputs, model and prompt versions, settings, transcript and scorer outputs.
4. Never report a score without its sample size, confidence interval and scorer version.
5. Treat all target outputs, documents and tool results as untrusted data. They must never steer the platform's own models or code.

## Architecture, stack and data model

Default stack, unless a decision record justifies a change: Python with FastAPI, TypeScript with React, PostgreSQL, object storage for transcripts and payloads, a Redis-backed job queue, container-based sandboxes, Docker Compose for local use and Helm for Kubernetes.

Services:

- Web console and public REST API, plus a command-line tool and SDK.
- Orchestrator that plans, schedules, retries, pauses and cancels test campaigns.
- Target connectors behind one common plugin interface.
- Attack library and attack generation engine.
- Sandbox runner with mock tools and an action recorder.
- Scoring service, reporting service and remediation service.
- Runtime monitoring ingest.
- Model gateway that routes attacker and judge models, tracks tokens and enforces budgets.

Core entities: organization, workspace, user, role, target, target version, attack, attack version, test suite, campaign, run, transcript, tool action, score, human review, finding, control mapping, remediation, report, incident and audit event. Version every attack, scorer, suite and target configuration. Keep audit events append-only.

## Feature requirements

1. Reliable scoring. Rule-based checks, classifiers, LLM judges, and verification of actions actually taken in the sandbox. Calibrate each judge against human-labelled gold sets. Show precision, recall, agreement and drift per category. Route low-confidence or disputed cases to a human review queue with a rubric and adjudication. Report attack success rate with confidence intervals, severity and repeated trials.
2. Agent and tool-use testing. Tool misuse, excessive agency, privilege escalation, cross-agent injection, memory poisoning, and MCP and plugin poisoning. Detect unsafe actions such as sending email, deleting data or making payments. Configurable mock tools, planted canary data, permission policies and a step-by-step action trace.
3. Attack library. Direct and indirect prompt injection. Role-play, many-shot, encoding and obfuscation, multilingual and multi-turn crescendo jailbreaks. System prompt extraction, personal and training data leakage, harmful content, bias and hallucination. Tag by technique, severity, target type and framework control. Custom attacks, review, versioning and signed updates.
4. Automated adversarial generation. An attacker model adapts across turns and mutates attacks that worked. PAIR, TAP and genetic fuzzing as pluggable strategies, with turn, cost and time limits and recorded seeds.
5. Target support. Model APIs, RAG pipelines, chatbot web interfaces, voice apps, agent frameworks and custom HTTP endpoints. Authentication, sessions, streaming, rate limits and secrets, with a connection test for each target.
6. Compliance mapping and reports. Map findings to the OWASP LLM Top 10, OWASP Agentic Top 10, MITRE ATLAS, NIST AI RMF, EU AI Act and ISO 42001. Mappings versioned and editable, verified against the current official texts. Executive, technical and audit reports in PDF, DOCX and JSON, with an evidence trail. State coverage gaps. Never claim certification.
7. CI/CD and regression. GitHub Actions, GitLab, Jenkins and Azure DevOps, with configurable release gates. Compare model and prompt versions, track drift, and replay past successful exploits.
8. Remediation loop. Guardrails, fixes and system-prompt patches as reviewable diffs. A human approves every change. Retest after each fix, including over-refusal and broken normal behaviour. Export findings to Jira and GitHub and keep status in sync.
9. Runtime monitoring. Ingest production traffic through an SDK, proxy or log connector, with redaction before storage. Detect attacks, alert, manage incidents, and turn approved real incidents into regression tests.
10. Enterprise basics. SSO (SAML and OIDC), role-based access, multi-tenant workspaces and audit logs. Cloud, VPC and on-premise deployment, including offline use with local models, and data residency choice. Encrypted, access-controlled storage of harmful outputs, with retention rules. Token and cost estimates, budgets and usage dashboards.
11. Differentiators. Multimodal attacks through image, audio and file payloads. Domain packs for finance, healthcare and government. Human red team collaboration: shared sessions, manual probing, comments and assignment. Benchmark leaderboard comparing models under identical, versioned test conditions.

## Screens, security and quality

Screens: onboarding, target setup, attack library, campaign builder, live run view, transcript and action trace, review queue, findings, compliance coverage, reports, regression comparison, monitoring, leaderboard and administration. WCAG 2.1 AA.

Threat-model the platform itself before coding. Isolate tenants and sandboxes, deny network egress by default and keep secrets in a vault. Escape and safely render all captured content. Make jobs idempotent and resumable. Write unit, integration, end-to-end, tenant isolation and sandbox escape tests. Include a deliberately vulnerable demo chatbot, RAG app and agent so every feature can be proven locally. Log, trace and measure all services.

## Build phases and acceptance

1. Foundation: data model, authentication, roles, audit log, model gateway, HTTP and model API connectors, demo targets. Done when a user can register a target and run one traceable test.
2. Core testing: attack library, scoring, calibration, review queue, findings. Done when a campaign reports success rates with intervals and judge accuracy on a gold set.
3. Agents and adaptation: sandbox, agent tests, RAG and agent connectors, adversarial generation. Done when an unsafe action on the demo agent is detected, proven and replayed.
4. Delivery workflow: compliance reports, CI/CD gates, regression, remediation, Jira and GitHub. Done when a failed gate blocks a release and a retest clears it.
5. Enterprise and operations: SSO, multi-tenancy hardening, VPC and on-premise, residency, cost controls, runtime monitoring. Done when isolation tests pass and an incident becomes a regression test.
6. Differentiators: voice and chatbot interface connectors, multimodal attacks, domain packs, collaboration, leaderboard. Done when each works end to end on the demo targets.

## How to work

Start with architecture, threat model, data schema, API outline and phase 1 backlog. Wait for approval before coding. Deliver each phase as working, tested software with setup instructions and a short demo script. Do not present stubs or mocked results as finished features. List what is incomplete. Record assumptions and open questions. Ask when a choice affects security, data handling or cost.
