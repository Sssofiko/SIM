#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s\nВремя (Москва): ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ vegeta attack -rate=2000/s -duration=2m -targets=seminar6/targets.txt | tee results_before.bin | vegeta report -every=10s\n'

(
  sleep 65
  seminar6/tools/capture-terminal.sh 02-vegeta-during-overload
) &

vegeta attack -rate=2000/s -duration=2m -targets=seminar6/targets.txt \
  | tee seminar6/evidence/results_before.bin \
  | vegeta report -every=10s \
  | tee seminar6/evidence/command-output/02-vegeta-before-live-report.txt

printf '\n$ vegeta report results_before.bin\n'
vegeta report seminar6/evidence/results_before.bin \
  | tee seminar6/evidence/command-output/02-vegeta-before-final-report.txt
