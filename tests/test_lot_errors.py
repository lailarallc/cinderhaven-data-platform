"""generation/seed_lot_errors.py: which co-packed lots are labelled wrong, what the partners charge for them, and that off changes nothing.

No database. The orders are tests/po_world.py's, on made-up sales. The lots here are drawn on a seed of this file's own, at a rate made up for the test,
so nothing below is a lot of any built world."""
from __future__ import annotations

import inspect
import re
import sys
from collections import Counter
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
import po_world  # noqa: E402
import seed_all  # noqa: E402
import seed_assessment  # noqa: E402
import seed_config as c  # noqa: E402
import seed_costing  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_error_ledger  # noqa: E402
import seed_item_setup  # noqa: E402
import seed_lot_errors as lots  # noqa: E402
import seed_plant_calendar as cal  # noqa: E402
import seed_plant_stockouts as plant  # noqa: E402
from test_error_ledger import Rows  # noqa: E402

B = lots.seed_assessment.realism_bundle.load()
MADE_UP_SEED, OFTEN = 7, 0.2             # this file's own stream, and a rate that fills it
STATE = ("_WALKED", "_WRONG", "_FROM", "_CHARGED")
SHIPPED_RATE, SHIPPED_SEED = lots.A604_MISPRINT, lots.LOT_ERROR_SEED
CHARGEBACKS = ("raw.retailer_chargebacks", "raw.distributor_chargebacks")


def switch_on(patch):
    patch.setattr(lots, "LOT_ERRORS_ON", True)
    patch.setattr(lots, "LOT_ERROR_SEED", MADE_UP_SEED)
    patch.setattr(lots, "A604_MISPRINT", OFTEN)
    patch.delenv(inj.WORLD_VAR, raising=False)
    for name in STATE:
        patch.setattr(lots, name, getattr(lots, name))


@pytest.fixture
def on(monkeypatch):
    switch_on(monkeypatch)


# ---------------------------------------------------------------- off
def test_the_switch_is_on_as_shipped(monkeypatch):
    monkeypatch.delenv(inj.WORLD_VAR, raising=False)
    assert lots.LOT_ERRORS_ON is True and lots.active()


def test_off_nothing_is_drawn_written_or_printed(monkeypatch, capsys):
    monkeypatch.setattr(lots, "LOT_ERRORS_ON", False)
    monkeypatch.setattr(seed_assessment, "SHORT_DATED_ON", False)              # the other reader of the walk
    monkeypatch.setattr(lots, "keyed_rng", lambda *_k: pytest.fail("it drew"))
    monkeypatch.setattr(lots, "walk", lambda *_a: pytest.fail("it walked the lots"))
    monkeypatch.setattr(lots.psycopg2, "connect", lambda *_a, **_k: pytest.fail("it opened a connection"))
    kept = [object()]
    lots.settle({}, [], [])
    lots.check([], [], [])
    lots.main()
    lots.record(None, [])
    assert lots.charges([object()], set(), None) == [] and lots.happened([object()]) == set() == lots.charged() and lots.named(None) == []
    assert lots.beside(kept, []) is kept
    assert capsys.readouterr().out == ""


def test_the_pre_injection_world_has_no_lot_error(on, monkeypatch):
    assert lots.active()
    monkeypatch.setenv(inj.WORLD_VAR, "pre_injection")
    assert not lots.active()


def test_the_step_and_its_line_in_the_log_run_only_with_the_switch(monkeypatch, capsys):
    ran = []
    monkeypatch.setattr(seed_all, "run_generator", ran.append)
    monkeypatch.setattr(lots, "LOT_ERRORS_ON", False)
    seed_all.seed_wholesale_and_the_rest()
    assert "seed_lot_errors" not in ran and "lot error" not in capsys.readouterr().out
    switch_on(monkeypatch)
    ran.clear()
    seed_all.seed_wholesale_and_the_rest()
    assert ran.index("seed_distributor") < ran.index("seed_lot_errors") < ran.index("seed_error_ledger")


