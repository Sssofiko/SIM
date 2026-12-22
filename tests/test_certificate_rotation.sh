#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
old_certificate=$(ls -t infrastructure/security/certs/retired/server-*.crt | head -n 1)
new_certificate=infrastructure/security/certs/server.crt

if curl --silent --resolve localhost:8443:127.0.0.1 --cacert "$old_certificate" \
  -o /dev/null https://localhost:8443/api/health; then
  echo 'FAIL: старый сертификат всё ещё доверен'
  exit 1
fi

status=$(curl --silent --show-error --resolve localhost:8443:127.0.0.1 --cacert "$new_certificate" \
  -o /dev/null -w '%{http_code}' https://localhost:8443/api/health)
echo "Старый сертификат отклонён; новый: HTTP $status"
[[ "$status" == 200 ]]
echo 'PASS: сертификат заменён'
