#!/bin/zsh -f
set -e
cd "${0:A:h}/../../seminar7-stand"
clear
printf 'СЕМИНАР 7 — создаём 5xx через mTLS для срабатывания алерта\n\n'
printf '$ curl "http://localhost:8000/fail?mode=on"\n'
curl -sS 'http://localhost:8000/fail?mode=on'
printf '\n$ 120 запросов HTTPS с клиентским сертификатом, пауза 0.5 с\n'
count_500=0
count_other=0
for i in {1..120}; do
  http_status=$(curl -ksS --cert certs/client.crt --key certs/client.key -o /dev/null -w '%{http_code}' https://localhost:8443/)
  if [[ "$http_status" == 500 ]]; then
    (( count_500 += 1 ))
  else
    (( count_other += 1 ))
  fi
  sleep 0.5
done
printf 'HTTP 500: %s из 120; другие ответы: %s\n' "$count_500" "$count_other"
printf '\nПРОВЕРКА ЗАВЕРШЕНА\n'