# ---------------------------------------------------------------- the rate and the draw
def test_the_rate_is_the_rows():
    rows = {r["anchor_id"]: " ".join(str(r["value"]).split()) for r in
            yaml.safe_load((ROOT / "vendor" / "realism" / "anchors.yml").read_text(encoding="utf-8"))}
    said, = re.findall(r"label misprint ([\d.]+)% of lots", rows["A6.04"])
    assert SHIPPED_RATE * 100 == pytest.approx(float(said))


def many(n=60_000):
    day = date(2023, 1, 7)
    return [lots.Lot(day + timedelta(days=i % 1000 + 21), LOT.sku, day + timedelta(days=i % 1000), f"run {i // 1000}") for i in range(n)]


def test_half_a_percent_of_lots_are_misprinted_and_none_after_the_ledgers_last_day(on, monkeypatch):
    def right(rate):
        monkeypatch.setattr(lots, "A604_MISPRINT", rate)
        return abs(len(lots.misprinted(many())) / len(many()) - SHIPPED_RATE) < 0.001
    assert right(SHIPPED_RATE) and not right(SHIPPED_RATE * 2)           # contract: the row's rate, and a doubled one is seen
    monkeypatch.setattr(lots, "A604_MISPRINT", 1.0)
    last = [replace(many(1)[0], completed=d) for d in (inj.LEDGER_END, inj.LEDGER_END + timedelta(days=1))]
    assert lots.misprinted(last) == (last[0],)


def test_a_lot_keeps_its_draw_whatever_lots_are_beside_it(on):
    some = many(2000)
    assert lots.misprinted(some[::2])
    assert set(lots.misprinted(some[::2])) == set(lots.misprinted(some)) & set(some[::2])


def test_the_streams_seed_is_nobody_elses():
    used = Counter(int(n) for p in (ROOT / "generation").glob("*.py") for line in p.read_text(encoding="utf-8").splitlines()
                   if re.match(r"[A-Z_, ]*SEED[A-Z_, ]* = ", line) for n in re.findall(r"\b\d+\b", line.split("#")[0]))
    assert used[SHIPPED_SEED] == 1


# ---------------------------------------------------------------- the lots are costing's
@pytest.fixture(scope="module")
def built():
    """The two seeders' tables with the switch off and on, the orders the calendar was settled on, and what the module kept."""
    held = {}
    with pytest.MonkeyPatch.context() as mp:
        off = po_world.build(mp)
    with pytest.MonkeyPatch.context() as mp:
        switch_on(mp)
        real = lots.settle
        mp.setattr(lots, "settle", lambda sales, weeks, slug, hold=None: (held.update(sales=sales, weeks=weeks, slug=slug), real(sales, weeks, slug, hold))[1])
        yield SimpleNamespace(off=off, on=po_world.build(mp), **held)


def costings_walk(built):
    """simulate() as seed_costing.main calls it: every size, and only the sales the plant could fill."""
    kept = {sku: [x for x in rows if not (x["channel"] in plant.WHOLESALE and plant.out(sku, x["sold_on"], x["order_id"]))]
            for sku, rows in built.sales.items()}
    weeks = seed_costing.week_ends(built.weeks, max(x["sold_on"] for rows in built.sales.values() for x in rows))
    line = {p["sku"]: dict(product_line=p["product_line"]) for p in c.ALL_PRODUCTS if p["sku"] in kept}
    runs, made, _b, _s, issues = seed_costing.simulate(line, {s: dict.fromkeys(built.weeks, 1) for s in line}, kept,
                                                       {s: {w for w in weeks if plant.out(s, w)} for s in line}, built.slug,
                                                       {s: c.A529_MIN_RUN_UNITS[seed_costing.MODE[s]] for s in line})
    return runs, made, issues


