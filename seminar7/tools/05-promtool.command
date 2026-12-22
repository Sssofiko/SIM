#!/bin/zsh -f
set -e
cd "${0:A:h}/../../seminar7-stand"
clear
printf 'СЕМИНАР 7 — правило Prometheus и метрика 5xx\n\n'
printf '$ docker compose exec prometheus promtool check rules /etc/prometheus/rules.yml\n'
docker compose exec -T prometheus promtool check rules /etc/prometheus/rules.yml
printf '\n$ curl -s http://localhost:8000/metrics\n'
curl -s http://localhost:8000/metrics
printf '\nПРОВЕРКА ЗАВЕРШЕНА\n'
