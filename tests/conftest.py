"""Shared fixtures for the harness (U3).

`db` is session-scoped: one connection to the harness's off-host instance per
run. It fails, never skips, when the instance is unconfigured or unreachable,
so a database test cannot pass vacuously. Tests that use it carry the `db`
marker, which CI's fast tier excludes.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

import harness
import pc_guard


def pytest_addoption(parser):
    parser.addoption(pc_guard.FLAG, metavar="REASON", help="run database tests on this PC, for the logged reason (CLAUDE.md)")


def pytest_collection_finish(session):
    """No database test starts off GitHub without a written reason (owner, 2026-12-24). Read after -m has deselected."""
    if not session.config.option.collectonly and any(i.get_closest_marker("db") for i in session.items):
        try:
            pc_guard.require("a database test", session.config.getoption(pc_guard.FLAG))
        except pc_guard.RunsOnGitHub as e:
            raise pytest.UsageError(str(e)) from None


@pytest.fixture(scope="session")
def db():
    import psycopg2

    try:
        vals = harness.harness_values()
        harness.guard(vals)
    except harness.HarnessError as e:
        pytest.fail(f"harness database not available: {e}", pytrace=False)
    try:
        conn = psycopg2.connect(harness.dsn(vals), connect_timeout=5)
    except psycopg2.OperationalError as e:
        pytest.fail(f"harness database at {vals['HARNESS_PG_HOST']}:{vals['HARNESS_PG_PORT']} unreachable "
                    f"(start it: python tests/local_db.py start): "
                    f"{str(e).splitlines()[0]}", pytrace=False)
    yield conn
    conn.close()


@pytest.fixture(autouse=True)
def _rollback_after_db_test(request):
    """`db` is one connection for the run: a statement that fails aborts its transaction, and every later test on it
    then fails on the aborted transaction, not on its own check. Each test that uses `db` ends rolled back, so one
    failure stays one failure. Committed work is untouched."""
    yield
    if "db" in request.fixturenames:
        request.getfixturevalue("db").rollback()


#: The generator's modules, by name.
SEEDERS = sorted(p.stem for p in (Path(__file__).resolve().parent.parent / "generation").glob("*.py"))


def _loaded_seeders() -> dict:
    return {n: sys.modules[n] for n in SEEDERS if n in sys.modules}


@pytest.fixture(autouse=True)
def _the_seeders_stay_one_copy():
    """A test that loads a seeder again and leaves its copy behind splits the generator in two for every later test: one patches a module the
    others no longer read (2026-12-24). It fails here, on the test that did it, whatever the order. `fresh` is the way to load one again."""
    was = _loaded_seeders()
    yield
    swapped = sorted(n for n, m in was.items() if sys.modules.get(n) is not m)
    assert not swapped, f"this test left another copy of {swapped} loaded: load it through the fixture `fresh`"


@pytest.fixture
def fresh():
    """fresh(*names): forgets those modules and imports the last again, for this test alone. Afterwards every module loaded before is back, and
    a seeder first loaded meanwhile is forgotten, since it holds the test's copy of seed_config."""
    was = dict(sys.modules)

    def load(*names):
        for n in names:
            sys.modules.pop(n, None)
        return importlib.import_module(names[-1])
    yield load
    for n in _loaded_seeders():
        if n not in was:
            del sys.modules[n]
    sys.modules.update(was)


ACCEPTANCE_DIR = Path(__file__).resolve().parent / "acceptance"
#: U11's split: the three worlds tests/seed_runs.py builds at each run seed (plan U7).
WORLDS = ("pre_injection", "pre_corruption", "final")


#: The acceptance tests proven to read no world (tests/classify_seed_dependence.py): marked seed_independent here.
SEED_INDEPENDENT = ACCEPTANCE_DIR / "seed_independent.json"


def _seed_independent() -> set[str]:
    import json
    if not SEED_INDEPENDENT.exists():
        return set()
    return set(json.loads(SEED_INDEPENDENT.read_text(encoding="utf-8"))["tests"])


def pytest_collection_modifyitems(config, items):
    """U7: every module under tests/acceptance/ carries the `acceptance` marker by directory, so a new suite cannot
    be left out of `make test-acceptance`. A `world` marker names one of U11's three worlds, or collection fails.
    A test on seed_independent.json carries `seed_independent`; a test not on it is seed-dependent by default."""
    independent = _seed_independent()
    for item in items:
        if ACCEPTANCE_DIR in Path(str(item.fspath)).resolve().parents:
            item.add_marker(pytest.mark.acceptance)
        if item.nodeid in independent:
            item.add_marker(pytest.mark.seed_independent)
        for m in item.iter_markers("world"):
            if len(m.args) != 1 or m.args[0] not in WORLDS:
                raise pytest.UsageError(f"{item.nodeid}: world marker {m.args!r}; it takes one of {WORLDS}")