def test_costing_makes_the_lots_the_errors_were_drawn_on(built):
    runs, made, issues = costings_walk(built)
    lots.check(runs, made, issues)
    assert lots._WALKED.lots and {x.sku for x in lots._WALKED.lots} == {r[1] for r in runs}
    mine = next(i for i, r in enumerate(runs) if seed_costing.MODE[r[1]] == "co")
    late = [*runs[:mine], (*runs[mine][:4], runs[mine][4] + timedelta(days=7), *runs[mine][5:]), *runs[mine + 1:]]
    filled = next(i for i, x in enumerate(issues) if x[1] == runs[mine][1] and x[2]["channel"] in plant.WHOLESALE)
    for broken in ((late, made, issues), (runs, made, issues[:filled] + issues[filled + 1:])):
        with pytest.raises(RuntimeError, match="^costing's lots are not the ones the lot errors and the short-dated orders were drawn on$"):
            lots.check(*broken)


def test_costing_checks_the_lots_and_the_calendar_settles_them():
    assert "seed_lot_errors.check(runs, lots, issues)" in inspect.getsource(seed_costing.main)
    assert "seed_lot_errors.settle(standing_, scan_weeks, slug, hold)" in inspect.getsource(cal.settle)


def test_only_a_co_packed_lot_is_drawn_and_each_wrong_line_is_from_one(built):
    assert lots._WRONG and all(seed_costing.MODE[x.sku] == "co" for x in lots._WRONG)
    from_wrong = {(order, sku) for _ch, order, sku, lot in lots._WALKED.lines if lot in lots._WRONG}
    assert set(lots._FROM) == from_wrong
    first = {k: min(lot for _ch, order, sku, lot in lots._WALKED.lines if (order, sku) == k and lot in lots._WRONG) for k in list(from_wrong)[:200]}
    assert all(lots._FROM[k] == lot for k, lot in first.items())           # a line filled from two answers to the older


def test_a_run_that_was_not_settled_is_refused(on, monkeypatch):
    monkeypatch.setattr(lots, "_WALKED", None)
    for call in (lambda: lots.charges([], set(), B), lambda: lots.check([], [], []), lots.main, lambda: lots.named(None)):
        with pytest.raises(RuntimeError, match="not settled"):
            call()


# ---------------------------------------------------------------- the charge
LOT = lots.Lot(date(2024, 3, 2), next(iter(lots.LINE_OF)), date(2024, 2, 10), "reorder_point")


def loads(account, n=12_000, arrived=date(2024, 3, 20)):
    return [seed_assessment.Load(account, f"O{i}", f"S{i}", date(2024, 3, 15), arrived, 0, ((LOT.sku, 50, 50), ("OTHER", 50, 50)), {LOT.sku: 6.0, "OTHER": 6.0})
            for i in range(n)]


@pytest.fixture
def wrong(on, monkeypatch):
    """Every second order of loads() has its first size from the wrong lot."""
    monkeypatch.setattr(lots, "_WALKED", lots.Walked({LOT: 100}, {}))
    monkeypatch.setattr(lots, "_FROM", {(f"O{i}", LOT.sku): LOT for i in range(0, 12_000, 2)})
    monkeypatch.setattr(lots, "_CHARGED", {})


def charge_problems(got, account) -> set[str]:
    bad, share = set(), c.A622_START["label_fault"] * (c.A622_LIFT if account in c.A622_LIFTED else 1)
    if any(int(x.order_id[1:]) % 2 or x.sku != LOT.sku for x in got):
        bad.add("a line from a sound lot is charged")
    if abs(len(got) / 6_000 - share) > 0.05:
        bad.add("not A6.22's chance")
    if not 225 < sum(x.amount for x in got) / max(1, len(got)) < 275:       # contract: A10.17's $250
        bad.add("not A10.17's amount")
    if {x.month for x in got} - {"2024-03-01"}:
        bad.add("not in the month it arrived")
    return bad


@pytest.mark.parametrize("account", ["RET-KROGER", "RET-SPROUTS", "DIST-KEHE"])
def test_a_line_from_the_wrong_lot_is_charged_as_a_label_fault(wrong, account):
    got = lots.charges(loads(account), set(), B)
    assert charge_problems(got, account) == set() and {x.field for x in got} == {None}


