#!/bin/zsh -f
set -e
cd "${0:A:h}/../../seminar7-stand"
curl -fsS 'http://localhost:8000/fail?mode=on'
count_500=0
for i in {1..100}; do
  http_status=$(curl -ksS --cert certs/client.crt --key certs/client.key -o /dev/null -w '%{http_code}' https://localhost:8443/)
  if [[ "$http_status" == 500 ]]; then
    (( count_500 += 1 ))
  fi
  sleep 0.5
done
printf 'Повторная проверка: HTTP 500 %s из 100\n' "$count_500"
curl -fsS 'http://localhost:8000/fail?mode=off'
