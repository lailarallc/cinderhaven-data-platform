"""A4.19's residual as the seeders write it once it is on (plan U11 slice 10; owner queue 20261224-1230), and that no reader takes it for dollars
nobody explained. Fast tier: no database. A failure says which rule broke, never how many dollars. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from fractions import Fraction
from pathlib import Path

import pytest
import yaml

import po_world
import realism_bundle
import residual_terms as rt
import seed_deduction_types as types
import seed_remittance_residual as rr
import tie_out as to
from rate_queries import CHARGEBACK_TYPE

ROOT = Path(__file__).resolve().parents[1]
B = realism_bundle.load()
POOL = B.constant("group10_floors", "A405_SHARE")
CHANNELS = ("retailer", "distributor")


def _build(on: bool) -> tuple[dict, dict]:
    """(tables, {payment: (net, total deducted, trade, chargebacks, residual)})."""
    updates = []
    with pytest.MonkeyPatch.context() as m:
        m.setattr(rr, "RESIDUAL_ON", on)
        world = po_world.build(m, updates)
    return world, {r[-1]: tuple(Fraction(str(x)) for x in r[:-1]) for sql, rows in updates if "_remittances " in sql for r in rows}


@pytest.fixture(scope="module")
def on():
    return _build(True)


@pytest.fixture(scope="module")
def off():
    return _build(False)


def _lines(world) -> list[tuple]:
    """(id, account, payment, type, $, day), the deduction tables' own."""
    return [(d["deduction_id"], d[f"{ch}_id"], d["remittance_id"], d["deduction_type"], Fraction(d["amount"]), date.fromisoformat(d["deduction_date"]))
            for ch in CHANNELS for d in world[f"raw.{ch}_deductions"]]


def _payments(world, done) -> list[rt.Payment]:
    chance, lines, untyped = types.chances(B), defaultdict(Fraction), defaultdict(Fraction)
    for i, account, payment, kind, amount, _ in _lines(world):
        if kind in POOL:
            lines[payment] += amount
            untyped[payment] += amount * types.arrives_untyped(i, kind, chance[account], POOL)
    return [rt.Payment(r["remittance_id"], Fraction(r["gross_amount"]), lines[r["remittance_id"]] + done[r["remittance_id"]][3],
                       done[r["remittance_id"]][4], untyped[r["remittance_id"]]) for ch in CHANNELS for r in world[f"raw.{ch}_remittances"]]


# ---------------------------------------------------------------- the row, and the made-up payment
def test_the_switch_is_off_and_the_numbers_are_the_rows():
    assert rr.RESIDUAL_ON is False
    assert rt.band() == tuple(Fraction(str(x)) for x in (round(rr.REMITTANCE_RESIDUAL_TARGET - rr.ROOM, 4), round(rr.REMITTANCE_RESIDUAL_TARGET + rr.ROOM, 4)))
    assert rr.FINE_TYPE == CHARGEBACK_TYPE, "a fine counts under another type than the pool's own reading"


def _one(monkeypatch, deductions, fines=(), gross=10_000.0, untyped=()):
    monkeypatch.setattr(rr, "arrives_untyped", lambda i, *_: i in untyped)
    out, truth = rr.lumps([("R1", "RET-KROGER", "2024-03-01", gross)], [(i, "RET-KROGER", "R1", kind, v) for i, kind, v in deductions],
                          [("RET-KROGER", "2024-03-01", reason, v) for reason, v in fines], B)
    return out["R1"], {kind: v for _, kind, v in truth}


def test_the_untyped_lines_are_typed_first_and_the_rest_is_pro_rata(monkeypatch):
    monkeypatch.setattr(rr, "drawn", lambda *_: 20_000)
    lines = [("a", "other", 60.0), ("b", "short_ship", 40.0), ("c", "short_ship", 200.0), ("d", "pricing_error", 100.0), ("x", "promo_billback", 900.0)]
    lump, truth = _one(monkeypatch, lines, [("asn_fine", 100.0)], untyped=("a", "b"))
    assert lump == 200 and truth == {"other": 60, "short_ship": 90, "pricing_error": 25, "label_pallet_asn": 25}


