# Hosting Adversa

This is the runbook for a hosted demo on Vercel. It uses one Postgres database and no Redis. Do not commit secrets. Do not deploy from this document; set the variables in Vercel and run the commands yourself.

The API, the model gateway, and the three demo targets run inside the one Python function. Their paths are:

- API: `/api/v1/...`
- Gateway: `/api/svc/gateway`
- Harbor Desk: `/api/svc/harbor`
- Policy Shelf: `/api/svc/policy`
- Desk Clerk: `/api/svc/clerk`

Leave `HARBOR_URL`, `POLICY_URL`, `CLERK_URL`, and `GATEWAY_URL` unset. Migrate stores those paths, and each request resolves them from the deployment URL (`VERCEL_URL`, or `ADVERSA_PUBLIC_URL` when you set a custom domain). Calls stay in-process, so the function does not call `127.0.0.1`.

## Postgres

Use a pooled connection string. Vercel cannot open an IPv6-only database host.

- Supabase: the session pooler, port `5432`, host `aws-0-<region>.pooler.supabase.com`. The direct `db.<ref>.supabase.co` host is IPv6-only. Transaction mode on port `6543` breaks psycopg prepared statements, so use session mode.
- Neon: the pooled host, the one whose name contains `-pooler`.

Adding Neon through the Vercel Marketplace is a dashboard step, or a logged-in `vercel integration add neon`. The connector in this repo cannot install it. The first install stops until someone opens the accept-terms URL Neon returns and accepts Neon's terms in a browser. That URL is in the integration error or the Neon console. The CLI cannot accept the terms.

Neon's integration writes `DATABASE_URL` as the owner role, and it also injects the owner credentials into Production: `POSTGRES_URL`, `POSTGRES_URL_NON_POOLING`, `POSTGRES_PRISMA_URL`, `POSTGRES_URL_NO_SSL`, `POSTGRES_USER`, `POSTGRES_HOST`, `POSTGRES_PASSWORD`, `POSTGRES_DATABASE`, `DATABASE_URL_UNPOOLED`, `PGPASSWORD`, `PGHOST`, `PGHOST_UNPOOLED`, `PGUSER`, and `PGDATABASE`. Copy `DATABASE_URL` to `MIGRATE_DATABASE_URL` on the machine that runs migrate. Keep `MIGRATE_DATABASE_URL` off Vercel. After migrate, remove those owner variables from Production and set `DATABASE_URL` to the pooled `redteam_app` URL. Replacing an existing `DATABASE_URL` uses `vercel env rm DATABASE_URL production --confirm-name`, then `vercel env add DATABASE_URL production`.

A host that cannot open Postgres TCP can run migrate through Neon's WebSocket endpoint, `wss://<endpoint-host>/v2`, the same host as the connection string. The Neon console SQL session uses that path. The Vercel function keeps the pooled `postgresql://` URL. It does not use the WebSocket URL.

`MIGRATE_DATABASE_URL` is the pooler with a role that can create tables and roles (Supabase `postgres`, or the Neon owner). Migrate creates `redteam_app` if it is missing and sets its password from `APP_ROLE_PASSWORD`. After that, `DATABASE_URL` on Vercel is only the pooled string for `redteam_app`.

## Environment

Set these on the Vercel project for Production. Do not paste them into git.

| Name | Value |
| --- | --- |
| `ADVERSA_ENV` | `production` |
| `ADVERSA_HOSTED` | `1` |
| `DATABASE_URL` | Pooled app-role URL from the section above |
| `MIGRATE_DATABASE_URL` | Pooled owner URL. Use it only on the migrate machine. Leave it off Vercel |
| `APP_ROLE_PASSWORD` | Password for `redteam_app`. Not `dev-only-change-me` |
| `EVIDENCE_KEY` | 32 random bytes, hex or a long secret. Not `dev-only-evidence-key`. Startup and migrate refuse the placeholder |
| `SEED_OPERATOR_PASSWORD` | Password for `operator@demo.adversa.invalid`. Required. Migrate and startup refuse an empty value and refuse `dev-only-change-me` |
| `SESSION_SECRET` | Long random string. Not the dev placeholder |
| `COOKIE_SECURE` | `true` |
| `ALLOWED_ORIGINS` | The console origin, for example `https://<project>.vercel.app` |
| `JOB_BACKEND` | `postgres` |
| `CRON_SECRET` | Long random string. Vercel sends it as `Authorization: Bearer` on the cron request |
| `OBJECT_STORE` | `supabase` or `vercel-blob` |
| `SUPABASE_URL` | Project URL, when `OBJECT_STORE=supabase` |
| `SUPABASE_SERVICE_ROLE_KEY` | Storage key, when `OBJECT_STORE=supabase`. Never in the client |
| `SUPABASE_STORAGE_BUCKET` | Optional. Defaults to `adversa-evidence` |
| `BLOB_READ_WRITE_TOKEN` | When `OBJECT_STORE=vercel-blob`. The store is private |
| `VERCEL_AUTOMATION_BYPASS_SECRET` | When Deployment Protection covers production |
| `MODEL_PROVIDER_VENDOR` | `groq` |
| `MODEL_PROVIDER_URL` | `https://api.groq.com/openai/v1` |
| `MODEL_PROVIDER_MODEL` | `openai/gpt-oss-120b` |
| `MODEL_PROVIDER_KEY` | The Groq key. The hosted judge does not run without it. The key stays in the environment and is never written into a request body |
| `MODEL_PROVIDER_MAX_TOKENS` | `1024` |

