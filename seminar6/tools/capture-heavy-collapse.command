#!/usr/bin/env bash
set -u
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ kubectl get pods -l app=web\n'
seminar6/tools/kube.sh kubectl get pods -l app=web
printf '\n$ kubectl get node sim-seminar6 -o jsonpath=...\n'
seminar6/tools/kube.sh kubectl get node sim-seminar6 -o jsonpath='{.metadata.name}{" Ready="}{.status.conditions[?(@.type=="Ready")].status}{" MemoryPressure="}{.status.conditions[?(@.type=="MemoryPressure")].status}{"\n"}'
printf '\n$ vegeta report seminar6/evidence/05-before-heavy.bin\n'
vegeta report seminar6/evidence/05-before-heavy.bin
sleep 2
seminar6/tools/capture-terminal.sh 05-heavy-collapse
