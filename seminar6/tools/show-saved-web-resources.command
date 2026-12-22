#!/usr/bin/env bash
set -euo pipefail
project_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$project_dir"
/usr/bin/osascript -e 'tell application "Terminal" to set number of rows of front window to 42' >/dev/null 2>&1 || true
clear
printf 'Хост: %s  Время: ' "$(hostname)"
TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
printf '\n$ sed -n '\''38,45p;62,68p'\'' seminar6/evidence/command-output/06-failed-web-replicaset.txt\n'
sed -n '38,45p;62,68p' seminar6/evidence/command-output/06-failed-web-replicaset.txt
printf '\n$ sed -n '\''35,42p;59,65p'\'' seminar6/evidence/command-output/07-recovered-web-deployment.txt\n'
sed -n '35,42p;59,65p' seminar6/evidence/command-output/07-recovered-web-deployment.txt
sleep 2
seminar6/tools/capture-terminal.sh 08-saved-web-resource-config