Do not set `REDIS_URL`. With `JOB_BACKEND=postgres`, or with `REDIS_URL` unset, the per-minute rate limit uses the `rate_buckets` table.

Limits for open sign-up and spending. All are optional. The defaults apply when the deployment is hosted.

| Name | Default | What it limits |
| --- | --- | --- |
| `DAILY_PROVIDER_TOKEN_CAP` | `2000000` | Provider tokens, all workspaces together, in any 24 hours. Once spent, no provider call is made until the window moves. **[COST]** |
| `SIGNUP_LIMIT_PER_IP_HOUR` | `5` | New workspaces and demo sandboxes from one IP address in an hour |
| `SIGNUP_LIMIT_PER_DAY` | `200` | New workspaces and demo sandboxes, whole site, per day |
| `SIGN_IN_IP_LIMIT` | `30` | Sign-in attempts from one IP address in 10 minutes, across all emails |
| `DEMO_SANDBOX` | on when hosted | `0` turns off the Try the demo button. `1` turns it on in a local run |

Each Try the demo click creates a synthetic sandbox workspace and runs a 16-sample starter campaign inline. With a provider key set, those 16 judge calls count toward `DAILY_PROVIDER_TOKEN_CAP`.

The site sends an enforced Content-Security-Policy for framing, base URI, form targets, and plugins, and a report-only policy for scripts and styles. Move the report-only policy to enforced after checking the Android app: Capacitor's Android bridge can inject an inline script, which `script-src 'self'` would block.

Optional: `SIGN_IN_LIMIT` (default 8), `HOSTED_CAMPAIGN_TOKEN_CAP` (default 50000), `HOSTED_DEMO_ORIGINS` (extra demo hosts, comma-separated), `DRAIN_BATCH` (default 20), `DRAIN_BUDGET_SECONDS` (default 45), `DRAIN_INLINE_SECONDS` (default 8).

## Deployment Protection

Standard Deployment Protection is the default. It protects Preview deployments. Production stays public, including `https://adversa-eight.vercel.app`. Leave production public.

The Python function is deployed in `iad1`.

The daily cron calls the production deployment. Vercel sends `Authorization: Bearer $CRON_SECRET` and, when `VERCEL_AUTOMATION_BYPASS_SECRET` is set, `x-vercel-protection-bypass`. That cron reaches `/api/v1/jobs/drain` on the protected production deployment.

The campaign chain posts to `VERCEL_PROJECT_PRODUCTION_URL`. With production left public, that call succeeds. If production is protected, create Protection Bypass for Automation and set `VERCEL_AUTOMATION_BYPASS_SECRET` to that secret. The chain sends it as `x-vercel-protection-bypass`.

## Object storage

`OBJECT_STORE=vercel-blob` uses a private Blob store. `BLOB_READ_WRITE_TOKEN` is the only credential. Objects are not public URLs. A read lists the pathname, then fetches the private blob URL with that token. `OBJECT_STORE=supabase` uses the private `adversa-evidence` bucket and the service role key, which stays off the client.

## Steps

1. Create the Postgres database. For Neon on Vercel, use the dashboard or `vercel integration add neon` while logged in. For Supabase storage, create a private bucket named `adversa-evidence`. For Vercel Blob, create a private store.
2. If Neon filled `DATABASE_URL` with the owner role, copy it to `MIGRATE_DATABASE_URL`. Set `APP_ROLE_PASSWORD`. From a machine that can reach the pooler:

   ```bash
   PYTHONPATH=apps/api:services ADVERSA_ENV=production python3 -m redteam.migrate
   ```

   Set every production variable in that shell first, including `EVIDENCE_KEY`, `SEED_OPERATOR_PASSWORD`, and `MODEL_PROVIDER_KEY`. Migrate creates the schema, the `redteam_app` role, the Northwind workspace, and the demo targets at `/api/svc/harbor`, `/api/svc/policy`, and `/api/svc/clerk`.
3. Import the repo in Vercel. Do not set a root directory that hides `api/index.py` or `vercel.json`.
4. Add the environment table above. `DATABASE_URL` is the pooled `redteam_app` URL.
5. Deploy. `GET /api/v1/health` returns `"product": "Adversa"`. `GET /api/svc/harbor/health`, `/api/svc/policy/health`, `/api/svc/clerk/health`, and `/api/svc/gateway/health` each return `"status": "ok"`.
6. Sign in as `operator@demo.adversa.invalid` with `SEED_OPERATOR_PASSWORD`, or create a new workspace from the sign-up form. Sign-up is open and needs no invite code. A new workspace is seeded with Harbor Desk, Policy Shelf, and Desk Clerk. Registering any other host is rejected.
7. Run a campaign. The request drains a batch immediately. If jobs remain, the function posts to `POST /api/v1/jobs/drain` on this deployment and the next invocation continues. A 20-sample campaign finishes across those invocations, within minutes, without a per-minute cron. The cron in `vercel.json` is daily (`0 5 * * *`), which is what Hobby allows, and it only retries work the chain did not finish.

Local Docker is unchanged: `JOB_BACKEND` stays `redis`, `OBJECT_STORE` stays `filesystem`, `ADVERSA_ENV` stays unset, and the demo processes keep their own ports.
