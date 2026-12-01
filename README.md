# Adversa

AI red teaming platform published by Ramprakash Kalyanaraman. The binding spec and the design package are in [docs/](docs/README.md).

The stack is Python with FastAPI, TypeScript with React, PostgreSQL, object storage, a Redis job queue, container sandboxes, Docker Compose, and Helm. Harbor Desk, Policy Shelf, and Desk Clerk are local demo targets. Harbor Desk also has a voice channel and a web-chat channel.

## Run phase 1

Postgres and Redis must be running. Then:

```bash
python3 -m pip install -r requirements.txt
cd apps/console && npm install && cd ../..
bash scripts/dev.sh
```

Open <http://127.0.0.1:43110>. The demo script is [docs/demo-phase-1.md](docs/demo-phase-1.md).

```bash
python3 -m pytest apps/api/tests
```

Compose still starts Postgres, Redis, MinIO, and a dev-mode vault for machines that use Docker. The application processes in this phase are started by `scripts/dev.sh`. Dev-mode vault is for developer machines only.

Do not put a real AgentLedger key, a provider key, or a client secret in a committed file. Leave `AGENTLEDGER_INGEST_KEY` unset. **[SECURITY]**

## Incomplete

The demo judge is a fixture and is labelled Fixture judge. A Groq judge (`openai/gpt-oss-120b`, OpenAI-compatible) is wired and tested with mocked HTTP only. No live Groq result is claimed here. Set `MODEL_PROVIDER_KEY` and run `scripts/live_calibrate.sh` on a machine that has the key. OpenAI and Anthropic remain optional adapters. Classifier signals stay off under max quality until they pass the gold-set rule. Cheap tiers stay off. Voice, web chat, and multimodal probes are contracted fixtures, not a browser, a speech engine, or real file payloads. Domain packs are Harbor Desk probes tagged finance, healthcare, or government. ISO 42001 rows use clause and control ids with paraphrased titles and are marked unverified against the official text. The local test identity provider is not production SSO. Jira, GitHub, and AgentLedger stay off without their environment credentials. `EVIDENCE_KEY` still defaults to a development placeholder. The dev-mode vault is Compose-only. There is no trained classifier and no form in the console for drafting a new attack. See [docs/demo-phase-1.md](docs/demo-phase-1.md).
