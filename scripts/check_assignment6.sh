#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

k=(kubectl --context=sim-project -n sim-project)
url=http://127.0.0.1:18080
mode=${1:-routes}
case "$mode" in
  routes|--load) ;;
  *) echo 'Использование: bash scripts/check_assignment6.sh [--load]' >&2; exit 2 ;;
esac

check_routes() {
  local expected="$1" pod seen samples i attempt
  for attempt in {1..15}; do
    samples=''
    for i in {1..6}; do
      pod=$(curl -fsS --max-time 3 -D - -o /dev/null "$url/api/health/db" |
        tr -d '\r' | awk 'tolower($1) == "x-api-instance:" {print $2}') || break
      [[ -n "$pod" ]] || break
      samples="$samples$pod "
    done
    seen=$(printf '%s' "$samples" | tr ' ' '\n' | sort -u | paste -sd ',' -)
    if [[ "$seen" == "$expected" && $(wc -w <<< "$samples") -eq 6 ]]; then
      printf 'Ответили через Nginx и HAProxy: %s\n' "$samples"
      return 0
    fi
    sleep 1
  done
  echo "Не удалось получить шесть ответов от ожидаемых подов: $expected" >&2
  return 1
}

"${k[@]}" get pods
check_routes sim-api-0,sim-api-1
[[ "$mode" == --load ]] || exit 0
command -v vegeta >/dev/null
[[ "$("${k[@]}" get sts/sim-api -o jsonpath='{.spec.replicas}')" == 2 ]] || {
  echo 'Для сравнения начните с двух подов API.' >&2; exit 1;
}
result_file=$(mktemp)
restore() {
  rm -f -- "$result_file"
  "${k[@]}" scale sts/sim-api --replicas=2 >/dev/null &&
    "${k[@]}" rollout status sts/sim-api --timeout=120s >/dev/null
}
trap restore EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
for replicas in 1 2; do
  "${k[@]}" scale sts/sim-api --replicas="$replicas"
  "${k[@]}" rollout status sts/sim-api --timeout=120s
  if [[ "$replicas" == 1 ]]; then
    check_routes sim-api-0
  else
    check_routes sim-api-0,sim-api-1
  fi
  printf 'Подов API: %s. Нагрузка: 50 запросов/с в течение 10 с\n' "$replicas"
  printf 'GET %s/api/incidents\n' "$url" |
    vegeta attack -rate=50/s -duration=10s -timeout=5s -output="$result_file"
  vegeta report "$result_file"
  vegeta report -type=json "$result_file" | python3 -c '
import json, sys
r = json.load(sys.stdin)
if r["requests"] != 500 or r["status_codes"] != {"200": 500}:
    raise SystemExit("FAIL: ожидалось 500 ответов HTTP 200")
print("PASS: 500 из 500 запросов вернули HTTP 200")
'
done
