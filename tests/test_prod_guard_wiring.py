"""The prod guard sits in front of every write path to Postgres.

The seed scripts (generation/), seed_costing.py and the Dagster
`dbt build` all default to localhost:5432 -- a `fly proxy` tunnel to production
when one is open. These tests fake a flyctl listener and assert nothing connects.

Run: python -m pytest -q tests/
"""

import json
import os
import subprocess
import sys
import types
import pathlib

import pytest

ROOT = pathlib.Path(__file__).parent.parent
sys.path.insert(0, str(ROOT / "generation"))  # the seeders (U4 moved them out of scripts/)
sys.path.insert(0, str(ROOT / "orchestration"))

import prod_guard  # noqa: E402  (generation/prod_guard.py; the copies are byte-identical, tested below)
import psycopg2  # noqa: E402

GUARD_COPIES = ("scripts/prod_guard.py", "generation/prod_guard.py",
                "orchestration/cinderhaven_orchestration/prod_guard.py")


def test_the_vendored_prod_guard_copies_are_byte_identical():
    texts = {p: (ROOT / p).read_bytes().replace(b"\r\n", b"\n") for p in GUARD_COPIES}
    assert len(set(texts.values())) == 1, f"prod_guard copies differ: {sorted(texts)}"


def test_every_seeder_lives_in_generation_and_none_in_scripts():
    assert not list((ROOT / "scripts").glob("seed_*.py")), "a seeder is back in scripts/"
    # U4 moved ten; U2 added seed_copack.py, ported from production-demand-forecast;
    # U13 added seed_ladder.py, which the order seeders share, seed_marketplace.py (Amazon),
    # seed_small_accounts.py (the small-account channel), seed_disputes.py and seed_roster.py;
    # U10 added seed_own_site.py (the own site's orders) and seed_own_site_after.py (what follows them),
    # seed_season.py (A7.19), which the scan and order seeders share, seed_orders.py (the wholesale POs), seed_deductions.py (bucket 3)
    # seed_submissions.py (item submissions and what placements cost) and seed_po_revisions.py (a PO's dates, revisions and cancels),
    # and seed_plant_stockouts.py with seed_plant_calendar.py (A5.21's plant stockout weeks: the draw and the one calendar the
    # order seeders and costing share, and the step that settles it), and seed_payment_days.py (the day an account pays).
    # U11 added seed_error_injection.py (the frame every injected error is written through), seed_promo_calendar.py
    # (A7.18's promotions and the distributors' MCB windows), seed_corruption_pass.py (records damaged in transit),
    # seed_item_setup.py (the record of the sizes set up wrong at a partner, and the label charges they draw),
    # seed_over_ship.py (A5.13's over-shipped loads, off), seed_error_ledger.py (the last ledger
    # step: every error's fate, solved and written once), seed_assessment.py (what partners charge for loads that went wrong) and
    # seed_deduction_types.py (A11.11's deductions typed after they arrived);
    # slice 9 added seed_promo_response.py (what a promotion does to store sales, off) and seed_trade_claims.py (what each costs, and
    # the trade claims that should not have been made, off) and seed_over_settlement.py (what an order accrues in trade, and what is taken
    # over it, off).
    # slice 10 added seed_remittance_residual.py (the part of a payment's lines its advice gave no reason for, off).
    # slice 12 added seed_map_policy.py (the own site's advertised-price policy, off) and seed_price_inversion.py (disaster 2, off).
    # slice 11 added seed_case_pack.py (disaster 1, off); slice 11a added seed_listings.py (other sellers' listings on Amazon, the Buy Box and
    # the price monitor).
    # slice 13 added seed_lot_errors.py (the co-packer's mislabelled lots).
    # U10 added seed_plant_hold.py (what the co-packers' hold cuts, A10.07) and seed_consequences.py (what a missed target leads to, A10.02).
    # and U11 added seed_payment_carry.py (what does not fit on a payment).
    # U10 added seed_club_stock.py (a Costco club sells no more than has arrived).
    assert len(list((ROOT / "generation").glob("seed_*.py"))) == 47


