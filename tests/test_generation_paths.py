"""Plan U2: one catalog. The SKU sets other paths key on live in seed_config.py.

Fast tier: reads source files and imports seed_config; no database.
"""
from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

import pytest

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
    assert first["if"] == PRODUCTION  # a dry run may pass; nothing else may
    assert "secrets." not in str(first) and "continue-on-error" not in first, first


NAMED = "2031-05-07"


@pytest.mark.skipif(sys.platform == "win32", reason="runs the step in the runner's own shell")
@pytest.mark.parametrize("change, opens", [
    ({}, True),
    ({"GO_LIVE": ""}, False),                               # as committed: no go-live is named
    ({"GO_LIVE": "", "TYPED": ""}, False),
    ({"GO_LIVE": "", "TYPED": "", "today": ""}, False),     # empty equals empty opens nothing
    ({"TYPED": ""}, False),                                 # named, and not typed
    ({"TYPED": "2031-05-08"}, False),
    ({"today": "2031-05-06"}, False),                       # the day before
    ({"today": "2031-05-08"}, False),                       # the day after: it has closed
    ({"GITHUB_REF": "refs/heads/u12-unlock"}, False),       # not merged
    ({"GITHUB_REF": "refs/tags/main"}, False),
    ({"GO_LIVE": "*", "TYPED": "*"}, False),                # no pattern stands for a day
])
def test_the_refusal_opens_only_for_the_one_go_live_that_is_named(tmp_path, change, opens):
    given = {"GO_LIVE": NAMED, "TYPED": NAMED, "today": NAMED, "GITHUB_REF": "refs/heads/main", **change}
    clock = tmp_path / "date"  # the step asks for New York's day, and nothing else, of this clock
    clock.write_text(f'#!/bin/sh\n[ "$TZ $*" = "America/New_York +%F" ] && echo "{given.pop("today")}"\n', encoding="utf-8")
    clock.chmod(0o755)
    r = subprocess.run(["bash", "-e", "-c", _steps()[0]["run"]], capture_output=True, text=True, timeout=30,
                       env={"PATH": f"{tmp_path}:/usr/bin:/bin", **given})
    assert r.returncode == (0 if opens else 1), (change, r.stdout, r.stderr)


def test_the_go_live_is_named_in_the_file_and_typed_again_and_neither_has_a_default():
    import yaml
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    assert re.fullmatch(r"(20\d\d-\d\d-\d\d)?", doc["env"]["GO_LIVE"]), doc["env"]["GO_LIVE"]
    typed = doc[True]["workflow_dispatch"]["inputs"]["go_live"]
    assert typed["default"] == "" and typed["type"] == "string", typed
    first = _steps()[0]
    assert first["env"] == {"TYPED": "${{ inputs.go_live }}"}, first["env"]
    text = WORKFLOW.read_text(encoding="utf-8")
    assert text.count("GO_LIVE:") == 1 and text.count("inputs.go_live") == 1 and "GITHUB_ENV" not in first["run"]


PRODUCTION = "${{ inputs.target == 'production' }}"


def test_deploy_costing_is_a_dry_run_unless_production_is_chosen():
    import yaml
    doc = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    target = doc[True]["workflow_dispatch"]["inputs"]["target"]  # YAML reads the key `on` as true
    assert target["default"] == "dry-run" and target["options"] == ["dry-run", "production"]
    env = doc["jobs"]["rebuild"]["env"]
    assert env["PGPORT"] == "${{ inputs.target == 'production' && '5432' || '55432' }}"
    assert not any("secrets." in str(v) for v in env.values()), "a secret in the job's env reaches every step of a dry run"


def test_a_dry_run_is_given_no_production_secret_no_tunnel_and_no_override():
    """Every way to production: a secret, the Fly token, the tunnel, its port, and the guard's override."""
    import re
    seen = []
    for s in _steps():
        if s.get("if") == PRODUCTION:
            continue
        name, text = s.get("name", s.get("uses", "")), s.get("run", "")
        assert "flyctl proxy" not in text and "secrets." not in text and "5432/" not in text, name
        for k, v in (s.get("env") or {}).items():
            assert "FLY" not in k, name
            for secret in re.findall(r"secrets\.\w+", str(v)):
                assert re.search(r"\$\{\{ inputs\.target == 'production' && " + re.escape(secret) + r" \|\| env\.DRY_\w+ \}\}", v), (name, k)
                seen.append(secret)
            if k == "ALLOW_PROD_DB":
                assert v == "${{ inputs.target == 'production' && '1' || '' }}"
    assert set(seen) == {"secrets.POSTGRES_PASSWORD", "secrets.CINDERHAVEN_REBUILD_PASSWORD",
                         "secrets.CINDERHAVEN_PRESERVE_HASH_PASSWORD"}


