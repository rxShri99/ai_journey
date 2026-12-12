#!/usr/bin/env bash
# Starts the API on :8000 and the studio on :5173. Ctrl+C stops both.
set -euo pipefail
cd "$(dirname "$0")"
[ -d frontend/node_modules ] || (cd frontend && npm install)
(cd backend && uv run uvicorn vybe.main:app --port 8000) &
api=$!
trap 'kill $api 2>/dev/null' EXIT
cd frontend && npm run dev
