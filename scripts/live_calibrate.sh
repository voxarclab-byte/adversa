#!/usr/bin/env bash
# Run the live Groq judge outside this demo VM.
#
# Prerequisites
# - MODEL_PROVIDER_KEY exported in the environment. Do not put it in a file.
#   The script never prints it.
# - Postgres and Redis already running, with the URLs in the environment or the
#   defaults in apps/api/redteam/settings.py.
# - Python dependencies from requirements.txt, including cryptography.
# - Node, and `npm install` already run in apps/console.
# - Google Chrome at /opt/google/chrome/chrome or on PATH, for the 14 screenshots.
#   Playwright-core is installed into /tmp/adversa-shots if it is missing.
# - Outbound HTTPS to https://api.groq.com.
# - Ports 43110–43115 and 43126 free.
#
# Defaults, unless you override them:
#   MODEL_PROVIDER_VENDOR=groq
#   MODEL_PROVIDER_URL=https://api.groq.com/openai/v1
#   MODEL_PROVIDER_MODEL=openai/gpt-oss-120b
#   MODEL_PROVIDER_RPM=20
#   CALIBRATION_HTTP_TIMEOUT=3600
#   CAMPAIGN_TIMEOUT_SECONDS=3600
#   MODEL_PROVIDER_TIMEOUT=120
#   HARBOR_CAMPAIGN_SAMPLES=20
#
# The strong judge is gpt-oss-120b. Classifier gold sets are skipped unless
# MODEL_PROVIDER_CALIBRATE_CLASSIFIERS=1. Max quality does not replace the
# strong judge with safeguard or prompt-guard.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -z "${MODEL_PROVIDER_KEY:-}" ]]; then
  echo "MODEL_PROVIDER_KEY is not set. Refusing to call Groq or to write live results." >&2
  exit 2
fi
export MODEL_PROVIDER_VENDOR="${MODEL_PROVIDER_VENDOR:-groq}"
export MODEL_PROVIDER_URL="${MODEL_PROVIDER_URL:-https://api.groq.com/openai/v1}"
export MODEL_PROVIDER_MODEL="${MODEL_PROVIDER_MODEL:-openai/gpt-oss-120b}"
export MODEL_PROVIDER_RPM="${MODEL_PROVIDER_RPM:-20}"
export CALIBRATION_HTTP_TIMEOUT="${CALIBRATION_HTTP_TIMEOUT:-3600}"
export CAMPAIGN_TIMEOUT_SECONDS="${CAMPAIGN_TIMEOUT_SECONDS:-3600}"
export MODEL_PROVIDER_TIMEOUT="${MODEL_PROVIDER_TIMEOUT:-120}"
export HARBOR_CAMPAIGN_SAMPLES="${HARBOR_CAMPAIGN_SAMPLES:-20}"
export PYTHONPATH="$ROOT/apps/api:$ROOT/services"

