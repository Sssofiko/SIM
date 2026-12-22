#!/usr/bin/env bash
set -euo pipefail
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ python3 seminar6/tools/analyze-503.py seminar6/evidence/07-after-heavy.bin\n'
python3 seminar6/tools/analyze-503.py seminar6/evidence/07-after-heavy.bin \
  | tee seminar6/evidence/command-output/07-after-heavy-503-analysis.txt
sleep 2
seminar6/tools/capture-terminal.sh 07-heavy-fast-503