def test_the_target_is_read_before_anything_is_dropped_and_after_the_tunnel_opens():
    runs = [s.get("run", "") for s in _steps()]
    at = lambda text: next(i for i, r in enumerate(runs) if text in r)  # noqa: E731
    assert at("flyctl proxy") < at("dry_run.py target") < at("sql/drop_guard.sql") < at("generation/seed_all.py")
    assert at("offhost_manifest.py --check") < at("flyctl proxy")


def test_every_way_a_dry_run_could_be_on_production_is_refused():
    import dry_run
    good = {"flypgadmin": False, "port": 55432, "tunnel_open": False, "fly_token": False, "identifier": "7", "own_identifier": "7"}
    assert dry_run.problems("dry-run", good) == []
    for wrong in ({"flypgadmin": True}, {"port": 5432}, {"tunnel_open": True}, {"fly_token": True},
                  {"own_identifier": "8"}, {"own_identifier": ""}, {"identifier": "", "own_identifier": ""}):
        assert dry_run.problems("dry-run", {**good, **wrong}), wrong
    assert dry_run.problems("", good) and dry_run.problems("production", good)
    assert dry_run.problems("production", {**good, "flypgadmin": True}) == []


def test_deploy_costing_writes_production_only_through_seed_all_with_the_override_on_that_step():
    steps = _steps()
    overridden = [s["name"] for s in steps if "ALLOW_PROD_DB" in (s.get("env") or {})]
    assert len(overridden) == 1 and "seed_all.py" in overridden[0], overridden
    runs = "\n".join(s.get("run", "") for s in steps)
    assert "seed_costing.py" not in runs and "costing_schema.sql" not in runs


def test_deploy_costing_keeps_what_the_seeders_print_on_the_runner(tmp_path):
    """Its log is public."""
    step = next(s["run"] for s in _steps() if "generation/seed_all.py" in s.get("run", ""))
    assert step.count("seed_all.txt") == 2 and not re.search(r"\b(cat|tail|tee|head)\b", step)
    log = tmp_path / "log.txt"
    log.write_text('a size\nTraceback (most recent call last):\n  File "/x/seed_costing.py", line 7, in main\nValueError: a row nobody may see\n', encoding="utf-8")
    r = subprocess.run([sys.executable, str(Path(__file__).with_name("where_failed.py")), str(log)], capture_output=True, text=True, timeout=60)
    assert (r.returncode, r.stdout.strip(), r.stderr) == (0, "seed_costing.py:7 > ValueError", "")


def test_deploy_costing_runs_the_drop_guard_before_the_rebuild_on_python_3_13():
    steps = _steps()
    names = [s.get("name", s.get("uses", "")) for s in steps]
    guard = next(i for i, s in enumerate(steps) if "sql/drop_guard.sql" in s.get("run", ""))
    rebuild = next(i for i, s in enumerate(steps) if "generation/seed_all.py" in s.get("run", ""))
    assert guard < rebuild, names
    pins = [s["with"]["python-version"] for s in steps if "setup-python" in s.get("uses", "")]
    assert pins == ["3.13"], pins


# -- seed_all.py hands dbt the instance it seeded (plan U2) -------------------

def _seed_all(monkeypatch, fresh):
    monkeypatch.setenv("DATABASE_URL", "host=localhost port=5999 dbname=world user=gen password=x")
    for k in ("CINDERHAVEN_PG_HOST", "CINDERHAVEN_PG_PORT", "CINDERHAVEN_PG_DB", "CINDERHAVEN_PG_USER"):
        monkeypatch.delenv(k, raising=False)
    sys.path.insert(0, str(GEN))
    return fresh("seed_config", "seed_all")