@pytest.fixture
def fly_tunnel(monkeypatch):
    # Fake the port owner: the real lookup shells out to netstat and would see
    # whatever happens to be listening on this machine.
    monkeypatch.delenv("ALLOW_PROD_DB", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(prod_guard, "_listener", lambda port: "flyctl")
    monkeypatch.setattr(psycopg2, "connect", lambda *a, **kw: pytest.fail("connected"))


def test_seed_scripts_refuse_fly_tunnel_when_seed_config_loads(fly_tunnel, fresh):
    # All 8 seed scripts get DATABASE_URL from seed_config; importing it is the guard.
    with pytest.raises(prod_guard.ProdDatabaseError):
        fresh("seed_config")


def test_seed_all_refuses_fly_tunnel_before_connecting(fly_tunnel, fresh):
    with pytest.raises(prod_guard.ProdDatabaseError):
        fresh("seed_config", "seed_all")


def test_seed_costing_refuses_fly_tunnel_before_connecting(fly_tunnel, fresh):
    # Since U2 it imports seed_config (init_rng), whose import is the guard.
    with pytest.raises(prod_guard.ProdDatabaseError):
        fresh("seed_config", "seed_costing").main()


#: The order that failed on 2026-12-24: a refused reload, then a test that watches what the seeders loaded before it call.
AFTER_A_RELOAD = """import sys
import pytest
import prod_guard, seed_config, seed_shared

def test_reload(FIXTURES):
    monkeypatch.delenv("ALLOW_PROD_DB", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(prod_guard, "_listener", lambda port: "flyctl")
    with pytest.raises(prod_guard.ProdDatabaseError):
        RELOAD

def test_after():
    import seed_config as now
    assert now is seed_config and now.compute_defect_profile is seed_shared.compute_defect_profile
"""


@pytest.mark.parametrize("reload,ended", [('fresh("seed_config")', "2 passed"),      # and by hand, both tests say so
                                          ('sys.modules.pop("seed_config"); import seed_config', "1 failed, 1 passed, 1 error")])
def test_a_reload_leaves_every_later_test_the_copy_the_seeders_hold(tmp_path, reload, ended):
    (tmp_path / "test_order.py").write_text(AFTER_A_RELOAD.replace("RELOAD", reload).replace("FIXTURES", "monkeypatch, fresh" if "fresh" in reload else "monkeypatch"))
    (tmp_path / "pytest.ini").write_text("[pytest]\nmarkers =\n    db: a\n")
    paths = os.pathsep.join([str(ROOT / "tests"), str(ROOT / "generation")])
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "conftest", "-p", "no:cacheprovider", "test_order.py"], cwd=tmp_path,
                       env={**os.environ, "PYTHONPATH": paths, "DATABASE_URL": "host=localhost port=5999 dbname=w user=g password=x"},
                       capture_output=True, text=True, timeout=120)
    assert ended in r.stdout.splitlines()[-1]


def test_no_test_forgets_a_module_by_hand():
    # ci_seeds.py is the runner's own program: it rebuilds a world disaster 1 came back from, and no test runs after it (tests/test_ci_seeds.py
    # always replaces the call)
    by_hand = [p.name for p in sorted((ROOT / "tests").rglob("*.py")) if p.name not in ("conftest.py", "ci_seeds.py", pathlib.Path(__file__).name)
               and any(w in p.read_text(encoding="utf-8") for w in ("sys.modules.pop(", "del sys.modules[", "importlib.reload("))]
    assert by_hand == [], "load it through the fixture `fresh` (tests/conftest.py)"


def test_the_two_retired_write_paths_stay_deleted():
    # U2: the SQLite loader overwrote raw with the legacy catalogue; the second DTC
    # generator wrote the same SQLite. seed_all.py is the only generation path.
    for gone in ("scripts/ingest_sqlite_to_postgres.py", "scripts/generate_shopify_orders.py"):
        assert not (ROOT / gone).exists(), f"{gone} is back"


def test_the_local_restore_writes_no_raw_table_of_its_own():
    # U2 close list (owner, 2026-11-14): data/seeds/retailer_requirements.sql truncated
    # and refilled raw.retailer_requirements after the restore, in a schema seed_all no
    # longer builds. The dump is the world; init-db.sh runs no supplemental SQL.
    assert not (ROOT / "data" / "seeds").exists(), "data/seeds is back"
    init_db = (ROOT / "scripts" / "init-db.sh").read_text(encoding="utf-8")
    assert "/data/seeds" not in init_db and "TRUNCATE" not in init_db.upper()
    assert [line for line in init_db.splitlines() if "psql" in line and " -f " in line] == [
        'psql -U postgres -d cinderhaven -f "$DUMP_FILE"']


