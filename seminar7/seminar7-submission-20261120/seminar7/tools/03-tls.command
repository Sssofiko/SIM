#!/bin/zsh -f
set -e
cd "${0:A:h}/../../seminar7-stand"
clear
printf 'СЕМИНАР 7 — TLS и сертификат сервера\n\n'
printf '$ openssl x509 -in certs/app.crt -noout -subject -ext subjectAltName\n'
openssl x509 -in certs/app.crt -noout -subject -ext subjectAltName
printf '\n$ openssl s_client -connect localhost:8443 -servername app.local ... | openssl x509 -noout -subject -dates\n'
openssl s_client -connect localhost:8443 -servername app.local </dev/null 2>/dev/null | openssl x509 -noout -subject -dates
printf '\n$ curl -k https://localhost:8443/\n'
curl -k https://localhost:8443/
printf '\n$ curl https://localhost:8443/ (ожидаем отказ самоподписанному сертификату)\n'
curl https://localhost:8443/ || true
printf '\n$ curl --noproxy "*" --resolve app.local:8443:127.0.0.1 --cacert certs/app.crt https://app.local:8443/\n'
curl --noproxy '*' --resolve app.local:8443:127.0.0.1 --cacert certs/app.crt https://app.local:8443/
printf '\nПРОВЕРКА ЗАВЕРШЕНА\n'
