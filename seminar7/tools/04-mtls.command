#!/bin/zsh -f
set -e
cd "${0:A:h}/../../seminar7-stand"
clear
printf 'СЕМИНАР 7 — mTLS: отказ без сертификата и успех с ним\n\n'
printf '$ curl -ki https://localhost:8443/\n'
curl -ki https://localhost:8443/
printf '\n$ curl -ki --cert certs/client.crt --key certs/client.key https://localhost:8443/\n'
curl -ki --cert certs/client.crt --key certs/client.key https://localhost:8443/
printf '\nПРОВЕРКА ЗАВЕРШЕНА\n'
