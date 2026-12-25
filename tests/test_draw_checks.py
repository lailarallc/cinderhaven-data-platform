"""The checks on the one record of the dispute draws (tests/probes/dispute_draws.py, tests/draw_checks.py, docs/sizing/headlines.py): each must be able to
fail, and none may print a figure but the pack records' shares. No database."""
from __future__ import annotations

import inspect
import re
import sys
from pathlib import Path

import pytest
import yaml

import ci_seeds
import draw_checks as dc
import seed_retailer
import seed_runs
from probes import dispute_draws as dd

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "docs" / "sizing"))
import headlines  # noqa: E402

RATE = "headline A4.01, % 2024"
WORLD = {**{f"table {t}": 1 for t in dd.MAY_MOVE}, "table raw.scan_data": 2, "deductions retailer spoilage 2024": 3, "part the placements": 4, RATE: 5.2512345}


# ---------------------------------------------------------------- the compare run's probe
def test_only_what_is_on_the_list_may_move():
    now = {**WORLD, "table raw.retailer_disputes": 9}
    assert dd.moves(WORLD, now) == ({}, [])
    for k in ("table raw.scan_data", "deductions retailer spoilage 2024", "part the placements"):
        assert dd.moves(WORLD, now | {k: 99}) == ({}, [f"MOVED: {k}"])


def test_a_headline_is_read_at_the_precision_it_prints_and_never_said():
    now = {**WORLD, "table raw.retailer_disputes": 9}
    assert dd.moves(WORLD, now | {RATE: 5.2499999}) == ({}, [])
    said = dd.moves(WORLD, now | {RATE: 5.2612345})[1]
    assert said == [f"MOVED, TO THE OWNER: {RATE}"] and "5.2" not in said[0]


def test_one_world_twice_or_a_side_not_read_is_no_pass():
    assert dd.moves(WORLD, WORLD)[1]
    assert dd.moves(WORLD, {k: v for k, v in WORLD.items() if k != RATE})[1]
    bare = {k: v for k, v in WORLD.items() if k != RATE}
    assert dd.moves(bare, bare | {"table raw.retailer_disputes": 9})[1]


def test_what_a_part_leaves_out_is_what_its_deductions_draw():
    """Every column of the four raw tables is held still or is named here as drawn again."""
    schema = (ROOT / "sql" / "raw_schema.sql").read_text(encoding="utf-8")
    drawn = {"retailer_remittances": {"net_amount", "total_deductions", "timing_residual"}, "distributor_remittances": {"net_amount", "total_deductions", "timing_residual"},
             "placement_costs": set(), "retailer_pack_records": {"pack_record_id", "units_packed", "pack_verification", "label_scannable", "evidence_format"}}
    for table, left_out in drawn.items():
        columns = set(re.findall(r"(?m)^    (\w+) +(?:[A-Z]{4,})", re.search(rf"CREATE TABLE raw\.{table} \((.*?)\n\);", schema, re.S)[1])) - {"CHECK"}
        sql, = (s for s in dd.PARTS.values() if s.endswith(f"raw.{table}"))
        held = set(re.findall(r"\w+", sql.split("FROM")[0])) & columns
        assert columns - held == left_out, table


def test_the_list_is_the_one_in_decisions():
    entry = (ROOT / "DECISIONS.md").read_text(encoding="utf-8").split("### 2026-12-24 — A deduction's draws hold no dollars")[1].split("\n### ")[0]
    assert {t for t in dd.MAY_MOVE if f"`{t}`" not in entry} == {"raw.retailer_pack_records"}      # the entry above it adds this one


# ---------------------------------------------------------------- the thirty worlds
def world(recovery=0.0, partner=0.2, mispicks=90) -> dict:
    """A made-up world: each gate off its centre by `recovery`, and its pack records as typed but for the mispicks."""
    return {"recovery": {g.name: g.centre + recovery for g in GATES}, "buckets": {f"{y} partner": partner for y in dc.YEARS},
            "pack": {"records": 3000, **{k: round(3000 * p) for k, p in dc.PACK.items()}, "mispick": mispicks}}


EVERY = seed_runs._platform_gates()
GATES = dc.gates()


@pytest.fixture(autouse=True)
def _one_gate_list(monkeypatch):
    """The real list, built once: it takes many seconds and no test here changes it."""
    monkeypatch.setattr(seed_runs, "_platform_gates", lambda: EVERY)


def worlds(**kw) -> dict:
    """Thirty that scatter a little about the centre, as worlds do."""
    return {s: world(**{**kw, "recovery": kw.get("recovery", 0.0) + (0.01 if s % 2 else -0.01)}) for s in dc.SEEDS}


