#!/usr/bin/env bash
set -euo pipefail

seconds=${1:-150}
if ! [[ "$seconds" =~ ^[0-9]+$ ]]; then
  echo "Duration must be an integer number of seconds" >&2
  exit 2
fi

project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
kube="$project_dir/seminar6/tools/kube.sh"
end=$(( $(date +%s) + seconds ))

while (( $(date +%s) < end )); do
  printf '\n===== %s =====\n' "$(TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z')"
  "$kube" kubectl get hpa web 2>&1 || true
  "$kube" kubectl get pods -l app=web -o wide 2>&1 || true
  "$kube" kubectl get nodes -o 'custom-columns=NAME:.metadata.name,READY:.status.conditions[?(@.type=="Ready")].status,MEMORY_PRESSURE:.status.conditions[?(@.type=="MemoryPressure")].status' 2>&1 || true
  sleep 10
done
