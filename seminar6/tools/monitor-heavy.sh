#!/usr/bin/env bash
set -euo pipefail
duration=${1:-180}
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
end=$((SECONDS + duration))
while (( SECONDS < end )); do
  printf '\n===== '
  TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
  seminar6/tools/kube.sh kubectl get hpa web --request-timeout=5s 2>&1 || true
  seminar6/tools/kube.sh kubectl get pods -l app=web --no-headers --request-timeout=5s 2>&1 \
    | awk '{count[$3]++; if ($4 != "0") print "RESTART", $0} END {for (s in count) print "PODS", s, count[s]}' || true
  seminar6/tools/kube.sh kubectl get node sim-seminar6 -o jsonpath='{.metadata.name}{" Ready="}{.status.conditions[?(@.type=="Ready")].status}{" MemoryPressure="}{.status.conditions[?(@.type=="MemoryPressure")].status}{"\n"}' --request-timeout=5s 2>&1 || true
  sleep 5
done