def test_a407_has_four_gates_and_a_new_red_alone_turns_it_red():
    assert len(GATES) == 4
    good, off = worlds(), worlds(recovery=0.2)
    assert [dc.a407(*sides)[1] for sides in ((good, good), (good, off), (off, off), (off, good))] == [True, False, True, True]
    lines = dc.a407(good, off)[0]
    assert all(line.endswith("before pass, after fail, NEWLY RED") for line in lines)
    assert not re.search(r"0\.\d\d", " ".join(lines))


def test_a402_is_read_at_whole_points_and_names_no_more_than_the_year():
    assert dc.a402(worlds(), worlds(partner=0.2049))[1]
    lines, fine = dc.a402(worlds(), worlds(partner=0.21))
    assert not fine and lines == [f"A4.02 {y}: MOVED, TO THE OWNER" for y in dc.YEARS]


def test_the_pack_shares_are_held_to_the_rates_the_seeder_draws_at():
    source = inspect.getsource(seed_retailer.generate_pack_records)
    assert f'own["mispick"].random() < {dc.PACK["mispick"]}' in source and f'own["scans"].random() < {dc.PACK["label scans"]}' in source
    kinds = [k for what in ("check", "format") for k in re.findall(r'"(\w+)"', re.search(rf'own\["{what}"\]\.choice\((.*?)\)', source)[1])]
    assert [f"{k}" for k in dc.PACK][2:] == [f"{'check' if i < 3 else 'format'}: {k}" for i, k in enumerate(kinds)]
    assert dc.pack_shares(worlds(), worlds())[1]
    lines, fine = dc.pack_shares(worlds(), worlds(mispicks=110))        # inside one world's error, and outside thirty's
    assert not fine and [line for line in lines if "OUTSIDE" in line] == [next(x for x in lines if x.startswith("pack records, 30 worlds, mispick"))]


def lumps(y2024=2.0, small=2.0) -> list:
    """One world's payments, the lump as a % of $1,000 of gross at the large account and $10 at the small."""
    return [[a, y, gross * p / 100, gross] for y in dc.YEARS for a, gross, p in (("RET-LARGE", 1000.0, y2024 if y == 2024 else 2.0), ("RET-SMALL", 10.0, small))]


def test_a419_goes_to_the_owner_on_a_year_or_the_whole_and_not_on_an_account():
    lines, fine = dc.a419({s: lumps() for s in dc.SEEDS})
    assert fine and not any("OUTSIDE" in x or "outside" in x for x in lines)
    lines, fine = dc.a419({s: lumps(small=4.0) for s in dc.SEEDS})
    assert fine and lines[4] == "A4.19 seed 0, accounts outside, named and passed: RET-SMALL"
    lines, fine = dc.a419({s: lumps(y2024=2.7) for s in dc.SEEDS})
    assert not fine and "A4.19 seed 0, 2024: OUTSIDE, TO THE OWNER" in lines and "A4.19 seed 0, whole: pass" in lines
    lines, fine = dc.a419({s: lumps(y2024=2.7 if s == 7 else 2.0) for s in dc.SEEDS})
    assert not fine and "A4.19 30 worlds together, 2024: pass" in lines and "A4.19 each world alone, 2024: OUTSIDE, TO THE OWNER: seeds [7]" in lines
    assert not re.search(r"2\.[07]", " ".join(lines))


def test_a_world_is_built_by_seed_alls_steps_down_to_the_deductions_types():
    steps = re.findall(r'(?:run|start)_generator\("(\w+)"\)', (ROOT / "generation" / "seed_all.py").read_text(encoding="utf-8").split("def seed_wholesale_and_the_rest(")[1])
    tail = steps[:steps.index("seed_deduction_types") + 1]
    assert [s for s in dc.STEPS if s in tail] == tail and set(ci_seeds.TRUTH_STEPS) <= set(dc.STEPS)


def test_staging_takes_the_disputes_from_raw_as_they_are():
    """The tiers are read off raw here, where no dbt ran."""
    for c in dc.CARRIERS:
        sql = (ROOT / "cinderhaven" / "models" / "staging" / f"stg_{c}_disputes.sql").read_text(encoding="utf-8")
        picked = {line.strip(" ,") for line in sql.rsplit("select", 1)[1].split("from")[0].splitlines()}
        assert {"evidence_quality", "recovered_amount", "disputed_amount", "filed_late"} <= picked and "where" not in sql


def test_each_side_is_built_by_its_own_checkout_and_a_failed_world_stops_the_job(monkeypatch, tmp_path, capsys):
    asked = []
    monkeypatch.setattr(ci_seeds, "PRIVATE", tmp_path)
    monkeypatch.setattr(dc.subprocess, "run", lambda cmd, **_k: (tmp_path / "before" / "tests").mkdir(parents=True))
    monkeypatch.setattr(ci_seeds, "_each_world", lambda seeds, child, say, root, script: asked.append((root, script)) or (worlds() if len(asked) < 4 else None))
    assert dc.run("recovery", "origin/u11-s10-a621") == 0
    assert asked == [(r, r / "tests" / "draw_checks.py") for r in (tmp_path / "before", dc.ROOT)] and asked[0][1].exists()
    assert capsys.readouterr().out.endswith("recovery: PASS\n")
    monkeypatch.setattr(ci_seeds, "_each_world", lambda *a, **k: None)
    with pytest.raises(SystemExit):
        dc.run("residual", "")
    with pytest.raises(ci_seeds.NotPublic):
        dc.run("recovery", "--force")


