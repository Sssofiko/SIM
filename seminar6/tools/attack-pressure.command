#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s\nВремя (Москва): ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ vegeta attack -rate=2000/s -duration=2m -max-workers=500 -targets=seminar6/targets-direct.txt | tee results_before_pressure.bin | vegeta report -every=10s\n'

(
  sleep 65
  seminar6/tools/capture-terminal.sh 02-vegeta-under-memory-pressure
) &

vegeta attack -rate=2000/s -duration=2m -max-workers=500 -targets=seminar6/targets-direct.txt \
  | tee seminar6/evidence/results_before_pressure.bin \
  | vegeta report -every=10s \
  | tee seminar6/evidence/command-output/02-vegeta-pressure-live-report.txt

printf '\n$ vegeta report results_before_pressure.bin\n'
vegeta report seminar6/evidence/results_before_pressure.bin \
  | tee seminar6/evidence/command-output/02-vegeta-pressure-final-report.txt
