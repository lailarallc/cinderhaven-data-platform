#!/usr/bin/env bash
# The runner's throwaway harness databases for seed-runs.yml: $1 of them, PostgreSQL 17 as production, tests/local_db.py's
# settings, a login made here and masked. Containers are started by hand, not as `services:`, whose logs GitHub prints.
set -euo pipefail
cd "$(dirname "$0")/.."
python tests/make_harness_env.py > /dev/null
set -a; . tests/harness.env; set +a
echo "::add-mask::$HARNESS_PG_PASSWORD"
ports=(55432 55434 55435 55436)
flags=$(python tests/local_db.py flags)
for i in $(seq 1 "$1"); do
  # shellcheck disable=SC2086
  docker run -d --name "harness-$i" -p "127.0.0.1:${ports[$((i-1))]}:5432" --shm-size=1g \
    -e POSTGRES_DB="$HARNESS_PG_DB" -e POSTGRES_USER="$HARNESS_PG_USER" -e POSTGRES_PASSWORD="$HARNESS_PG_PASSWORD" \
    -e POSTGRES_INITDB_ARGS="--encoding=UTF8 --locale=C --locale-provider=builtin --builtin-locale=C.UTF-8" \
    postgres:17-alpine postgres $flags > /dev/null
done
for i in $(seq 1 "$1"); do
  # TCP, not the socket: the image answers on its socket while it is still setting itself up
  timeout 90 bash -c "until docker exec harness-$i pg_isready -q -h 127.0.0.1 -U '$HARNESS_PG_USER' 2> /dev/null; do sleep 1; done" ||
    { docker logs --tail 20 "harness-$i"; exit 1; }  # the server never started: its database is empty, nothing to leak
done
echo "$1 database(s) ready"
