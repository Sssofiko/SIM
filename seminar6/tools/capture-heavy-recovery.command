#!/usr/bin/env bash
set -euo pipefail
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ kubectl get pods -l app=web\n'
seminar6/tools/kube.sh kubectl get pods -l app=web | tee seminar6/evidence/command-output/07-recovered-pods-after-test.txt
printf '\n$ kubectl get node sim-seminar6 -o jsonpath=...\n'
seminar6/tools/kube.sh kubectl get node sim-seminar6 -o jsonpath='{.metadata.name}{" Ready="}{.status.conditions[?(@.type=="Ready")].status}{" MemoryPressure="}{.status.conditions[?(@.type=="MemoryPressure")].status}{"\n"}' | tee seminar6/evidence/command-output/07-recovered-node-after-test.txt
printf '\n$ vegeta report seminar6/evidence/07-after-heavy.bin\n'
vegeta report seminar6/evidence/07-after-heavy.bin
sleep 2
seminar6/tools/capture-terminal.sh 07-heavy-recovery
