#!/usr/bin/env bash
set -u
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ kubectl get pods -l app=web --no-headers | awk '\''$3!="Running" || $4!="0"'\''\n'
seminar6/tools/kube.sh kubectl get pods -l app=web --no-headers | awk '$3!="Running" || $4!="0"'
printf '\n$ kubectl get pods -l app=web -o jsonpath=... (last termination)\n'
seminar6/tools/kube.sh kubectl get pods -l app=web -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[0].lastState.terminated.reason}{"\n"}{end}' | awk '$2!=""'
printf '\n$ kubectl get node sim-seminar6 -o jsonpath=...\n'
seminar6/tools/kube.sh kubectl get node sim-seminar6 -o jsonpath='{.metadata.name}{" Ready="}{.status.conditions[?(@.type=="Ready")].status}{" MemoryPressure="}{.status.conditions[?(@.type=="MemoryPressure")].status}{"\n"}'
printf '\n$ vegeta report seminar6/evidence/06-oom-collapse.bin\n'
vegeta report seminar6/evidence/06-oom-collapse.bin
sleep 2
seminar6/tools/capture-terminal.sh 06-oom-collapse-state
