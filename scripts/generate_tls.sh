#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
cert_dir=infrastructure/security/certs
mkdir -p "$cert_dir"
chmod 700 "$cert_dir"

if [[ -f "$cert_dir/server.crt" && "${1:-}" != "--rotate" ]]; then
  echo "Сертификат уже существует; для замены укажите --rotate"
  exit 0
fi

if [[ -f "$cert_dir/server.crt" ]]; then
  mkdir -p "$cert_dir/retired"
  stamp=$(date -u +%Y%m%dT%H%M%SZ)
  mv "$cert_dir/server.crt" "$cert_dir/retired/server-$stamp.crt"
  mv "$cert_dir/server.key" "$cert_dir/retired/server-$stamp.key"
fi

openssl req -x509 -newkey rsa:2048 -sha256 -nodes -days 30 \
  -keyout "$cert_dir/server.key" -out "$cert_dir/server.crt" \
  -subj '/CN=localhost' -addext 'subjectAltName=DNS:localhost,DNS:waf,IP:127.0.0.1' >/dev/null 2>&1
chmod 600 "$cert_dir/server.key"
openssl x509 -in "$cert_dir/server.crt" -noout -subject -dates -fingerprint -sha256
