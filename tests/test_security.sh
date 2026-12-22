#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
compose=(docker compose -f compose.yaml -f compose.secure.yaml)
network=security-incident-manager-secure_secure_clients
certificate="$PWD/infrastructure/security/certs/server.crt"

client() {
  local address="$1"
  shift
  docker run --rm --network "$network" --ip "$address" -v "$certificate:/tmp/server.crt:ro" curlimages/curl:latest \
    --silent --show-error --cacert /tmp/server.crt --resolve localhost:8443:172.30.90.10 "$@"
}

case "${1:-}" in
  rbac)
    "${compose[@]}" exec -T api python - < tests/integration_rbac.py
    ;;
  tls-acl)
    source .env
    "${compose[@]}" exec -T redis redis-cli DEL waf:rate:172.30.90.1 >/dev/null
    url=https://localhost:8443
    tls=$(curl --silent --show-error --resolve localhost:8443:127.0.0.1 --cacert "$certificate" -o /dev/null -w '%{http_code}' "$url/api/health")
    guest=$(curl --silent --show-error --resolve localhost:8443:127.0.0.1 --cacert "$certificate" -o /dev/null -w '%{http_code}' "$url/api/incidents")
    admin=$(curl --silent --show-error --resolve localhost:8443:127.0.0.1 --cacert "$certificate" -u "$SIM_ADMIN_USER:$SIM_ADMIN_PASSWORD" -o /dev/null -w '%{http_code}' "$url/api/incidents")
    allowed=$(client 172.30.90.20 -o /dev/null -w '%{http_code}' "$url/api/health")
    blocked=$(client 172.30.90.21 -o /dev/null -w '%{http_code}' "$url/api/health")
    printf 'TLS health=%s, без входа=%s, admin=%s\nACL .20=%s, .21=%s\n' "$tls" "$guest" "$admin" "$allowed" "$blocked"
    [[ "$tls $guest $admin $allowed $blocked" == '200 401 200 200 403' ]]
    echo 'PASS: проверенный TLS, вход, разрешённый и запрещённый IP'
    ;;
  waf)
    "${compose[@]}" exec -T redis redis-cli DEL waf:rate:172.30.90.30 >/dev/null
    rate=$(docker run --rm --network "$network" --ip 172.30.90.30 -v "$certificate:/tmp/server.crt:ro" --entrypoint sh curlimages/curl:latest -c 'for i in $(seq 1 12); do curl --silent --cacert /tmp/server.crt --resolve localhost:8443:172.30.90.10 -o /dev/null -w "%{http_code} " https://localhost:8443/api/health; done')
    path=$(client 172.30.90.31 -o /dev/null -w '%{http_code}' https://localhost:8443/.env)
    sql=$(client 172.30.90.31 -o /dev/null -w '%{http_code}' 'https://localhost:8443/api/health?q=UNION%20SELECT%201')
    printf 'Лимит 10/60 c: %s\nСкрытый путь=%s, SQL-паттерн=%s\n' "$rate" "$path" "$sql"
    [[ "$rate" == '200 200 200 200 200 200 200 200 200 200 403 403 ' ]]
    [[ "$path $sql" == '403 403' ]]
    echo 'PASS: три правила WAF сработали'
    ;;
  *)
    echo 'Использование: bash tests/test_security.sh rbac|tls-acl|waf' >&2
    exit 2
    ;;
esac
