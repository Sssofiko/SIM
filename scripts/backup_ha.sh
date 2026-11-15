#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p backups
chmod 700 backups
backup="backups/sim-$(date -u +%Y%m%dT%H%M%SZ).dump"
if [ -e "$backup" ]; then
  echo "Файл уже существует: $backup" >&2
  exit 1
fi
docker compose -f compose.ha.yaml exec -T pg-tools pg_dump --format=custom --no-owner --no-privileges > "$backup" || {
  rm -f "$backup"
  exit 1
}
chmod 600 "$backup"
echo "$backup"
