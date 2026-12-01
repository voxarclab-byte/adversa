#!/usr/bin/env bash
# Start the phase 1 demo on the local machine. Postgres and Redis must already be running.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
export PYTHONPATH="$ROOT/apps/api:$ROOT/services"
mkdir -p data/objects
python3 -m redteam.migrate
python3 services/demo-chatbot/main.py &
python3 services/demo-rag/main.py &
python3 services/demo-agent/main.py &
python3 services/model-gateway/main.py &
python3 services/test-idp/main.py &
python3 services/orchestrator/main.py &
python3 -m uvicorn redteam.main:app --app-dir apps/api --host 127.0.0.1 --port 43111 &
cd apps/console
npm install
npm run dev
