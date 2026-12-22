#!/usr/bin/env bash
set -euo pipefail
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ sed -n '\''58,63p;136,139p;155,158p'\'' seminar6/evidence/command-output/06-oom-collapse-monitor.txt\n'
sed -n '58,63p;136,139p;155,158p' seminar6/evidence/command-output/06-oom-collapse-monitor.txt
printf '\n$ vegeta report seminar6/evidence/06-oom-collapse.bin\n'
vegeta report seminar6/evidence/06-oom-collapse.bin
sleep 2
seminar6/tools/capture-terminal.sh 06-collapse-sequence-from-monitor