def test_the_workflow_runs_both_checks_and_turns_the_switch_on_for_one():
    flow = yaml.safe_load((ROOT / ".github" / "workflows" / "seed-runs.yml").read_text(encoding="utf-8"))
    job = flow["jobs"]["draws"]
    assert job["strategy"]["matrix"] == {"check": ["recovery", "residual"]} and '"draws"' in flow["concurrency"]["group"]
    switch, = (s for s in job["steps"] if "switch" in s.get("run", ""))
    assert switch["if"] == "matrix.check == 'residual'" and switch["run"].endswith("seed_remittance_residual.RESIDUAL_ON")
    assert not any("upload" in s.get("uses", "") for s in job["steps"])


# ---------------------------------------------------------------- seed 0's two files
class Keys(dict):
    def __missing__(self, key):
        return "1.0"


def seed0(**moved) -> dict:
    keys = Keys({"trade.op_waste_rate_pct.trailing_52w": "2.96", "fulfillment.fill_rate_internal_pct.cy2023": "96.75", "disputes.cross_channel_filed.all_time": "10"})
    return {"keys": Keys(keys | moved.get("keys", {})), "tables": {"raw.scan_data": 1, "raw.retailer_disputes": 1} | moved.get("tables", {}),
            "costing": {"costing.fct_supplier_invoices": 1} | moved.get("costing", {}), "switched_on": moved.get("on", [])}


@pytest.mark.parametrize("moved,said", [
    ({"tables": {"raw.retailer_disputes": 2}, "keys": {"disputes.cross_channel_filed.all_time": "11"}}, []),
    ({"tables": {"raw.scan_data": 2}}, ["table moved, and is not on the list: raw.scan_data"]),
    ({"costing": {"costing.fct_supplier_invoices": 2}}, ["costing hash moved, and is not on the list: costing.fct_supplier_invoices"]),
    ({"keys": {"trade.op_waste_rate_pct.trailing_52w": "2.97"}},
     ["a first-order figure moved, to the owner: A4.01 deductions and fines a year, % of sales, last 52 weeks",
      "canon key moved, and is not on the list: trade.op_waste_rate_pct.trailing_52w"]),
    ({"on": ["RESIDUAL_ON"]}, ["one side was built with a switch on"]),
])
def test_seed_0s_files_are_read_against_the_list(moved, said):
    assert headlines.compare(seed0(), seed0(**moved), False)[1] == said


def test_the_ledgers_rows_stand_on_its_files():
    assert headlines.compare(seed0(), seed0(), False)[1] == []
    lines, bad = headlines.compare(seed0(), seed0(), True)
    assert bad == ["vendor/realism is not the same at the two commits"] and sum("ITS FILES MOVED" in x for x in lines) == 4


def test_every_first_order_row_has_a_line():
    lines = " ".join(headlines.compare(seed0(), seed0(), False)[0])
    stop = "A1.01 A1.02 A8.01 A5.38 A1.05 A3.04 A3.02 A4.14 A4.01 A4.02 A4.07 A9.11 A9.02 A9.14 A10.19 A5.11 A9.04".split()
    assert [r for r in stop if r not in lines] == []


# ---------------------------------------------------------------- the one confirmation of A4.07's red tier
def off(name: str, by: float) -> dict:
    got = worlds()
    for w in got.values():
        w["recovery"][name] += by
    return got


