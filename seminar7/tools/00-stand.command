#!/bin/zsh -f
set -e
cd "${0:A:h}/../../seminar7-stand"
clear
printf 'СЕМИНАР 7 — пять контейнеров и работающий стенд\n\n'
printf '$ docker compose ps\n'
docker compose ps
printf '\n$ curl http://localhost:8000/\n'
curl -sS http://localhost:8000/
printf '\n$ curl -k --cert certs/client.crt --key certs/client.key https://localhost:8443/\n'
curl -ksS --cert certs/client.crt --key certs/client.key https://localhost:8443/
printf '\n$ curl -s http://localhost:9090/api/v1/rules | python3 -c ...\n'
curl -s http://localhost:9090/api/v1/rules | python3 -c 'import json,sys; data=json.load(sys.stdin); [print(r["name"], r["health"], r["state"]) for g in data["data"]["groups"] for r in g["rules"]]'
printf '\nПРОВЕРКА ЗАВЕРШЕНА\n'
