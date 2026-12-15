#!/usr/bin/env bash
# Start the app on a throw-away empty workspace, run the browser E2E workflows, stop the app.
# Usage: tests/e2e/run_e2e.sh [screenshotDir=docs/screenshots] [port=8599]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
OUT="${1:-$ROOT/docs/screenshots}"; PORT="${2:-8599}"
WS="$(mktemp -d)"; PY="${PYTHON:-python3}"
cd "$ROOT"
REGTECH_WORKSPACE_DB="$WS/ws.db" REGTECH_EVIDENCE_DIR="$WS/evidence" PYTHONPATH=src:app \
  "$PY" -m streamlit run app/streamlit_app.py --server.port "$PORT" --server.headless true > "$WS/app.log" 2>&1 &
APP=$!
trap 'kill $APP 2>/dev/null || true; rm -rf "$WS"' EXIT
for _ in $(seq 1 60); do curl -fsS --noproxy '*' "http://127.0.0.1:$PORT/_stcore/health" >/dev/null 2>&1 && break; sleep 1; done
NODE_PATH="${NODE_PATH:-$(npm root -g)}" node tests/e2e/e2e.js "http://127.0.0.1:$PORT" "$OUT"