def test_each_part_of_the_charge_is_seen_to_break(wrong, monkeypatch):
    seen = lambda: charge_problems(lots.charges(loads("RET-KROGER"), set(), B), "RET-KROGER")  # noqa: E731
    with monkeypatch.context() as mp:
        mp.setattr(seed_assessment, "A622_LIFTED", ())
        assert seen() == {"not A6.22's chance"}
    with monkeypatch.context() as mp:
        size = seed_assessment.size
        mp.setattr(seed_assessment, "size", lambda *a: size(*a) * 2)
        assert seen() == {"not A10.17's amount"}
    with monkeypatch.context() as mp:
        mp.setattr(lots, "_FROM", {(f"O{i}", LOT.sku): LOT for i in range(6_000)})
        assert seen() == {"a line from a sound lot is charged"}


def test_a_setup_errors_line_is_not_charged_again_and_a_late_arrival_is_not_charged(wrong):
    some = loads("RET-KROGER")
    everything = {(x.shipment_id, x.sku) for x in lots.charges(some, set(), B)}
    half = set(sorted(everything)[::2])
    assert {(x.shipment_id, x.sku) for x in lots.charges(some, half, B)} == everything - half
    for arrived in (None, inj.LEDGER_END + timedelta(days=1)):
        assert lots.charges(loads("RET-KROGER", arrived=arrived), set(), B) == []


def test_a_load_with_a_misprinted_lot_is_on_the_list_the_partners_own_errors_keep_off(wrong):
    assert lots.happened(loads("RET-KROGER", 10)) == {(f"O{i}", "label_pallet_asn") for i in range(0, 10, 2)}


# ---------------------------------------------------------------- the two seeders, off and on
def label(world, table, misprint):
    return [r for r in world[table] if r["reason"] == "label_fine" and ((r["shipment_id"], r["sku"]) in lots._CHARGED) == misprint]


MAY_MOVE = {f"raw.{ch}_{t}" for ch in ("retailer", "distributor") for t in ("chargebacks", "remittances", "deductions", "disputes", "dispute_evidence")} | {
    "raw.placement_costs", "truth.deduction_errors", "truth.remittance_residual", "truth.payment_carries"}           # the residual: since slice 10. placement_costs: the number of the deduction that took it, and nothing else


#: truth.payment_carries, since a late claim waits for a later payment (2026-12-25): it names deductions by number, and a fine more leaves a payment less room
def test_the_switch_moves_only_the_tables_named_before_the_build(built):
    moved = {t for t in built.off.keys() | built.on.keys() if built.off.get(t) != built.on.get(t)}
    assert set(CHARGEBACKS) <= moved
    assert moved <= MAY_MOVE
    numbered = lambda w: [{k: v for k, v in r.items() if k != "deduction_id"} for r in w["raw.placement_costs"]]  # noqa: E731
    assert numbered(built.on) == numbered(built.off)


def test_the_misprints_charges_are_added_and_no_setup_charge_moves(built):
    strip = lambda rows: sorted(tuple(sorted((k, v or "") for k, v in r.items())) for r in rows)  # noqa: E731
    for table in CHARGEBACKS:
        added = label(built.on, table, True)
        assert added and all(not r.get("triggered_by_field") for r in added)
        assert strip(r for r in built.on[table] if r not in added) == strip(built.off[table])
        assert [r["shipment_id"] for r in built.on[table] if r["reason"] == "label_fine"] == sorted(
            r["shipment_id"] for r in built.on[table] if r["reason"] == "label_fine")         # numbered together, so an id tells neither cause
    assert sum(len(label(built.on, t, True)) for t in CHARGEBACKS) == len(lots._CHARGED)


def test_no_deduction_of_the_type_falls_on_an_order_with_a_misprinted_lot(built):
    """Bucket 3 and a partner's own error would read as the misprint's own charge."""
    orders = {order for order, _ in lots._FROM}
    hit = lambda w: sum(r["order_id"] in orders and r["deduction_type"] == "label_pallet_asn"  # noqa: E731
                        for ch in ("retailer", "distributor") for r in w[f"raw.{ch}_deductions"])
    assert not hit(built.on) and hit(built.off)                  # off, some do: the test can see one


