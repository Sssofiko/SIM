#!/bin/zsh -f
set -e
clear
printf 'СЕМИНАР 7 — окно for: 30s перед срабатыванием\n\n'
printf '$ curl -s http://localhost:9090/api/v1/alerts | python3 -c ...\n'
curl -s http://localhost:9090/api/v1/alerts | python3 -c 'import json,sys; data=json.load(sys.stdin); [print(a["labels"]["alertname"], a["state"], a["labels"]["severity"]) for a in data["data"]["alerts"]]'
printf '\nПРОВЕРКА ЗАВЕРШЕНА\n'
