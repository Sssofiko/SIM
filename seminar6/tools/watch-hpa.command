#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s\nВремя (Москва): ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ kubectl get hpa web --watch\n'

(
  for (( attempt=0; attempt<50; attempt++ )); do
    replicas=$(seminar6/tools/kube.sh kubectl get hpa web -o jsonpath='{.status.currentReplicas}' 2>/dev/null || true)
    if [[ "$replicas" =~ ^[0-9]+$ ]] && (( replicas > 2 )); then
      sleep 2
      seminar6/tools/capture-terminal.sh 01-hpa-rps-growth
      exit 0
    fi
    sleep 3
  done
  echo 'HPA did not grow within the observation window' >&2
) &

python3 - <<'PY' | tee seminar6/evidence/command-output/01-hpa-watch.txt
import subprocess
import sys

proc = subprocess.Popen(
    ["seminar6/tools/kube.sh", "kubectl", "get", "hpa", "web", "--watch"],
    stdout=sys.stdout,
    stderr=sys.stderr,
)
try:
    proc.wait(timeout=160)
except subprocess.TimeoutExpired:
    proc.terminate()
    proc.wait(timeout=10)
PY
