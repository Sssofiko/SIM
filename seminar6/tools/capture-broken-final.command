#!/usr/bin/env bash
set -euo pipefail
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ kubectl get pods -l demo=seminar6-failure\n'
seminar6/tools/kube.sh kubectl get pods -l demo=seminar6-failure
printf '\n$ kubectl get pods -l demo=memory-pressure\n'
seminar6/tools/kube.sh kubectl get pods -l demo=memory-pressure
printf '\n$ kubectl get node sim-seminar6 -o jsonpath=...\n'
seminar6/tools/kube.sh kubectl get node sim-seminar6 -o jsonpath='{.metadata.name}{" Ready="}{.status.conditions[?(@.type=="Ready")].status}{" MemoryPressure="}{.status.conditions[?(@.type=="MemoryPressure")].status}{"\n"}'
printf '\n$ vegeta report seminar6/evidence/results_memorypressure.bin\n'
vegeta report seminar6/evidence/results_memorypressure.bin
sleep 2
seminar6/tools/capture-terminal.sh 02-broken-final
