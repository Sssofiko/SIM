#!/usr/bin/env bash
set -euo pipefail
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
my_window_id=$(/usr/bin/osascript -e 'tell application "Terminal" to get id of front window')
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ vegeta attack -rate=2000/s -duration=2m -max-workers=500 -targets=seminar6/targets-direct.txt | tee results_after.bin | vegeta report -every=10s\n'
(
  sleep 65
  seminar6/tools/capture-terminal.sh 04-vegeta-recovered-live "$my_window_id"
) &
vegeta attack -rate=2000/s -duration=2m -max-workers=500 -targets=seminar6/targets-direct.txt \
  | tee seminar6/evidence/results_after.bin \
  | vegeta report -every=10s \
  | tee seminar6/evidence/command-output/04-vegeta-after-live-report.txt
vegeta report seminar6/evidence/results_after.bin \
  | tee seminar6/evidence/command-output/04-vegeta-after-final-report.txt
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ kubectl get pods -l app=web\n'
seminar6/tools/kube.sh kubectl get pods -l app=web \
  | tee seminar6/evidence/command-output/04-web-pods-after.txt
printf '\n$ kubectl get node sim-seminar6 -o jsonpath=...\n'
seminar6/tools/kube.sh kubectl get node sim-seminar6 -o jsonpath='{.metadata.name}{" Ready="}{.status.conditions[?(@.type=="Ready")].status}{" MemoryPressure="}{.status.conditions[?(@.type=="MemoryPressure")].status}{"\n"}' \
  | tee seminar6/evidence/command-output/04-node-after.txt
printf '\n$ vegeta report seminar6/evidence/results_after.bin\n'
cat seminar6/evidence/command-output/04-vegeta-after-final-report.txt
sleep 2
seminar6/tools/capture-terminal.sh 04-recovered-pods-and-vegeta "$my_window_id"
