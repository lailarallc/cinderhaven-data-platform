#!/usr/bin/env bash
# The runner's throwaway harness databases for seed-runs.yml: $1 of them, native PostgreSQL 17 as production, made and
# started by tests/local_db.py as on this PC, with a login made here and masked. Not `services:`, whose logs GitHub prints.
set -euo pipefail
cd "$(dirname "$0")/.."
python tests/make_harness_env.py > /dev/null
set -a; . tests/harness.env; set +a
echo "::add-mask::$HARNESS_PG_PASSWORD"
sudo apt-get install -y -qq postgresql-common > /dev/null
# The package would otherwise make and start a server of its own.
echo "create_main_cluster = false" | sudo tee -a /etc/postgresql-common/createcluster.conf > /dev/null
sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh -y > /dev/null
sudo apt-get install -y -qq postgresql-17 > /dev/null
export CINDERHAVEN_PG_BIN=/usr/lib/postgresql/17/bin
echo "CINDERHAVEN_PG_BIN=$CINDERHAVEN_PG_BIN" >> "$GITHUB_ENV"
python tests/local_db.py start --lanes "$1"
