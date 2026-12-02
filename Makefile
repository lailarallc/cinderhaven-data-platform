.PHONY: check-canonical harness-env harness-db seed survivability build rebuild test test-db test-acceptance test-seeds

check-canonical:
	python scripts/check_canonical.py

# ── Test harness (U3). Each target that connects runs scripts/prod_guard.py
# first, via tests/harness.py, against the harness instance. On a machine with
# no make, run the python line directly.

harness-env:
	python tests/make_harness_env.py

harness-db: harness-env
	docker compose --env-file tests/harness.env up -d harness-db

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

# Rebuilds through seed_all.py at run seeds 0..29 (U18's 30; about 2 hours).
# The determinism proof is `python tests/seed_runs.py --repeat 3`.
test-seeds:
	python tests/seed_runs.py --seeds 30
