#!/usr/bin/env bash
set -euo pipefail
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ kubectl get pods -l demo=seminar6-failure\n'
seminar6/tools/kube.sh kubectl get pods -l demo=seminar6-failure
printf '\n$ kubectl get pod oom-demo -o jsonpath=...\n'
seminar6/tools/kube.sh kubectl get pod oom-demo -o jsonpath='{.status.containerStatuses[0].state.terminated.reason}{" (exit="}{.status.containerStatuses[0].state.terminated.exitCode}{")\n"}'
printf '\n$ kubectl get events --field-selector involvedObject.name=pending-demo\n'
seminar6/tools/kube.sh kubectl get events --field-selector involvedObject.name=pending-demo
printf '\n$ kubectl get node -o jsonpath=...\n'
seminar6/tools/kube.sh kubectl get node -o jsonpath='{range .items[*]}{.metadata.name}{" Ready="}{.status.conditions[?(@.type=="Ready")].status}{" MemoryPressure="}{.status.conditions[?(@.type=="MemoryPressure")].status}{"\n"}{end}'
printf '\n$ vegeta report seminar6/evidence/results_before_pressure.bin\n'
vegeta report seminar6/evidence/results_before_pressure.bin
sleep 2
seminar6/tools/capture-terminal.sh 02-broken-pods-and-vegeta
