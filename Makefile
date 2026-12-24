.PHONY: check-canonical harness-env harness-db seed survivability build rebuild test test-db test-acceptance test-seeds

check-canonical:
	python scripts/check_canonical.py

# ── Test harness (U3). Each target that connects runs scripts/prod_guard.py
# first, via tests/harness.py, against the harness instance. On a machine with
# no make, run the python line directly. Off GitHub, all but `test`, `check-canonical` and
# `harness-env` refuse to start without a logged reason (generation/pc_guard.py).

harness-env:
	python tests/make_harness_env.py

harness-db: harness-env
	python tests/local_db.py start

# generation/seed_all.py alone (plan U2): DDL, every generator, copack, costing,
# the full dbt build. CINDERHAVEN_RUN_SEED picks the world; 0 is today's.
seed:
	python tests/harness.py seed
	-$(MAKE) survivability

# After every seed (plan U7). Red by design until U11; the leading '-' above keeps
# a red check from failing the seed until then, and U11 removes it.
survivability:
	python -m pytest -m db tests/acceptance/test_survivability.py

build:
	python tests/harness.py build

rebuild:
	python tests/harness.py rebuild

test:
	python tests/harness.py test

test-db:
	python tests/harness.py test-db

# U7's pre-registered suites: every module under tests/acceptance/ carries the
# `acceptance` marker by directory (tests/conftest.py), and U4's truth-quarantine
# tests by module mark. Suites that read the world carry `db` as well, so CI's
# fast tier runs only the database-free ones (the suite contract among them).
# -rA reports each test's status, so a red suite is named, never summarized.
test-acceptance:
	python -m pytest -m acceptance -rA

# Seed 0 alone, here. Six and thirty seeds run on GitHub (owner, 2026-12-19):
#   gh workflow run seed-runs.yml --ref <branch> -f tier=mid|close
test-seeds:
	python tests/seed_runs.py --seeds 1
