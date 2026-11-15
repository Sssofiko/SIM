#!/bin/sh
set -eu

psql "$1" -v ON_ERROR_STOP=1 -v db="$SIM_DB_NAME" <<'SQL'
SELECT format('CREATE DATABASE %I', :'db')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'db') \gexec
SQL
