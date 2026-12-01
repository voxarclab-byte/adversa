# Deployment

Canada is the default residency. New workspaces store `canada` until an owner chooses `eu` or `us`. The choice is recorded on the workspace. It does not by itself move bytes to another region.

## Modes

- **VPC.** Run Compose or Helm inside the customer's network. Egress stays closed except for the model gateway.
- **On-prem.** Same chart, with `vault.external` pointed at the customer's vault and the evidence bucket on their storage. Dev-mode vault is for developer machines only.
- **Offline.** Set `offline.enabled` to true and `offline.localModelUrl` to a model server on the same network. Leave `MODEL_PROVIDER_KEY` empty to keep the fixture judge. The default provider is Groq at `https://api.groq.com/openai/v1` with model `openai/gpt-oss-120b`. Set `MODEL_PROVIDER_VENDOR` to `openai` or `anthropic` to use those adapters instead.

Harmful outputs, including canaries in transcripts and monitoring events, are encrypted with AES-256-GCM before they are written. The key is `EVIDENCE_KEY`: 64 hex characters are used as the 32-byte key, and any other value is stretched with HKDF-SHA256. A new 96-bit nonce is used for each object. Older `enc:v1` files are rewritten on migrate. Viewers still receive redacted text. Retention is 90 days unless an owner has placed a hold. The default `EVIDENCE_KEY` is a development placeholder.

## AgentLedger

Export is off when `AGENTLEDGER_INGEST_KEY` is unset. When it is set, the API posts `{"calls":[...]}` to `AGENTLEDGER_INGEST_URL` (default `https://agentledger-app.vercel.app/api/ingest`) with `Authorization: Bearer`. Client-paid target calls stay out unless `INGEST_CLIENT_PAID_TARGET_CALLS` is turned on.

## SSO

SAML and OIDC are wired to a local test IdP at `http://127.0.0.1:43126` for development. Point `OIDC_TOKEN_URL` at a real token endpoint before any non-demo use. The test IdP is not a production identity provider.