def _load_assets(monkeypatch, tmp_path, fresh):
    """Import assets.py with a one-model manifest and a faked dbt CLI: no dbt, no database."""
    dagster_dbt = pytest.importorskip("dagster_dbt")
    # assets.py runs `dbt parse` at import; hand it a one-model manifest instead
    # so the test needs neither dbt nor a database.
    manifest = {
        "metadata": {"dbt_schema_version": "https://schemas.getdbt.com/dbt/manifest/v12.json",
                     "project_name": "cinderhaven", "adapter_type": "postgres"},
        "nodes": {"model.cinderhaven.m": {
            "unique_id": "model.cinderhaven.m", "resource_type": "model", "name": "m",
            "package_name": "cinderhaven", "fqn": ["cinderhaven", "m"], "schema": "public",
            "database": "cinderhaven", "original_file_path": "models/m.sql",
            "config": {"materialized": "view", "meta": {}, "tags": []}, "meta": {}, "tags": [],
            "depends_on": {"nodes": []}, "description": "", "columns": {},
        }},
        "sources": {}, "exposures": {}, "metrics": {}, "semantic_models": {},
        "saved_queries": {}, "unit_tests": {}, "selectors": {}, "disabled": {},
        "child_map": {"model.cinderhaven.m": []}, "parent_map": {"model.cinderhaven.m": []},
        "group_map": {}, "groups": {},
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    monkeypatch.setattr(dagster_dbt.DbtCliResource, "cli",
                        lambda self, *a, **kw: types.SimpleNamespace(target_path=tmp_path))
    from cinderhaven_orchestration import project
    monkeypatch.setattr(project, "DBT_EXECUTABLE", sys.executable)  # resource checks the path exists
    # project.py points at ~/.dbt, a machine-local profile CI does not have (Dagster's
    # credential lives there, owner 2026-11-09); the resource only checks a profiles.yml is there.
    (tmp_path / "profiles.yml").write_text("cinderhaven: {}\n")
    monkeypatch.setattr(project, "DBT_PROFILES_DIR", tmp_path)
    return fresh("cinderhaven_orchestration.assets")


def test_dagster_dbt_build_refuses_fly_tunnel_before_running_dbt(fly_tunnel, monkeypatch, tmp_path, fresh):
    dagster = pytest.importorskip("dagster")
    from cinderhaven_orchestration import prod_guard as orch_guard

    monkeypatch.setattr(orch_guard, "_listener", lambda port: "flyctl")
    assets = _load_assets(monkeypatch, tmp_path, fresh)

    ran = []
    fake_dbt = types.SimpleNamespace(cli=lambda *a, **kw: ran.append(a) or pytest.fail("dbt ran"))
    context = dagster.build_asset_context()
    with pytest.raises(orch_guard.ProdDatabaseError):
        list(assets.cinderhaven_dbt_assets.op.compute_fn.decorated_fn(context, fake_dbt))
    assert ran == [], "dbt build ran despite the fly tunnel"


def test_dagster_checks_the_login_before_it_builds(monkeypatch, tmp_path, fresh):
    # Path 5 (plan U4): run-operation assert_scoped_login runs, and finishes,
    # before `dbt build` starts. A local, non-fly listener lets the guard pass.
    dagster = pytest.importorskip("dagster")
    from cinderhaven_orchestration import prod_guard as orch_guard
    monkeypatch.delenv("ALLOW_PROD_DB", raising=False)
    monkeypatch.setattr(orch_guard, "_listener", lambda port: "postgres")
    assets = _load_assets(monkeypatch, tmp_path, fresh)

    calls = []

    def cli(args, **kw):
        calls.append(args[0])
        return types.SimpleNamespace(wait=lambda: calls.append("waited"),
                                     stream=lambda: iter(()))
    context = dagster.build_asset_context()
    list(assets.cinderhaven_dbt_assets.op.compute_fn.decorated_fn(context, types.SimpleNamespace(cli=cli)))
    assert calls == ["run-operation", "waited", "build"], calls
