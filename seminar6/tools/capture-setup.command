#!/usr/bin/env bash
set -euo pipefail

project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
clear
printf 'Хост: %s\nВремя (Москва): ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ kubectl get nodes\n'
seminar6/tools/kube.sh kubectl get nodes
printf '\n$ kubectl get pods -l app=web\n'
seminar6/tools/kube.sh kubectl get pods -l app=web
sleep 1
seminar6/tools/capture-terminal.sh 00-cluster-and-web
