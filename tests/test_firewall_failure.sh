#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
compose=(docker compose -f compose.yaml -f compose.firewall.yaml)
url="http://127.0.0.1:${SIM_HTTP_PORT:-8080}/api/health/db"

status() {
    curl --silent --show-error --output /dev/null --write-out '%{http_code}' "$url"
}

restore() {
    "${compose[@]}" exec -T firewall_api python /rules/apply.py api --once
}

before="$(status)"
[[ "$before" == "200" ]] || { echo "Expected healthy DB before deny, got $before" >&2; exit 1; }

trap restore EXIT
"${compose[@]}" exec -T firewall_api python /rules/apply.py api --block-db
blocked="$(status)"
[[ "$blocked" == "503" ]] || { echo "Expected application error 503, got $blocked" >&2; exit 1; }

restore
trap - EXIT
after="$(status)"
[[ "$after" == "200" ]] || { echo "Expected recovery 200, got $after" >&2; exit 1; }
echo "PASS: DB-health $before -> $blocked -> $after; API firewall restored"
