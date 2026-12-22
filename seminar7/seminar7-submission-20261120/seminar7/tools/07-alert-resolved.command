#!/bin/zsh -f
set -e
cd "${0:A:h}/../../seminar7-stand"
clear
printf 'СЕМИНАР 7 — оповещение и восстановление\n\n'
printf '$ curl "http://localhost:8000/fail?mode=off"\n'
curl -sS 'http://localhost:8000/fail?mode=off'
printf '\n$ curl -s http://localhost:9090/api/v1/alerts\n'
curl -s http://localhost:9090/api/v1/alerts
printf '\n\n$ docker compose logs --tail=20 webhook\n'
docker compose logs --tail=20 webhook
printf '\n$ curl -s http://localhost:8000/metrics\n'
curl -s http://localhost:8000/metrics
printf '\nПРОВЕРКА ЗАВЕРШЕНА\n'