def test_the_floor_the_ceiling_and_a_payment_with_nothing(monkeypatch):
    lines = [("a", "spoilage_shortdated", 300.0), ("b", "short_ship", 500.0)]
    assert _one(monkeypatch, lines, untyped=("a",)) == (300, {"spoilage_shortdated": 300}), "the untyped lines come to more than the band, and are not the floor"
    assert _one(monkeypatch, [("a", "spoilage_shortdated", 12.0)]) == (12, {"spoilage_shortdated": 12}), "more than the payment has"
    assert _one(monkeypatch, []) == (0, {})
    assert 150 <= _one(monkeypatch, lines)[0] <= 250


def test_the_cents_left_over_are_all_placed():
    got = rr.pro_rata(100, {"a": 1, "b": 1, "c": 1})
    assert sum(got.values()) == 100 and sorted(got.values()) == [33, 33, 34]


# ---------------------------------------------------------------- both seeders, the switch on
def test_every_payment_holds_the_rows_rules_and_the_total_is_in_the_band(on):
    assert rt.problems(_payments(*on), rt.band()) == []


def test_the_three_stages_nest_on_what_raw_shows(on):
    """`other`, inside what raw shows arriving untyped, inside the lump: by a reader's own eyes."""
    world, done = on
    seen = [(i, a, k, float(v), day) for i, a, _, k, v, day in _lines(world)]
    named, shown = {r[0] for r in types.plan(seen, B)}, defaultdict(Fraction)
    for i, _, payment, kind, amount, _ in _lines(world):
        if i in named or kind == types.NEVER_NAMED:
            shown[payment] += amount
    assert any(shown.values()) and all(done[p][4] >= v for p, v in shown.items() if p in done), "a payment explains a line raw calls untyped"


def test_a_payment_loses_its_lines_its_fines_and_its_trade_and_nothing_else(on):
    world, done = on
    lines = defaultdict(Fraction)
    for _, _, payment, _, amount, _ in _lines(world):
        lines[payment] += amount
    for ch in CHANNELS:
        for r in world[f"raw.{ch}_remittances"]:
            net, total, trade, fines, _ = done[r["remittance_id"]]
            assert abs(total - lines[r["remittance_id"]] - trade - fines) <= Fraction(1, 100), "something is taken beside the lines"
            assert abs(Fraction(r["gross_amount"]) - total - net) <= Fraction(1, 100), "the net is not what is left"


def test_only_the_payments_move_and_only_by_the_old_residual(on, off):
    """The hold line: inside A9.02, adds nothing. Every net goes up by what main put on top, but where trade had been cut to keep a net at nothing."""
    (tables, now), (before, then) = on, off
    assert set(tables) - set(before) == {f"truth.{rr.TRUTH_TABLE}"} and all(tables[t] == rows for t, rows in before.items()), "another table moved"
    for p, (net, total, trade, fines, _) in then.items():
        assert now[p][3] == fines and now[p][2] >= trade
        assert abs(now[p][0] - net - (total - now[p][1])) <= Fraction(1, 100) and now[p][0] >= net
        assert net == 0 or abs(now[p][0] - net - then[p][4]) <= Fraction(1, 100), "a net moved by another amount"


def test_truth_adds_up_to_the_lump_and_has_the_untyped_lines_whole(on):
    world, done = on
    chance, split, floor = types.chances(B), defaultdict(Fraction), defaultdict(Fraction)
    for r in world[f"truth.{rr.TRUTH_TABLE}"]:
        assert r["deduction_type"] in POOL and r["amount"] > 0
        split[r["remittance_id"], r["deduction_type"]] += Fraction(str(r["amount"]))
    for i, account, payment, kind, amount, _ in _lines(world):
        if payment and types.arrives_untyped(i, kind, chance[account], POOL):
            floor[payment, kind] += amount
    total = defaultdict(Fraction)
    for (p, _), v in split.items():
        total[p] += v
    assert all(total[p] == row[4] for p, row in done.items()), "truth's rows do not add up to the payment's lump"
    assert all(split[k] >= v for k, v in floor.items()), "an untyped line is not in the lump under its own type"


