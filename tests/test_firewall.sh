#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
compose=(docker compose -f compose.yaml -f compose.firewall.yaml)

probe() {
    local source="$1" destination="$2" port="$3" expected="$4"
    "${compose[@]}" exec -T "firewall_${source}" python /rules/apply.py probe "$destination" "$port" "$expected"
}

probe frontend api 8000 allow
probe api postgres 5432 allow
probe api redis 6379 allow
probe api rabbitmq 5672 allow
probe worker postgres 5432 allow
probe worker rabbitmq 5672 allow

probe api rabbitmq 15672 deny
probe worker api 8000 deny

probe frontend postgres 5432 deny
probe worker redis 6379 deny

echo "PASS: 6 allow и 4 deny"
