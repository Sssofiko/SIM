#!/bin/zsh -f
set -e
cd "${0:A:h}/../../seminar7-stand"
clear
printf 'СЕМИНАР 7 — текущее состояние алерта HighErrorRate\n\n'
printf '$ curl -s http://localhost:9090/api/v1/alerts | python3 -c ...\n'
curl -s http://localhost:9090/api/v1/alerts | python3 -c 'import json,sys; data=json.load(sys.stdin); [print(a["labels"]["alertname"], a["state"], a["labels"]["severity"]) for a in data["data"]["alerts"]]'
printf '\n$ docker compose logs --tail=10 webhook\n'
docker compose logs --tail=10 webhook
printf '\nПРОВЕРКА ЗАВЕРШЕНА\n'
