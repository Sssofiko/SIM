#!/bin/zsh -f
set -e
cd "${0:A:h}/../../seminar7-stand"
clear
printf 'СЕМИНАР 7 — алерт принят Alertmanager\n\n'
printf '$ curl -s http://localhost:9093/api/v2/alerts | python3 -c ...\n'
curl -s http://localhost:9093/api/v2/alerts | python3 -c 'import json,sys; data=json.load(sys.stdin); [print(a["labels"]["alertname"], a["status"]["state"], ",".join(a["receivers"][0].values())) for a in data]'
printf '\n$ docker compose logs --tail=10 webhook\n'
docker compose logs --tail=10 webhook
printf '\nПРОВЕРКА ЗАВЕРШЕНА\n'
