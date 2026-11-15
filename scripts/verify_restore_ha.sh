#!/bin/sh
set -eu
if [ "$#" -ne 1 ] || [ ! -f "$1" ]; then
  echo "Использование: $0 backups/<имя>.dump" >&2
  exit 2
fi
archive="$1"
cd "$(dirname "$0")/.."
database="sim_restore_$(date -u +%Y%m%d%H%M%S)"
docker compose -f compose.ha.yaml exec -T pg-tools createdb "$database"
docker compose -f compose.ha.yaml exec -T pg-tools pg_restore --exit-on-error --dbname="$database" < "$archive"
count="$(docker compose -f compose.ha.yaml exec -T pg-tools psql -XAt -d "$database" -c 'SELECT count(*) FROM incidents')"
if [ "$count" -lt 2 ]; then
  echo "Восстановлено слишком мало тестовых инцидентов: $count" >&2
  exit 1
fi
docker compose -f compose.ha.yaml exec -T pg-tools psql -XAt -d "$database" -c 'SELECT id, title FROM incidents ORDER BY id LIMIT 3'
echo "PASS: восстановлена БД $database; incidents=$count"
