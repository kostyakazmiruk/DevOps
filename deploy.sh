#!/bin/sh
set -eu
export FAULT=0
case "${1:-}" in
    staging) export PORT1=8181 PORT2=8182 PROM_PORT=9190 project=sr7stage ;;
    prod|rollback|canary) export PORT1=8081 PORT2=8082 PROM_PORT=9090 project=sr7prod ;;
    *) echo 'Usage: ./deploy.sh staging|prod|canary|rollback' >&2; exit 2 ;;
esac
compose() { docker compose -p "$project" -f compose.release.yml "$@"; }
if [ "$1" = rollback ]; then
    compose stop v2
    compose up -d --wait v1
    exit
fi
for version in v1 v2; do
    test "$(docker image inspect "submissions:$version" --format '{{.Id}}')" = "$(cat artifacts/$version.local)"
done
if [ "$1" = canary ]; then export FAULT=1; fi
compose up -d --wait
for version in v1 v2; do
    test "$(docker inspect "$(compose ps -q "$version")" --format '{{.Image}}')" = "$(cat artifacts/$version.local)"
    echo "$project $version $(cat artifacts/$version.local)"
done
if [ "$1" = staging ]; then
    python -m pytest -q infra.py --hosts="docker://$(compose ps -q db)"
    python smoke.py
fi
