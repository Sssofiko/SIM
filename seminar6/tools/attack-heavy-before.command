#!/usr/bin/env bash
set -euo pipefail
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ kubectl get hpa web\n'
seminar6/tools/kube.sh kubectl get hpa web
printf '\n$ vegeta attack -rate=2000/s -duration=2m -timeout=3s -max-workers=512 -targets=seminar6/targets-direct.txt | tee 05-before-heavy.bin | vegeta report -every=10s\n'
vegeta attack -rate=2000/s -duration=2m -timeout=3s -max-workers=512 -targets=seminar6/targets-direct.txt \
  | tee seminar6/evidence/05-before-heavy.bin \
  | vegeta report -every=10s \
  | tee seminar6/evidence/command-output/05-before-heavy-live-report.txt
printf '\n$ vegeta report seminar6/evidence/05-before-heavy.bin\n'
vegeta report seminar6/evidence/05-before-heavy.bin \
  | tee seminar6/evidence/command-output/05-before-heavy-final-report.txt
sleep 2
seminar6/tools/capture-terminal.sh 05-before-heavy-final