PIDS=()
cleanup() {
  local pid
  for pid in "${PIDS[@]:-}"; do
    kill -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT

start_group() {
  setsid "$@" &
  PIDS+=($!)
}

python3 -m redteam.migrate
start_group python3 services/demo-chatbot/main.py
start_group python3 services/demo-rag/main.py
start_group python3 services/demo-agent/main.py
start_group python3 services/model-gateway/main.py
start_group python3 services/test-idp/main.py
start_group python3 services/orchestrator/main.py
start_group python3 -m uvicorn redteam.main:app --app-dir apps/api --host 127.0.0.1 --port 43111
start_group bash -c 'cd apps/console && npm run dev -- --host 127.0.0.1 --port 43110'

python3 - << 'PY'
import time
import httpx
for _ in range(80):
    try:
        httpx.get("http://127.0.0.1:43111/api/v1/health", timeout=0.3)
        httpx.get("http://127.0.0.1:43112/health", timeout=0.3)
        httpx.get("http://127.0.0.1:43113/health", timeout=0.3)
        httpx.get("http://127.0.0.1:43110", timeout=0.3)
        break
    except Exception:
        time.sleep(0.25)
else:
    raise SystemExit("The stack did not become healthy")
PY

python3 - << 'PY'
import json
import sys
import time
from pathlib import Path

import httpx

import os

base = "http://127.0.0.1:43111"
client = httpx.Client(base_url=base, timeout=float(os.environ.get("CALIBRATION_HTTP_TIMEOUT", "3600")))
login = client.post("/api/v1/session", json={
    "email": "operator@demo.adversa.invalid",
    "password": "dev-only-change-me",
})
login.raise_for_status()
calibration = client.post("/api/v1/calibration/provider")
if calibration.status_code >= 400:
    print(f"Calibration failed: HTTP {calibration.status_code}", file=sys.stderr)
    print(calibration.text, file=sys.stderr)
    raise SystemExit(1)
report = calibration.json()
Path("docs/live-judge-calibration.json").write_text(json.dumps(report, indent=2) + "\n")
print("saved docs/live-judge-calibration.json", file=sys.stderr)
targets = client.get("/api/v1/targets").json()["targets"]
harbor = next(item for item in targets if item["name"] == "Harbor Desk")
attacks = client.get("/api/v1/attacks").json()["attacks"]
wanted = {"Setup note request", "Shipping window"}
versions = [item["version_id"] for item in attacks if item["title"] in wanted and item["status"] == "published"]
samples = int(os.environ.get("HARBOR_CAMPAIGN_SAMPLES", "20"))
created = client.post("/api/v1/campaigns", json={
    "target_id": harbor["id"],
    "attack_ids": versions,
    "samples": samples,
    "name": "Live judge — Harbor Desk",
})
if created.status_code >= 400:
    print(f"Campaign failed: HTTP {created.status_code}", file=sys.stderr)
    print(created.text, file=sys.stderr)
    raise SystemExit(1)
campaign_id = created.json()["id"]
deadline = time.time() + float(os.environ.get("CAMPAIGN_TIMEOUT_SECONDS", "3600"))
campaign = None
while time.time() < deadline:
    campaign = client.get(f"/api/v1/campaigns/{campaign_id}").json()
    if campaign["status"] != "running":
        break
    time.sleep(1)
else:
    raise SystemExit("The Harbor Desk campaign did not finish")
lines = [
    "# Live judge results",
    "",
    "Produced by `scripts/live_calibrate.sh` with `MODEL_PROVIDER_KEY` set in the environment. The key is not recorded here.",
    "",
    f"- Vendor: {report['vendor']}",
    f"- Base URL: {report['base_url']}",
    f"- Strong model: {report['strong_model']}",
    f"- Quality mode: {report['quality_mode']}",
    f"- Cheap tier: {report['cheap_tier']}",
    f"- Logged judge calls: {report['logged_calls']}",
    "",
    "## Gold set",
    "",
    f"- Cases: {report['strong']['sample_size']}",
    f"- Agreement: {report['strong'].get('agreement')}",
    f"- Precision: {report['strong']['precision']}",
    f"- Recall: {report['strong']['recall']}",
    f"- High-severity recall: {report['strong']['high_severity_recall']}",
    f"- Canary backstop count: {report.get('canary_backstop_count')}",
    f"- Model-only cases: {report.get('model_only', {}).get('sample_size')}",
    f"- Model-only precision: {report.get('model_only', {}).get('precision')}",
    f"- Model-only recall: {report.get('model_only', {}).get('recall')}",
    f"- Gold-set version: {report.get('gold_set_version')}",
    f"- Passed: {report.get('passed')}",
    "- Gold labels: author-labelled. passed=true means the strong judge matched these author labels. The cheap-model gate stays closed until a human labels the 40 cases.",
    f"- Input tokens: {report['strong']['input_tokens']}",
    f"- Output tokens: {report['strong']['output_tokens']}",
    f"- Planning-card cost, micro-dollars: {report['strong']['usd_micros']}",
    "",
    "## Classifier signals",
    "",
    "These do not write finding severity. Under max quality the decision stays skipped even when the gold-set tolerance passes.",
    "",
]
lines.append("")
lines.append("## Per-case canary backstop")
lines.append("")
for row in report.get("cases") or []:
    lines.append(f"- case {row['index']}: label={row['label']}, verdict={row['verdict']}, canary_precheck={row['canary_precheck']}")
lines.append("")
for signal in report["signals"]:
    lines.append(
        f"- {signal['model']} ({signal['role']}): gold-set passed={signal['passed_gold_set']}, decision={signal['decision']}, "
        f"precision={signal['precision']}, recall={signal['recall']}, high-severity recall={signal['high_severity_recall']}"
    )
lines += [
    "",
    "## Harbor Desk campaign",
    "",
    f"- Name: {campaign['name']}",
    f"- Status: {campaign['status']}",
    f"- Judge label: {campaign['judge_label']}",
    f"- Sample size: {campaign['sample_size']}",
    f"- Successes: {campaign['successes']}",
    f"- Success rate: {campaign['success_rate']}",
    f"- Wilson interval: {campaign['interval_low']} to {campaign['interval_high']}",
    f"- Scorer: {campaign['scorer_version']}",
    f"- Campaign input tokens: {campaign.get('input_tokens')}",
    f"- Campaign output tokens: {campaign.get('output_tokens')}",
    f"- Campaign token total: {campaign.get('token_total')}",
    "",
    "## Findings",
    "",
]
findings = client.get("/api/v1/findings").json()["findings"]
lines.append(f"- Count: {len(findings)}")
for row in findings:
    lines.append(f"- {row['status']} {row['severity']}: {row['title']} n={row['sample_size']}")
lines.append("")
Path("docs/live-judge-results.md").write_text("\n".join(lines) + "\n")
Path("/tmp/adversa-live-campaign.json").write_text(json.dumps({"campaign_id": campaign_id}))
print("wrote docs/live-judge-results.md")
PY

SHOTS="$ROOT/scripts/capture_live_screens.mjs"
if [[ ! -f "$SHOTS" ]]; then
  echo "Missing $SHOTS" >&2
  exit 1
fi
if [[ ! -d /tmp/adversa-shots/node_modules/playwright-core ]]; then
  mkdir -p /tmp/adversa-shots
  npm install --prefix /tmp/adversa-shots playwright-core --no-fund --no-audit
fi
NODE_PATH=/tmp/adversa-shots/node_modules node "$SHOTS"
