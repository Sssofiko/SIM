#!/usr/bin/env bash
set -euo pipefail
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ vegeta encode -to=json results_after.bin | jq -r '\''select(.code==503) | "latency=\\(.latency/1000000)ms overloaded=\\(.headers["X-Envoy-Overloaded"][0])"'\'' | head -n 5\n'
vegeta encode -to=json seminar6/evidence/results_after.bin \
  | jq -r 'select(.code==503) | "latency=\(.latency/1000000)ms overloaded=\(.headers["X-Envoy-Overloaded"][0])"' \
  | head -n 5
printf '\n$ cat seminar6/evidence/command-output/04-503-latency-summary.txt\n'
cat seminar6/evidence/command-output/04-503-latency-summary.txt
printf '\n$ vegeta report seminar6/evidence/results_after.bin\n'
vegeta report seminar6/evidence/results_after.bin
sleep 2
seminar6/tools/capture-terminal.sh 04-fast-503-overflow
