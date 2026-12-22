#!/usr/bin/env bash
set -euo pipefail
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ vegeta attack -rate=2000/s -duration=2m -timeout=3s -max-workers=512 -targets=seminar6/targets-direct.txt | tee 06-oom-collapse.bin | vegeta report -every=10s\n'
vegeta attack -rate=2000/s -duration=2m -timeout=3s -max-workers=512 -targets=seminar6/targets-direct.txt \
  | tee seminar6/evidence/06-oom-collapse.bin \
  | vegeta report -every=10s \
  | tee seminar6/evidence/command-output/06-oom-collapse-live-report.txt
printf '\n$ vegeta report seminar6/evidence/06-oom-collapse.bin\n'
vegeta report seminar6/evidence/06-oom-collapse.bin \
  | tee seminar6/evidence/command-output/06-oom-collapse-final-report.txt
sleep 2
seminar6/tools/capture-terminal.sh 06-oom-collapse-final
