"""The prod guard sits in front of every write path to Postgres.

The seed scripts (generation/), seed_costing.py and the Dagster
`dbt build` all default to localhost:5432 -- a `fly proxy` tunnel to production
when one is open. These tests fake a flyctl listener and assert nothing connects.

Run: python -m pytest -q tests/
"""

import importlib
import json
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
    # over it, off); slice 12 added seed_map_policy.py (the own site's advertised-price policy)
    # and seed_price_inversion.py (disaster 2, off); slice 11 added seed_case_pack.py (disaster 1, off);
    # slice 11a added seed_listings.py (other sellers' listings on Amazon, the Buy Box and the price monitor).
    assert len(list((ROOT / "generation").glob("seed_*.py"))) == 41


@pytest.fixture
def fly_tunnel(monkeypatch):
    # Fake the port owner: the real lookup shells out to netstat and would see
    # whatever happens to be listening on this machine.
    monkeypatch.delenv("ALLOW_PROD_DB", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr(prod_guard, "_listener", lambda port: "flyctl")
    monkeypatch.setattr(psycopg2, "connect", lambda *a, **kw: pytest.fail("connected"))


def _fresh_import(name):
    sys.modules.pop(name, None)
    return importlib.import_module(name)


def test_seed_scripts_refuse_fly_tunnel_when_seed_config_loads(fly_tunnel):
    # All 8 seed scripts get DATABASE_URL from seed_config; importing it is the guard.
    with pytest.raises(prod_guard.ProdDatabaseError):
        _fresh_import("seed_config")


def test_seed_all_refuses_fly_tunnel_before_connecting(fly_tunnel):
    sys.modules.pop("seed_config", None)
    with pytest.raises(prod_guard.ProdDatabaseError):
        _fresh_import("seed_all")


def test_seed_costing_refuses_fly_tunnel_before_connecting(fly_tunnel):
    # Since U2 it imports seed_config (init_rng), whose import is the guard.
    sys.modules.pop("seed_config", None)
    with pytest.raises(prod_guard.ProdDatabaseError):
        _fresh_import("seed_costing").main()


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


def _load_assets(monkeypatch, tmp_path):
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
    assets = _fresh_import("cinderhaven_orchestration.assets")
    return assets


def test_dagster_dbt_build_refuses_fly_tunnel_before_running_dbt(fly_tunnel, monkeypatch, tmp_path):
    dagster = pytest.importorskip("dagster")
    from cinderhaven_orchestration import prod_guard as orch_guard

    monkeypatch.setattr(orch_guard, "_listener", lambda port: "flyctl")
    assets = _load_assets(monkeypatch, tmp_path)

    ran = []
    fake_dbt = types.SimpleNamespace(cli=lambda *a, **kw: ran.append(a) or pytest.fail("dbt ran"))
    context = dagster.build_asset_context()
    with pytest.raises(orch_guard.ProdDatabaseError):
        list(assets.cinderhaven_dbt_assets.op.compute_fn.decorated_fn(context, fake_dbt))
    assert ran == [], "dbt build ran despite the fly tunnel"


def test_dagster_checks_the_login_before_it_builds(monkeypatch, tmp_path):
    # Path 5 (plan U4): run-operation assert_scoped_login runs, and finishes,
    # before `dbt build` starts. A local, non-fly listener lets the guard pass.
    dagster = pytest.importorskip("dagster")
    from cinderhaven_orchestration import prod_guard as orch_guard
    monkeypatch.delenv("ALLOW_PROD_DB", raising=False)
    monkeypatch.setattr(orch_guard, "_listener", lambda port: "postgres")
    assets = _load_assets(monkeypatch, tmp_path)

    calls = []

    def cli(args, **kw):
        calls.append(args[0])
        return types.SimpleNamespace(wait=lambda: calls.append("waited"),
                                     stream=lambda: iter(()))
    context = dagster.build_asset_context()
    list(assets.cinderhaven_dbt_assets.op.compute_fn.decorated_fn(context, types.SimpleNamespace(cli=cli)))
    assert calls == ["run-operation", "waited", "build"], calls
