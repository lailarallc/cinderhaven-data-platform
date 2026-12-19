"""Plan U2: one catalog. The SKU sets other paths key on live in seed_config.py.

Fast tier: reads source files and imports seed_config; no database.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

GEN = Path(__file__).resolve().parent.parent / "generation"


def sku_literals(source: str) -> list[str]:
    """Module-level names assigned a container literal holding a CHP- SKU code."""
    out = []
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and not isinstance(node.value, (ast.Constant, ast.Name, ast.Call)):
            if any(isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.startswith("CHP-")
                   for n in ast.walk(node.value)):
                out += [t.id for t in node.targets if isinstance(t, ast.Name)]
    return out


def test_no_generator_but_seed_config_assigns_a_sku_list_literal():
    found = {p.name: sku_literals(p.read_text(encoding="utf-8")) for p in sorted(GEN.glob("seed_*.py"))
             if p.name != "seed_config.py"}
    assert {k: v for k, v in found.items() if v} == {}, "SKU list literals outside seed_config.py"


def test_the_check_catches_each_form_the_lists_took_before_u2():
    forms = ['ALL_SKUS = [\n    "CHP-AS-001", "CHP-AS-002",\n]',
             'CLUSTER_SKUS = ["CHP-AS-001", "CHP-AS-002"]',
             'DELIST_RISK_SKUS = {\n    "RET-WALMART": ["CHP-SC-008"],\n}',
             'NEVER_SCATTER_ASSIGNMENTS = [\n    ("RET-WALMART", "CHP-DG-007", date(2025, 10, 24)),\n]',
             'CURATED_SKUS = {\n    # a comment\n    "CHP-SC-008",\n} | set(CLUSTER_SKUS)']
    missed = [f.split(" =")[0] for f in forms if not sku_literals(f)]
    assert missed == [], f"check misses: {missed}"


def test_product_master_history_keeps_its_own_sku_order():
    sys.path.insert(0, str(GEN))
    import seed_config
    order = seed_config.PRODUCT_MASTER_HISTORY_SKUS
    lines = [s[4:6] for s in order]
    assert lines == sorted(lines) and lines[0] == "AS" and lines[-1] == "SC", \
        f"expected AS, DG, PS, SB, SC order, got {list(dict.fromkeys(lines))}"
    assert len(order) == 39 == len(set(order))  # A2.01: 39 sellable sizes (U9 R1)


# -- deploy-costing.yml: the pre-relock refusal (plan U2) --------------------

WORKFLOW = GEN.parent / ".github" / "workflows" / "deploy-costing.yml"


def _steps():
    import yaml
    jobs = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    assert list(jobs) == ["rebuild"], f"one job expected, found {list(jobs)}"
    return jobs["rebuild"]["steps"]


def test_deploy_costing_refuses_before_any_step_runs():
    # The refusal is step one: no checkout, no proxy, no psql ahead of it.
    first = _steps()[0]
    assert "uses" not in first and first["run"].strip().endswith("exit 1"), first
    assert "U12" in first["name"], first["name"]


def test_deploy_costing_writes_production_only_through_seed_all_with_the_override_on_that_step():
    steps = _steps()
    overridden = [s["name"] for s in steps if "ALLOW_PROD_DB" in (s.get("env") or {})]
    assert len(overridden) == 1 and "seed_all.py" in overridden[0], overridden
    runs = "\n".join(s.get("run", "") for s in steps)
    assert "seed_costing.py" not in runs and "costing_schema.sql" not in runs


def test_deploy_costing_runs_the_drop_guard_before_the_rebuild_on_python_3_13():
    steps = _steps()
    names = [s.get("name", s.get("uses", "")) for s in steps]
    guard = next(i for i, s in enumerate(steps) if "sql/drop_guard.sql" in s.get("run", ""))
    rebuild = next(i for i, s in enumerate(steps) if "generation/seed_all.py" in s.get("run", ""))
    assert guard < rebuild, names
    pins = [s["with"]["python-version"] for s in steps if "setup-python" in s.get("uses", "")]
    assert pins == ["3.13"], pins


# -- seed_all.py hands dbt the instance it seeded (plan U2) -------------------

def _seed_all(monkeypatch):
    import importlib
    monkeypatch.setenv("DATABASE_URL", "host=localhost port=5999 dbname=world user=gen password=x")
    for k in ("CINDERHAVEN_PG_HOST", "CINDERHAVEN_PG_PORT", "CINDERHAVEN_PG_DB", "CINDERHAVEN_PG_USER"):
        monkeypatch.delenv(k, raising=False)
    sys.path.insert(0, str(GEN))
    for m in ("seed_config", "seed_all"):
        sys.modules.pop(m, None)
    return importlib.import_module("seed_all")


def test_seed_all_gives_dbt_the_seeded_instance(monkeypatch):
    env = _seed_all(monkeypatch).dbt_env()
    assert (env["CINDERHAVEN_PG_HOST"], env["CINDERHAVEN_PG_PORT"], env["CINDERHAVEN_PG_DB"]) == \
        ("localhost", "5999", "world")


def test_seed_all_refuses_a_dbt_target_naming_another_instance(monkeypatch):
    import pytest
    seed_all = _seed_all(monkeypatch)
    monkeypatch.setenv("CINDERHAVEN_PG_PORT", "5432")  # e.g. a fly tunnel left in the shell
    with pytest.raises(seed_all.SeedError, match="CINDERHAVEN_PG_PORT"):
        seed_all.dbt_env()


# -- the run seed (plan U2) ---------------------------------------------------

def _seed_config(monkeypatch, run_seed: str):
    import importlib
    monkeypatch.setenv("DATABASE_URL", "host=localhost port=5999 dbname=world user=gen password=x")
    monkeypatch.setenv("CINDERHAVEN_RUN_SEED", run_seed)
    sys.path.insert(0, str(GEN))
    sys.modules.pop("seed_config", None)
    return importlib.import_module("seed_config")


def test_no_generator_builds_a_random_stream_but_through_init_rng():
    direct = []
    for p in sorted(GEN.glob("*.py")):
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", None)) == "Random"
                    and p.name != "seed_config.py"):
                direct.append(f"{p.name}:{node.lineno}")
    assert direct == [], f"random.Random built outside init_rng: {direct}"


def test_run_seed_zero_reproduces_every_stream_constant(monkeypatch):
    import random
    c = _seed_config(monkeypatch, "0")
    for n in (42, 100, 200, 300, 301, 302, 400, 401, 450, 500, 600, 700, 800):
        assert c.init_rng(n).random() == random.Random(n).random(), n


def test_another_run_seed_moves_every_stream_and_keeps_them_distinct(monkeypatch):
    import random
    constants = (42, 100, 200, 300, 301, 302, 400, 401, 450, 500, 600, 700, 800)
    c = _seed_config(monkeypatch, "1")
    firsts = [c.init_rng(n).random() for n in constants]
    assert all(f != random.Random(n).random() for f, n in zip(firsts, constants))
    assert len(set(firsts)) == len(constants)


def test_a_malformed_run_seed_refuses(monkeypatch):
    import pytest
    with pytest.raises(ValueError, match="CINDERHAVEN_RUN_SEED"):
        _seed_config(monkeypatch, "-1")


def test_a_generator_failure_stops_the_run_before_any_later_step_reads_its_schema(monkeypatch):
    import types
    import pytest
    seed_all = _seed_all(monkeypatch)
    ran = []

    def generator(name):
        ran.append(name)
        if name == "seed_scan_data":
            raise RuntimeError("scan data failed partway")

    monkeypatch.setattr(seed_all, "psycopg2", types.SimpleNamespace(connect=lambda *a, **k: types.SimpleNamespace(
        close=lambda: None, autocommit=False)))
    monkeypatch.setattr(seed_all, "execute_ddl", lambda conn: ran.append("ddl"))
    monkeypatch.setattr(seed_all, "detach_foreign_keys", lambda conn: [])
    monkeypatch.setattr(seed_all, "run_generator", generator)
    monkeypatch.setattr(seed_all, "start_generator", lambda name: lambda: generator(name))
    monkeypatch.setattr(seed_all, "attach_foreign_keys", lambda *a: None)
    monkeypatch.setattr(seed_all, "assert_staging_built_here", lambda conn: None)
    monkeypatch.setattr(seed_all, "run_dbt", lambda *a: ran.append("dbt " + a[0]))
    monkeypatch.setattr(seed_all, "verify_counts", lambda conn: ran.append("verify_counts"))
    monkeypatch.setattr(seed_all, "coverage_gate", lambda: ran.append("coverage gate"))
    with pytest.raises(RuntimeError, match="partway"):
        seed_all.main()
    assert ran == ["coverage gate", "ddl", "seed_shared", "seed_retailer", "seed_distributor", "seed_disputes",
                   "seed_void_patterns", "seed_product_master_history", "seed_copack", "seed_dtc", "dbt run",
                   "seed_scan_data"], ran   # its failure surfaces before seed_costing, which reads its rows


def test_a_tripped_guard_crosses_back_from_the_scan_datas_own_process():
    import pickle
    from seed_void_patterns import DeletionGuardTripped
    e = pickle.loads(pickle.dumps(DeletionGuardTripped("RET-KROGER", 0.05, 0.03)))
    assert (e.retailer_id, e.share, e.limit) == ("RET-KROGER", 0.05, 0.03) and "5.00%" in str(e)


def test_a_refusing_coverage_gate_stops_the_run_before_the_ddl(monkeypatch):
    # Plan U5: exit 1 from scripts/check_anchor_coverage.py stops seed_all.py before anything is dropped.
    import types
    import pytest
    seed_all = _seed_all(monkeypatch)
    ran = []
    monkeypatch.setattr(seed_all.subprocess, "run", lambda cmd, **k: (ran.append(Path(cmd[1]).name),
                                                                     types.SimpleNamespace(returncode=1))[1])
    monkeypatch.setattr(seed_all, "psycopg2", types.SimpleNamespace(connect=lambda *a, **k: ran.append("connect")))
    monkeypatch.setattr(seed_all, "execute_ddl", lambda conn: ran.append("ddl"))
    with pytest.raises(seed_all.SeedError, match="coverage gate refused"):
        seed_all.main()
    assert ran == ["check_anchor_coverage.py"], ran
