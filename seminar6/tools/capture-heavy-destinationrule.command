#!/usr/bin/env bash
set -euo pipefail
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
/usr/bin/osascript -e 'tell application "Terminal" to set number of rows of front window to 42' >/dev/null 2>&1 || true
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ kubectl get destinationrule web -o yaml\n'
seminar6/tools/kube.sh kubectl get destinationrule web -o yaml
sleep 2
seminar6/tools/capture-terminal.sh 07-heavy-destinationrule
