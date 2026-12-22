#!/usr/bin/env bash
set -euo pipefail
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
my_window_id=$(/usr/bin/osascript -e 'tell application "Terminal" to get id of front window')
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ vegeta attack -rate=2000/s -duration=2m -max-workers=500 -targets=seminar6/targets-direct.txt | tee results_memorypressure.bin | vegeta report -every=10s\n'
(
  sleep 80
  seminar6/tools/capture-terminal.sh 02-vegeta-memorypressure-live "$my_window_id"
) &
vegeta attack -rate=2000/s -duration=2m -max-workers=500 -targets=seminar6/targets-direct.txt \
  | tee seminar6/evidence/results_memorypressure.bin \
  | vegeta report -every=10s \
  | tee seminar6/evidence/command-output/02-vegeta-memorypressure-live-report.txt
printf '\n$ vegeta report results_memorypressure.bin\n'
vegeta report seminar6/evidence/results_memorypressure.bin \
  | tee seminar6/evidence/command-output/02-vegeta-memorypressure-final-report.txt