# ---------------------------------------------------------------- the record
def rows_of(built):
    return [(t, i, r["shipment_id"], r["sku"], float(r["amount"])) for t in CHARGEBACKS for i, r in enumerate(built.on[t], 1) if r["reason"] == "label_fine"]


def test_a_charged_lot_is_one_error_of_the_suppliers_and_costs_what_its_lines_were_charged(built):
    got = lots.errors(rows_of(built))
    assert {n.error.entity_id for n in got} == {lots.entity(x) for x in set(lots._CHARGED.values())} and len(got) == len(set(lots._CHARGED.values()))
    for n in got:
        fate = inj.fate(n.error, 0.0, inj.keyed_rng(1))
        inj.check_planted(n.error, fate, n.consequences)
        assert n.error.actor == "supplier" and n.error.actor_detail.startswith("SUP-COPACK") and fate.preventable_by == "none" and fate.resolution != "corrected"
    paid = sum(q.amount for n in got for q in n.consequences)
    assert paid == pytest.approx(sum(amount for *_, shipment, sku, amount in rows_of(built) if (shipment, sku) in lots._CHARGED))
    gone = next(r for r in rows_of(built) if r[2:4] in lots._CHARGED)
    with pytest.raises(RuntimeError, match="not the ones"):
        lots.errors([r for r in rows_of(built) if r != gone])


def test_the_setup_errors_record_leaves_the_misprints_charges_out(wrong, monkeypatch):
    monkeypatch.setattr(seed_item_setup, "CHANNELS", seed_item_setup.CHANNELS[:1])
    monkeypatch.setattr(lots, "_CHARGED", {("S1", LOT.sku): LOT})

    class Cur(Rows):
        execute = lambda self, sql, *_a: setattr(self, "rows", [] if "po_revisions" in sql else [("RET-KROGER", LOT.sku, 1, 250.0, "S1")])  # noqa: E731
    assert not seed_item_setup.read(Cur([]), {})[0]
    monkeypatch.setattr(lots, "_CHARGED", {})
    charged, revised = seed_item_setup.read(Cur([]), {})
    with pytest.raises(RuntimeError, match="no setup error behind it"):
        seed_item_setup.trace({}, charged, revised)


def test_the_record_holds_every_misprinted_lot_charged_or_not_and_prints_no_count(built, monkeypatch, capsys):
    wrote = {}

    class Conn(Rows):
        close = lambda self: None  # noqa: E731
    monkeypatch.setattr(lots.psycopg2, "connect", lambda *_a, **_k: Conn([]))
    monkeypatch.setattr(lots, "populate_truth", lambda _conn, table, columns, rows: wrote.update(table=table, rows=[dict(zip(columns, r)) for r in rows]))
    lots.main()
    assert wrote["table"] == "lot_errors" and len(wrote["rows"]) == len(lots._WRONG) > len(set(lots._CHARGED.values()))
    assert capsys.readouterr().out == "Lot errors recorded.\n"
    ddl = re.search(r"CREATE TABLE truth\.lot_errors \(.*?\n\);", (ROOT / "sql" / "truth_schema.sql").read_text(encoding="utf-8"), re.S)[0]
    assert all(re.search(rf"^ +{name} ", ddl, re.M) for name in lots.COLUMNS)


def test_the_ledger_ids_go_back_on_the_lots(monkeypatch):
    linked = []
    monkeypatch.setattr(lots, "link_truth", lambda _conn, *a: linked.append(a))
    lots.record(None, [(SimpleNamespace(error=SimpleNamespace(entity_id=lots.entity(LOT))), 12)])
    assert linked == [("lot_errors", ("sku", "scheduled_date", "run_reason"), "injection_id", [(LOT.sku, LOT.scheduled, LOT.reason, 12)])]


def test_the_ledger_step_knows_the_stream():
    stream, = [s for s in seed_error_ledger.STREAMS if s.name == lots.STREAM]
    assert stream.named is lots.named and stream.record is lots.record and lots.STREAM in inj.COSTS_FIRST
