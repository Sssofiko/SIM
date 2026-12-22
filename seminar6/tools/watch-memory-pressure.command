#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
my_window_id=$(/usr/bin/osascript -e 'tell application "Terminal" to get id of front window')
clear
printf 'Хост: %s\nВремя (Москва): ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ kubectl get nodes --watch -o custom-columns=NAME:.metadata.name,MEMORY_PRESSURE:.status.conditions[?(@.type=="MemoryPressure")].status\n'

(
  for (( attempt=0; attempt<100; attempt++ )); do
    pressure=$(seminar6/tools/kube.sh kubectl get node sim-seminar6 -o jsonpath='{.status.conditions[?(@.type=="MemoryPressure")].status}' 2>/dev/null || true)
    if [[ "$pressure" == True ]]; then
      sleep 1
      seminar6/tools/capture-terminal.sh 02-node-memory-pressure "$my_window_id"
      exit 0
    fi
    sleep 2
  done
) &

python3 - <<'PY' | tee seminar6/evidence/command-output/02-node-pressure-watch.txt
import subprocess
import sys

proc = subprocess.Popen(
    ["seminar6/tools/kube.sh", "kubectl", "get", "nodes", "--watch", "-o",
     'custom-columns=NAME:.metadata.name,MEMORY_PRESSURE:.status.conditions[?(@.type=="MemoryPressure")].status'],
    stdout=sys.stdout,
    stderr=sys.stderr,
)
try:
    proc.wait(timeout=200)
except subprocess.TimeoutExpired:
    proc.terminate()
    proc.wait(timeout=10)
PY
