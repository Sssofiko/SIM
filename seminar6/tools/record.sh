#!/usr/bin/env bash
set -euo pipefail

if (( $# < 2 )); then
  echo "Использование: record.sh файл команда [аргументы...]" >&2
  exit 2
fi

output=$1
shift
mkdir -p "$(dirname "$output")"
{
  printf 'Дата (Москва): '
  TZ=Europe/Moscow date '+%Y-%m-%d %H:%M:%S %Z'
  printf 'Хост: '
  hostname
  printf 'Команда:'
  printf ' %q' "$@"
  printf '\n\n'
  "$@" 2>&1
} | tee "$output"