def test_no_row_of_raw_says_which_lines_are_in_the_lump():
    ddl = (ROOT / "sql/raw_schema.sql").read_text(encoding="utf-8")
    for table in ("retailer_deductions", "distributor_deductions", "retailer_chargebacks", "distributor_chargebacks", "deduction_type_changes"):
        assert not re.search("residual|lump|unexplained", ddl.split(f"CREATE TABLE raw.{table} (")[1].split("\n);")[0]), table
    assert re.search(r"a part of the payment's deduction lines and chargebacks, never added to them", ddl)


# ---------------------------------------------------------------- no reader takes the lump for dollars nobody explained
def test_a10_13s_tie_out_reads_the_lines_and_would_fail_on_the_lump():
    """Made-up lines: 9% `other`, 3% still untyped on the day, and a lump of 40% of the pool, as A4.19 implies."""
    end, later, march = date(2025, 12, 31), date(2026, 2, 28), date(2025, 3, 5)
    lines = [("other", 90, march, None), ("short_ship", 30, end, later), ("short_ship", 170, march, date(2025, 6, 30)), ("spoilage_shortdated", 710, march, None),
             ("promo_billback", 5000, march, None)]
    row = next(" ".join(r["value"].split()) for r in yaml.safe_load((realism_bundle.VENDOR / "anchors.yml").read_text(encoding="utf-8")) if r["anchor_id"] == "A10.13")
    assert f"to within {100 * to.tolerance(B):.2f}% OF POOL DOLLARS" in row
    assert to.unexplained(lines, end, POOL) == pytest.approx(.12) and to.ties_out(lines, end, B)
    assert not to.ties_out([*lines, ("other", 10, march, None)], end, B), "a pool over the tolerance passes"
    assert "timing_residual" not in to.LINES_SQL and "remittances" not in to.LINES_SQL
    lump = [("other", 400, march, None), ("spoilage_shortdated", 600, march, None)]      # the plant: the lump read as what nobody explained
    assert not to.ties_out(lump, end, B)


def _totals(world, done, ch, account) -> dict[str, float]:
    """The marts' own totals for an account, every payment made: what was invoiced is what the payments are struck on."""
    mine = [r for r in world[f"raw.{ch}_remittances"] if r[f"{ch}_id"] == account]
    paid = [done[r["remittance_id"]] for r in mine]
    gross = sum(Fraction(r["gross_amount"]) for r in mine)
    lines = sum(v for _, a, p, _, v, _ in _lines(world) if a == account and p)
    return {"total_invoiced_value": gross, "total_remittance_gross": gross, "total_remittance_net": sum(p[0] for p in paid), "total_remittance_deductions": sum(p[1] for p in paid),
            "total_trade_taken": sum(p[2] for p in paid), "total_chargeback_amount": sum(p[3] for p in paid), "total_deduction_amount": lines,
            "total_timing_residual": sum(p[4] for p in paid)}


@pytest.mark.parametrize("ch", CHANNELS)
def test_neither_mart_reads_the_lump_as_a_gap(on, off, ch):
    """Both of a mart's differences come out at the dollars it names, with nothing left. On main's residual, on top, the same arithmetic leaves it."""
    mart = (to.MARTS / f"mart_{ch}_reconciliation.sql").read_text(encoding="utf-8")
    beside, gap = to.formula(mart, "remittance_vs_deduction_diff"), to.formula(mart, "net_reconciliation_gap")
    assert "residual" not in beside + gap and mart.count("timing_residual") == 4, "another line of the mart reads the lump"
    for account in sorted({r[f"{ch}_id"] for r in on[0][f"raw.{ch}_remittances"]}):
        v, cent = _totals(*on, ch, account), Fraction(len(on[1]), 100)
        assert v["total_timing_residual"] > 10 * cent
        assert abs(to.worked(beside, v) - v["total_trade_taken"] - v["total_chargeback_amount"]) <= cent
        assert abs(to.worked(gap, v)) <= cent
        for planted, clean in ((f"{beside} - coalesce(rt.total_timing_residual, 0)", v["total_trade_taken"] + v["total_chargeback_amount"]),
                               (f"{gap} - coalesce(rt.total_timing_residual, 0)", 0)):
            assert abs(to.worked(planted, v) - clean) > cent, "the plant, a mart that takes the lump off again, passes"
        old = _totals(*off, ch, account)
        assert abs(to.worked(gap, old) - old["total_timing_residual"]) <= cent
