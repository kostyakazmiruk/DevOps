#!/bin/sh
set -eu

cd "$(dirname "$0")"
service="${1:-db}"

docker compose exec -T "$service" sh -c \
    'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/init.sql