def test_seed_all_gives_dbt_the_seeded_instance(monkeypatch, fresh):
    env = _seed_all(monkeypatch, fresh).dbt_env()
    assert (env["CINDERHAVEN_PG_HOST"], env["CINDERHAVEN_PG_PORT"], env["CINDERHAVEN_PG_DB"]) == \
        ("localhost", "5999", "world")


def test_seed_all_refuses_a_dbt_target_naming_another_instance(monkeypatch, fresh):
    import pytest
    seed_all = _seed_all(monkeypatch, fresh)
    monkeypatch.setenv("CINDERHAVEN_PG_PORT", "5432")  # e.g. a fly tunnel left in the shell
    with pytest.raises(seed_all.SeedError, match="CINDERHAVEN_PG_PORT"):
        seed_all.dbt_env()


# -- the run seed (plan U2) ---------------------------------------------------

def _seed_config(monkeypatch, fresh, run_seed: str):
    monkeypatch.setenv("DATABASE_URL", "host=localhost port=5999 dbname=world user=gen password=x")
    monkeypatch.setenv("CINDERHAVEN_RUN_SEED", run_seed)
    sys.path.insert(0, str(GEN))
    return fresh("seed_config")


def test_no_generator_builds_a_random_stream_but_through_seed_config():
    direct = []
    for p in sorted(GEN.glob("*.py")):
        for node in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", None)) == "Random"
                    and p.name != "seed_config.py"):
                direct.append(f"{p.name}:{node.lineno}")
    assert direct == [], f"random.Random built outside init_rng and keyed_rng: {direct}"


def test_run_seed_zero_reproduces_every_stream_constant(monkeypatch, fresh):
    import random
    c = _seed_config(monkeypatch, fresh, "0")
    for n in (42, 100, 200, 300, 301, 302, 400, 401, 450, 500, 600, 700, 800):
        assert c.init_rng(n).random() == random.Random(n).random(), n


def test_another_run_seed_moves_every_stream_and_keeps_them_distinct(monkeypatch, fresh):
    import random
    constants = (42, 100, 200, 300, 301, 302, 400, 401, 450, 500, 600, 700, 800)
    c = _seed_config(monkeypatch, fresh, "1")
    firsts = [c.init_rng(n).random() for n in constants]
    assert all(f != random.Random(n).random() for f, n in zip(firsts, constants))
    assert len(set(firsts)) == len(constants)


def test_a_malformed_run_seed_refuses(monkeypatch, fresh):
    import pytest
    with pytest.raises(ValueError, match="CINDERHAVEN_RUN_SEED"):
        _seed_config(monkeypatch, fresh, "-1")


def test_a_generator_failure_stops_the_run_before_any_later_step_reads_its_schema(monkeypatch, fresh):
    import types
    import pytest
    seed_all = _seed_all(monkeypatch, fresh)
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
    # its failure surfaces before the wholesale steps and seed_costing, which read its rows
    assert ran == ["coverage gate", "ddl", "seed_shared", "seed_scan_data", "seed_dtc"], ran


def test_a_tripped_guard_crosses_back_from_the_scan_datas_own_process():
    import pickle
    from seed_void_patterns import DeletionGuardTripped
    e = pickle.loads(pickle.dumps(DeletionGuardTripped("RET-KROGER", 0.05, 0.03)))
    assert (e.retailer_id, e.share, e.limit) == ("RET-KROGER", 0.05, 0.03) and "5.00%" in str(e)


def test_a_refusing_coverage_gate_stops_the_run_before_the_ddl(monkeypatch, fresh):
    # Plan U5: exit 1 from scripts/check_anchor_coverage.py stops seed_all.py before anything is dropped.
    import types
    import pytest
    seed_all = _seed_all(monkeypatch, fresh)
    ran = []
    monkeypatch.setattr(seed_all.subprocess, "run", lambda cmd, **k: (ran.append(Path(cmd[1]).name),
                                                                     types.SimpleNamespace(returncode=1))[1])
    monkeypatch.setattr(seed_all, "psycopg2", types.SimpleNamespace(connect=lambda *a, **k: ran.append("connect")))
    monkeypatch.setattr(seed_all, "execute_ddl", lambda conn: ran.append("ddl"))
    with pytest.raises(seed_all.SeedError, match="coverage gate refused"):
        seed_all.main()
    assert ran == ["check_anchor_coverage.py"], ran