@pytest.mark.parametrize("tier", ["strong", "moderate", "weak"])
def test_any_evidence_tier_can_turn_the_confirmation_red_and_says_by_how_much(monkeypatch, capsys, tier):
    monkeypatch.setattr(dc.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": ""}))
    monkeypatch.setattr(dc, "refuse_start", lambda *a: None)
    asked = []
    monkeypatch.setattr(dc, "_worlds", lambda what, say, seeds: asked.append(seeds) or off(f"dispute_recovery_rate[{tier}]", 0.05))
    assert dc.one_key("confirm") == 1 and asked == [(*range(3164, 3177), *range(3178, 3194))]
    said = capsys.readouterr().out
    assert f"finding for the owner: dispute_recovery_rate[{tier}]\n" in said and said.count("RED, outside by 0.0") == 1


def test_a_confirmation_with_no_red_tier_is_green_and_the_blend_is_not_judged(monkeypatch, capsys):
    monkeypatch.setattr(dc.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": ""}))
    monkeypatch.setattr(dc, "refuse_start", lambda *a: None)
    monkeypatch.setattr(dc, "_worlds", lambda what, say, seeds: off("dispute_recovery_blended", 0.2))
    assert dc.one_key("confirm") == 0
    assert "(shown, not judged)" in (said := capsys.readouterr().out) and "CONFIRMATION: GREEN" in said


def _confirm(monkeypatch, got) -> int:
    monkeypatch.setattr(dc.subprocess, "run", lambda *a, **k: type("R", (), {"stdout": ""}))
    monkeypatch.setattr(dc, "refuse_start", lambda *a: None)
    monkeypatch.setattr(dc, "_worlds", lambda what, say, seeds: got)
    return dc.one_key("confirm")


def test_a_moderate_tier_above_30_goes_to_the_reviewer_though_it_passes(monkeypatch, capsys):
    got = off("dispute_recovery_rate[moderate]", 0.03)
    for s, w in got.items():
        w["recovery"]["dispute_recovery_rate[moderate]"] += 0.08 if s % 2 else -0.08      # wide enough to pass
    assert _confirm(monkeypatch, got) == 1
    said = capsys.readouterr().out
    assert "moderate ABOVE 0.300: to the reviewer" in said and "CONFIRMATION: GREEN" in said
    assert "dispute_recovery_rate[moderate]: first run 0.31912, confirmation 0.30500, over 30 worlds" in said


def test_worlds_that_cannot_be_built_are_left_out_and_named_and_a_fourth_ends_it(monkeypatch, capsys):
    got = {**worlds(), 3180: {"not_built": True}, 3181: {"not_built": True}}
    assert _confirm(monkeypatch, got) == 0
    assert "[3177, 3180, 3181]" in (said := capsys.readouterr().out) and "over 30 worlds" in said
    assert _confirm(monkeypatch, {**got, 3182: {"not_built": True}}) == 1
    assert "NO VERDICT" in (said := capsys.readouterr().out) and "mean" not in said and "first run" not in said


def test_only_the_own_sites_own_refusal_leaves_a_world_out(monkeypatch, tmp_path):
    # the words the step had at the registered commit, c46352a. Seed 3177 builds since (#117), and the step's refusal now stops a run
    said = (ROOT / "generation" / "seed_own_site.py").read_text(encoding="utf-8")
    assert "hold more of a size than the year sells" not in said
    assert 'raise ValueError(f"{year}: subscribers hold more of {over[0]} than the year sells, and none can move")' in said

    def stops(text):
        def build(*_a, **_k):
            raise ValueError(text)
        monkeypatch.setattr(ci_seeds, "_build_scan_world", build)
    stops("2024: subscribers hold more of a size than the year sells")
    dc.child("recovery", 3180, tmp_path / "a.json")
    assert (tmp_path / "a.json").read_text(encoding="utf-8") == '{"not_built": true}'
    for other in ("two customers share an address", "2024: subscribers hold more of CHP-PS-004-L than the year sells, and none can move"):
        stops(other)
        with pytest.raises(ValueError):
            dc.child("recovery", 3180, tmp_path / "b.json")
        assert not (tmp_path / "b.json").exists()


def test_the_first_reading_must_read_as_the_first_run_did(monkeypatch):
    for got, code in ((off("dispute_recovery_rate[moderate]", 0.05), 0), (worlds(), 1), (off("dispute_recovery_rate[weak]", 0.05), 1)):
        monkeypatch.setattr(dc, "_worlds", lambda what, say, seeds, got=got: got)
        assert dc.one_key("first") == code


def test_nothing_is_drawn_before_one_entry_on_main_names_the_commit_and_the_seeds():
    here, seeds = {"GITHUB_ACTIONS": "true"}, "seeds 3164 to 3193 less 3177"
    dc.refuse_start(here, "abc123", f"### one\n### two abc123 {seeds}\n### three")
    for env, text in ((here, f"abc123\n### other {seeds}"), (here, seeds), (here, "abc123"), (here, "abc123 seeds 3164 to 3193"), ({}, f"abc123 {seeds}")):
        with pytest.raises(dc.Refused):
            dc.refuse_start(env, "abc123", text)


def test_the_workflow_starts_the_confirmation_and_uploads_nothing():
    flow = yaml.safe_load((ROOT / ".github" / "workflows" / "seed-runs.yml").read_text(encoding="utf-8"))
    job = flow["jobs"]["a407"]
    assert "a407" in flow[True]["workflow_dispatch"]["inputs"]["tier"]["options"] and '"a407"' in flow["concurrency"]["group"]
    assert job["steps"][-1]["run"] == 'python tests/draw_checks.py "$WHICH"' and not any("upload" in s.get("uses", "") for s in job["steps"])
