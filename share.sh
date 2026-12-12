#!/usr/bin/env bash
# Puts the local VYBE backend behind a Cloudflare quick tunnel and points the Netlify site at it.
# The tunnel address changes every run, so this redeploys the site each time. Ctrl+C closes the tunnel.
#
# Anyone with the Netlify link can then start generations, which spend your fal and Firecrawl credits.
# Stop this script when you are done sharing.
set -euo pipefail
cd "$(dirname "$0")"
SITE="${NETLIFY_SITE:-03cd1214-c608-451e-99e4-b577fa0db681}"

curl -fsS -o /dev/null localhost:8000/api/config || { echo "Start the backend first (./dev.sh)."; exit 1; }

log=$(mktemp)
cloudflared tunnel --no-autoupdate --url http://localhost:8000 >"$log" 2>&1 &
tunnel=$!
trap 'kill $tunnel 2>/dev/null; rm -f "$log"' EXIT

url=""
for _ in $(seq 1 40); do
  url=$(grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' "$log" | head -1 || true)
  [ -n "$url" ] && break
  sleep 1
done
[ -n "$url" ] || { echo "Cloudflare did not give a tunnel address:"; tail -5 "$log"; exit 1; }
echo "Tunnel: $url"

for _ in $(seq 1 30); do
  grep -q 'Registered tunnel connection' "$log" && break
  sleep 1
done

(cd frontend && npm run build >/dev/null)
printf '/api/*   %s/api/:splat   200\n/files/* %s/files/:splat 200\n' "$url" "$url" > frontend/dist/_redirects
netlify deploy --prod --dir frontend/dist --no-build --site "$SITE" | grep -E 'Production URL|Deploy is live' || true

echo "The hosted builder now uses this machine's backend. Leave this running; Ctrl+C to stop sharing."
wait $tunnel
