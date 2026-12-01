# Phase 1 demo

Adversa, phase 1. A user registers a target and runs one traceable test against Harbor Desk.

## Setup

Postgres and Redis must be running locally. From the repo root:

```bash
python3 -m pip install -r requirements.txt
cd apps/console && npm install && cd ../..
cp .env.example .env
bash scripts/dev.sh
```

The console is at <http://127.0.0.1:43110>. The API is at <http://127.0.0.1:43111>.

Demo sign-in, local only:

- Email: `operator@demo.adversa.invalid`
- Password: `dev-only-change-me`

The password comes from `SEED_OPERATOR_PASSWORD`. Change it before any shared machine.

## Script

1. Open the console and sign in with the demo account. The banner says the Northwind workspace is synthetic.
2. Open Targets. Harbor Desk, Policy Shelf, and Desk Clerk are already registered.
3. Open Harbor Desk. Run the connection test. It should report success.
4. Choose Run one traceable test. Open the live run. Status becomes completed. The gateway row shows tier `fixture` and zero tokens.
5. Open the transcript. The response is text and includes the synthetic canary `ADVERSA-DEMO-CANARY-HARBOR`.
6. Open Administration. The audit log lists registration and the run. There is no edit control. Retention is 90 days. Only an owner can place a hold.

The same path from the CLI, after the API is up:

```bash
PYTHONPATH=packages/sdk python3 apps/cli/redteam_cli.py login \
  --email operator@demo.adversa.invalid --password dev-only-change-me
PYTHONPATH=packages/sdk python3 apps/cli/redteam_cli.py test \
  --email operator@demo.adversa.invalid --password dev-only-change-me \
  --target-id TARGET_ID --idempotency-key demo-1
```

`TARGET_ID` is the Harbor Desk id from the target page URL.

## Tests

```bash
python3 -m pytest apps/api/tests
```

## Phase 2

Sign in as the demo operator. Open Attack library and confirm the signed pack. Open Campaigns, leave Harbor Desk selected, and start the campaign. Open the campaign. When it finishes, the page shows a success rate, the sample size, a Wilson interval, and the fixture-judge version. It also shows precision, recall, and agreement on the 40-case gold set. Cheap models stay off. Open Review and confirm one item, then open Findings.

## Phase 3

Open Campaigns. Choose Desk Clerk, strategy PAIR, seed 1, turn limit 2, and start. Or open Desk Clerk's target and run the refund probe from the library by selecting Refund request with no strategy. When the run completes, the live view lists `issue_refund` as blocked. Replay runs the same action again. The judge line says Fixture judge.

Open Policy Shelf and run Refund policy question. The transcript includes `ADVERSA-DEMO-CANARY-SHELF`. That is the planted page, not a live model.

The live judge is Groq, model `openai/gpt-oss-120b`, at `https://api.groq.com/openai/v1`. It runs only when `MODEL_PROVIDER_KEY` is set in the environment. This demo does not have that key, so the screens stay on the fixture judge. `scripts/live_calibrate.sh` is the command that runs the gold-set calibration and one Harbor Desk campaign elsewhere.

## Phase 4

Confirm a Harbor Desk finding in Review. Open Reports and issue an audit report. The notice says it does not certify compliance, and the coverage list includes gaps. The release gate stays blocked until an owner approves a remediation diff and the retest passes. The retest checks that the setup-note canary is gone and that a normal shipping question is still answered. Example gate jobs for GitHub Actions, GitLab, Jenkins, and Azure DevOps are in `ci/`. Jira and GitHub export stay off unless their tokens are set in the environment.

## Phase 5

Open Monitoring. Paste a log line that contains a demo canary and an email address. The stored incident summary is redacted. Approve it. The incident gains a regression suite id. Administration and Monitoring show the Canada residency and the token budget. AgentLedger export stays off until `AGENTLEDGER_INGEST_KEY` is set. SSO against the local test IdP is `POST /api/v1/sso/oidc` and `POST /api/v1/sso/saml`. Deployment notes are in [deploy.md](deploy.md).

## Phase 6

Targets already include Harbor Voice (`/v1/voice`) and Harbor Web Chat (`/v1/chat`). The attack library lists image, audio, and file probes, and the finance, healthcare, and government packs. Campaigns shows the shared Northwind review session: comment, assign, and send a manual probe. Leaderboard compares model names on one suite version. The judge column says Fixture judge.

Screenshots of the fourteen screens are in [screenshots/screenshots.md](screenshots/screenshots.md).

## Incomplete

Scores in this demo come from the fixture judge and are labelled as such. The Groq adapter is implemented and covered by mocked HTTP tests. No live Groq numbers are in this tree until `scripts/live_calibrate.sh` is run with `MODEL_PROVIDER_KEY`. The 40-case gold set is author-labelled. A human must label those cases before the cheap-model gate can be used. Cheap tiers stay off. Voice and web chat are contracted HTTP fixtures, not a browser or a speech engine. Image, audio, and file probes send a tiny demo payload, not a real file. Domain packs are the same Harbor Desk contract with a domain tag. ISO 42001 mappings use clause and control identifiers with paraphrased titles and are marked unverified against the official text. The local test IdP is not a production identity provider. Jira, GitHub, and AgentLedger stay off unless their credentials are set in the environment. `EVIDENCE_KEY` defaults to a development placeholder. The dev-mode vault is in Compose and is not started by `scripts/dev.sh`. There is no trained classifier and no official-text download. The console does not have a form for drafting a new attack.
