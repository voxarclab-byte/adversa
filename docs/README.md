# Adversa — design package

Design package for Adversa, the AI red teaming platform published by Ramprakash Kalyanaraman.

[build-instruction.md](build-instruction.md) is the binding spec. The other documents implement it. Token budgets, the max-quality rule, and the AgentLedger mapping stay where they fit that spec.

| Document | What it decides |
| --- | --- |
| [build-instruction.md](build-instruction.md) | Binding spec: stack, services, entities, 11 areas, 14 screens, 6 phases |
| [architecture.md](architecture.md) | How that spec is shaped into services, networks, and phases |
| [threat-model.md](threat-model.md) | Threats to this platform |
| [data-schema.md](data-schema.md) | Core entities, versions, append-only audit, token ledger |
| [api.md](api.md) | REST outline |
| [phase-1-backlog.md](phase-1-backlog.md) | Foundation, with the spec's acceptance line |
| [decisions.md](decisions.md) | Records, assumptions, open questions |
| [token-plan.md](token-plan.md) | Build and run budgets, estimated savings, AgentLedger ingest |
| [research-probes.md](research-probes.md) | Fabricated-evidence and hidden-rule probe packs, their checks, and mappings |
| [research-lab.md](research-lab.md) | Public Research lab page, catalog format, and how to add a batch |

Markers: **[SECURITY]**, **[DATA]**, **[COST]**.

## How to run the skeleton

```bash
cp .env.example .env
docker compose up -d
docker compose ps
```

That starts Postgres (`localhost:55432`), Redis (`localhost:56379`), MinIO (`localhost:59000`, console `localhost:59001`), and a dev vault (`localhost:58200`). Application images are on the `apps` profile and do not exist yet.

Phases 1 through 6 have code and tests in `apps/api/tests`. The Incomplete section of the root README lists what is still a fixture. How to run the demo is in [demo-phase-1.md](demo-phase-1.md). Hosting is in [hosting.md](hosting.md).
