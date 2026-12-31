"""The last ledger step, without a database (plan U11; owner queue 20261223-1700). Every error here is invented."""
from __future__ import annotations

import re
import sys
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))
import r7_ledger_check  # noqa: E402
import seed_assessment  # noqa: E402
import seed_dtc  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_error_ledger as last  # noqa: E402
import seed_item_setup  # noqa: E402
import seed_lot_errors  # noqa: E402
import seed_over_ship  # noqa: E402
import seed_case_pack  # noqa: E402
import seed_price_inversion  # noqa: E402
import seed_retailer  # noqa: E402
from test_error_injection import FULL, error, fate, many  # noqa: E402

B = seed_retailer.realism_bundle.load()
ALIKE = [error(i, stream="alike") for i in range(12)]            # one cost: refused alone
MIXED = [replace(e, stream="mixed") for e in many(400)]


def named(errors):
    return [inj.Named(e, (inj.Consequence("raw.t", {"id": e.entity_id}, e.cost),)) for e in errors]


@pytest.fixture
def world(monkeypatch):
    """The step on two invented streams; what it did, in order."""
    did = []
    monkeypatch.setattr(inj, "STREAMS", ("alike", "mixed"))
    draw = inj.draw
    monkeypatch.setattr(inj, "draw", lambda errors: did.append(("draw", len(errors))) or draw(errors))
    monkeypatch.setattr(inj, "write", lambda _conn, planted: did.append(("write", planted)) or list(range(100, 100 + len(planted))))
    return did


def streams(did, **alike):
    note = lambda name: lambda _conn, ids: did.append((name, ids))  # noqa: E731
    return (last.Stream("alike", lambda _c: named(ALIKE), **{"record": note("alike"), **alike}),
            last.Stream("mixed", lambda _c: named(MIXED), record=note("mixed")))


def test_every_stream_is_solved_in_one_draw_and_written_in_one_write(world):
    last.run(None, streams(world))
    assert [step for step, _ in world] == ["draw", "write", "alike", "mixed"]
    assert world[0][1] == len(ALIKE) + len(MIXED)
    (_, planted), (_, a), (_, m) = world[1:]
    assert [e for e, *_ in planted] == ALIKE + MIXED
    assert [i for _, i in a + m] == list(range(100, 100 + len(planted))) and [n.error for n, _ in a + m] == ALIKE + MIXED


def test_a_batch_refused_alone_passes_in_the_whole_ledger(world):
    with pytest.raises(ValueError, match="too alike"):
        inj.draw(ALIKE)
    last.run(None, streams(world))


def test_a_stream_whose_fate_decides_what_raw_holds_writes_after_the_solve(world):
    """Its corrected errors cost nothing in raw, and it learns which they are before it writes a row."""
    wrote = []

    def settle(_conn, drawn):
        assert [step for step, _ in world] == ["draw"]
        out = []
        for n, f in drawn:
            if f.resolution == "corrected":
                out.append((f, []))
            else:
                wrote.append(n.error.entity_id)
                out.append((f, n.consequences))
        return out
    last.run(None, streams(world, settle=settle))
    planted = world[1][1][:len(ALIKE)]
    assert wrote == [e.entity_id for e, f, _ in planted if f.resolution != "corrected"]
    for e, f, rows in planted:
        inj.check_planted(e, f, rows)


def test_a_settle_that_loses_an_error_is_refused(world):
    with pytest.raises(ValueError):
        last.run(None, streams(world, settle=lambda _c, drawn: last.as_written(_c, drawn)[1:]))
    assert "write" not in [step for step, _ in world]


def test_a_partial_ledger_or_a_wrong_name_is_refused(world):
    with pytest.raises(RuntimeError, match="every stream or not at all"):
        last.run(None, streams(world)[:1])
    swapped = (last.Stream("alike", lambda _c: named(MIXED)), last.Stream("mixed", lambda _c: named(ALIKE)))
    with pytest.raises(RuntimeError, match="another stream's name"):
        last.run(None, swapped)
    assert world == []


def test_errors_already_in_the_ledger_are_solved_with_the_rest_and_not_written_again(world, monkeypatch):
    """U9's stale-price entries: they make the others hide less, and gain no row, no event and no id."""
    monkeypatch.setattr(inj, "STREAMS", ("alike", "mixed", "stale"))
    stale = [error(i, stream="stale", cost=500.0, always_hidden=True) for i in range(9)]
    nothing = lambda *_a: pytest.fail("a stream already in the ledger was settled or recorded")  # noqa: E731
    in_ledger = last.Stream("stale", lambda _c: [inj.Named(e) for e in stale], settle=nothing, record=nothing, in_ledger=True)
    first, *others = streams(world)
    last.run(None, (first, in_ledger, *others))                       # between two streams, so a slipped fate would show
    assert world[0] == ("draw", len(ALIKE) + 9 + len(MIXED))
    planted = world[1][1]
    assert [e for e, *_ in planted] == ALIKE + MIXED
    alone = inj.draw(ALIKE + stale + MIXED)
    assert [f for _, f, _ in planted] == alone[:len(ALIKE)] + alone[len(ALIKE) + 9:]


def test_an_error_already_in_the_ledger_has_no_fate_left_to_draw(world):
    first, second = streams(world)
    with pytest.raises(RuntimeError, match="still to be drawn"):
        last.run(None, (replace(first, in_ledger=True), second))
    assert world == []


class Rows:
    """A connection whose query returns these rows."""
    def __init__(self, rows):
        self.rows = rows
    cursor = lambda self: self  # noqa: E731
    __enter__ = lambda self: self  # noqa: E731
    __exit__ = lambda self, *_a: None  # noqa: E731
    execute = lambda self, *_a: None  # noqa: E731
    fetchall = lambda self: self.rows  # noqa: E731


def test_a_stale_file_entry_is_one_error_always_hidden_at_the_control_its_rows_name():
    from decimal import Decimal
    (n,) = seed_retailer.named_stale(Rows([("stale_price_own_file|S|2024-Q1", date(2024, 1, 5), Decimal("4000.10"))]))
    assert n.error.always_hidden and n.error.cost == 4000.10 and n.consequences == ()
    inj.check_error(n.error)
    drawn = inj.fate(n.error, 1.0, inj.keyed_rng(1))
    b = seed_retailer.realism_bundle.load().constant("group10_floors", "A613_RATE")
    assert (drawn.preventable_by, drawn.cost_if_caught, drawn.benchmark_detection_rate) == (
        "price_book_governance", seed_retailer.A612_CAUGHT["pricing_at_order"], b["price_book_governance"])      # as its rows say


# ---------------------------------------------------------------- the ledger's counts: errors, not rows
def ledger_row(i, key=None, impact=10.0, day=date(2024, 5, 1), detected=date(2024, 6, 1), resolution="corrected_after_consequence", **kw):
    return r7_ledger_check.Row(f"L{i}", "injected_error", day, detected, impact, kw.pop("favors", "cinderhaven"),
                               (("quarter", "2024-Q2"),) if key else (("quarter", "2024-Q3"),), "none", 1.0, 0.0, resolution=resolution, error_key=key, **kw)


#: one entry of 60 lines and 9 errors of one row
ENTRY = [ledger_row(i, "entry", day=date(2024, 4, 1 + i % 28), detected=None, resolution="undetected") for i in range(60)]
SINGLES = [ledger_row(100 + i) for i in range(9)]
LEDGER = ENTRY + SINGLES


def test_one_entry_of_sixty_lines_and_nine_errors_are_ten_errors():
    r7 = r7_ledger_check
    got = r7.scored(LEDGER)
    assert len(got) == 10 and len(r7.injected(LEDGER)) == 69
    assert got[0].financial_impact == 600.0 and got[0].injected_date == date(2024, 4, 1)


def test_each_count_reads_errors_and_each_dollar_measure_reads_every_row():
    r7, partner = r7_ledger_check, [replace(r, favors="partner") for r in SINGLES[:3]]
    assert r7.undetected_share(LEDGER, lambda _r: False) == (1 / 10, 600 / 690)                                  # A6.07
    assert r7.favor_ratio(ENTRY + SINGLES[3:] + partner) == ((600 + 60) / 30, 7 / 3)                              # A6.08
    assert r7.resolution_mix(LEDGER) == {"undetected": 1 / 10, "corrected_after_consequence": 9 / 10}             # A6.09
    assert r7.budget(LEDGER, {2024: 6900.0}) == {2024: 0.1}                                                       # A6.11
    assert r7.spreads(LEDGER, {("quarter", "2024-Q2"): 100, ("quarter", "2024-Q3"): 100}) == {"quarter": 9.0}     # A6.16


def test_repeats_count_errors_on_both_sides():
    """A6.17: an error found and left uncorrected that struck again in time, whatever its rows or its repeat's."""
    share, slip = r7_ledger_check.repeat_share, dict(error_type="over_ship")
    found = [replace(r, detected_date=date(2024, 6, 1), resolution="corrected_after_consequence", **slip) for r in ENTRY]
    singles = [replace(r, **slip) for r in SINGLES]
    again = [ledger_row(200 + i, "again", day=date(2024, 7, 1), detected=None, resolution="undetected", recurrence_of="L100", **slip) for i in range(60)]
    assert share(found + singles + again, 90) == 1 / 10
    assert share(found + singles + [replace(r, recurrence_of="L7") for r in again], 90) == 1 / 10                  # a repeat of the entry
    assert share(found + singles + [replace(r, injected_date=date(2024, 12, 1)) for r in again], 90) == 0
    fixed = [replace(singles[0], resolution="corrected"), *singles[1:]]
    assert share(found + fixed + again, 90) == 0
    others = [ledger_row(300, error_type="asn_error"), ledger_row(301, error_type="item_setup")]
    assert share(found + singles + again + others, 90) == 1 / 10                                                 # the kinds that are out
    with pytest.raises(ValueError, match="undefined"):
        share(others, 90)


def test_a_setup_error_strikes_again_on_a_later_load_while_its_file_is_wrong():
    share, d = r7_ledger_check.charged_again, lambda n: date(2024, 1, 1) + timedelta(days=n)
    before, on, inside, after = ((d(100), d(400), [d(n)]) for n in (50, 100, 190, 191))
    assert [share([x], 90) for x in (before, on, inside, after)] == [0, 0, 1, 0]
    assert share([before, inside, (None, d(400), [d(110)]), (d(100), d(90), [d(50)])], 90) == 1 / 3               # never found: in neither side
    with pytest.raises(ValueError, match="put right"):
        share([(d(100), d(120), [d(130)])], 90)
    with pytest.raises(ValueError, match="undefined"):
        share([(None, d(400), [])], 90)


def test_what_repeats_should_read_was_worked_out_for_the_kinds_the_ruler_counts():
    import json
    want = json.loads((Path(__file__).parent / "fixtures" / "repeat_expectation.json").read_text(encoding="utf-8"))
    assert set(want) == {*r7_ledger_check.REPEATS_PLANTED, "at partners", "at small shops", "both planted", "item_setup"}
    assert all(0 < v["share"] < 1 and v["found"] > 0 for v in want.values())


def test_no_line_hides_behind_its_entry():
    r7 = r7_ledger_check
    ids = {r.ledger_id for r in LEDGER}
    assert r7.orphans(LEDGER, ids - {"L59"}) == ["L59: no queryable consequence"]
    assert r7.r10_columns([*LEDGER[:59], replace(LEDGER[59], preventable_by=None), *SINGLES]) == ["L59: no preventable_by"]
    assert len(r7.unreconciled(LEDGER, {i: 10.0 for i in ids - {"L59"}})) == 1


def test_rows_of_one_error_that_disagree_are_refused():
    with pytest.raises(ValueError, match="rows of one error disagree"):
        r7_ledger_check.scored([*ENTRY, replace(ENTRY[0], ledger_id="L60", detected_date=date(2024, 6, 1))])


def test_the_streams_here_are_the_frames():
    assert tuple(s.name for s in last.STREAMS) == inj.STREAMS


def test_the_step_is_on_and_owed_no_more_and_off_it_opens_nothing(monkeypatch, capsys):
    owed = any("LEDGER_ON" in line for line in r7_ledger_check.OWED_BY_U11)
    assert owed != inj.LEDGER_ON, "the owed line and the switch change together"
    monkeypatch.setattr(inj, "LEDGER_ON", False)
    monkeypatch.setattr(last.psycopg2, "connect", lambda *_a, **_k: pytest.fail("it opened a connection"))
    last.main()
    assert "nothing written" in capsys.readouterr().out


def test_the_step_stays_off_in_the_pre_injection_world(monkeypatch):
    monkeypatch.setattr(inj, "LEDGER_ON", True)
    monkeypatch.setenv(inj.WORLD_VAR, "pre_injection")
    monkeypatch.setattr(last.psycopg2, "connect", lambda *_a, **_k: pytest.fail("it opened a connection"))
    last.main()


# ---------------------------------------------------------------- one end for every stream (owner queue 20261223-1530)
NEW_YEAR = date(2026, 1, 1)


def _over_ship(day):
    from seed_po_revisions import Line, Order
    b, line = seed_retailer.realism_bundle.load(), Line(seed_retailer.ALL_SKUS[0]["sku"], 48, 500)
    line.current = line.original = 48
    made = seed_over_ship.candidates([("small", "SAO-000001", Order(date(2025, 12, 20), 1, [line], transit=1, requested=day, ship=day, arrives=day))], b)
    return made, made


def _item_setup(day):
    made = inj.setups({"DIST-KEHE": {"a size": day}})
    wrong = {(a, sku): inj.SetupError(a, sku, live, ("dimensions",), date(2026, 6, 1)) for a, sku, live in made}
    lines = {f"S{i}": [("a size", 12, 12)] for i in range(400)}
    return made, seed_item_setup.charges(wrong, {f"O{i}": "DIST-KEHE" for i in range(400)}, [(s, f"O{s[1:]}", day, day) for s in lines], lines,
                                         seed_retailer.realism_bundle.load(), {f"O{i}": f"O{i}" for i in range(400)})


def _stale(day):
    """Every size on one PO, every quarter of the window stale: what the lines underbill is the charge."""
    skus = [p["sku"] for p in seed_retailer.ALL_SKUS]
    lines = [("O1", s, 12, seed_retailer.wholesale_price("RET-KROGER", s, day), 0.0) for s in skus]
    _, out, ledger = seed_retailer.stale_price_own_file([("O1", "RET-KROGER", None, str(day), None, None, 0.0)], lines)
    return ledger, [a for a, b in zip(out, lines) if a[3] != b[3]]


def _loads(day, account="RET-WALMART", shipped=None):
    return [seed_assessment.Load(account, f"O{i}", f"S{i}", shipped or day, day, 2, (("A", 50, 50),), {"A": 6.0}) for i in range(3000)]


def _fined(fines):
    return [seed_assessment.fine_error(f.reason, f.load.shipment_id, f.amount, f.load.shipped, f.load.arrived, name=f.load.drawn_on) for f in fines], fines


def _late_load(day):
    return _fined(seed_assessment.late_fines(_loads(day), B))


def _ship_notice(day):
    return _fined(seed_assessment.notice_fines(_loads(day), {f"S{i}" for i in range(3000)}, B))


def _partner_deduction(day):
    """Shipped three weeks before, so that some deductions still fall inside the ledger's days."""
    found = seed_assessment.miscounts(_loads(day, shipped=day - timedelta(days=21)), "retailer", B)
    return found, [c for c in found if c.amount]


def _wrong_tier(day):
    """The error is the price keyed on a PO of `day`; the lines it moved are the charge."""
    skus = [p["sku"] for p in seed_retailer.ALL_SKUS if p["pack_format"] != "club"]
    orders = [(f"O{i}", "RET-SPROUTS", None, str(day), None, None, 0.0) for i in range(300)]
    lines = [(o[0], s, 12, seed_retailer.wholesale_price("RET-SPROUTS", s, day), 0.0) for o in orders for s in skus]
    wrong = seed_assessment.wrong_tiers(orders, lines)
    return list(wrong), [a for a, b in zip(seed_assessment.at_keyed_price(orders, lines, wrong)[1], lines) if a[3] != b[3]]


def _stale_file(day):
    """The error is the day of the PO, which is also the day of its load, shipped far enough back for a deduction to follow it."""
    skus = [p["sku"] for p in seed_retailer.ALL_SKUS if p["pack_format"] != "club"][:4]
    loads = [seed_assessment.Load("RET-SPROUTS", f"O{i}", f"S{i}", day - timedelta(days=60), day, 0, tuple((s, 50, 50) for s in skus),
                                  {s: seed_retailer.wholesale_price("RET-SPROUTS", s, day) for s in skus}) for i in range(400)]
    found = seed_assessment.stale_files(loads, {x.order_id: day for x in loads}, B)
    return found, [c for c in found if c.amount]


def _card_dispute(day):
    """Told on `day`, on an order of the month before."""
    found = seed_dtc.lost_disputes([(f"CB-{i}", f"SO-{i}", "fraudulent", day - timedelta(days=30), day, 40.0) for i in range(5)])
    return found, found


def _label_misprint(day):
    """Lots labelled on `day` and on the shelf that day, each filling its own load, every one of them wrong."""
    sku = next(iter(seed_lot_errors.LINE_OF))
    made = [seed_lot_errors.Lot(day, sku, day - timedelta(days=21 + i), "reorder_point") for i in range(300)]
    with pytest.MonkeyPatch.context() as mp:
        for name, value in (("LOT_ERRORS_ON", True), ("A604_MISPRINT", 1.0), ("_WALKED", seed_lot_errors.Walked({}, {})), ("_CHARGED", {})):
            mp.setattr(seed_lot_errors, name, value)
        wrong = seed_lot_errors.misprinted(made)
        mp.setattr(seed_lot_errors, "_FROM", {(f"O{i}", sku): lot for i, lot in enumerate(made)})
        return list(wrong), seed_lot_errors.charges([seed_assessment.Load("RET-WALMART", f"O{i}", f"S{i}", day, day, 0, ((sku, 50, 50),), {sku: 6.0})
                                                     for i in range(len(made))], set(), B)


#: {stream: (day) -> (its errors, its charges or underbilled lines) with everything it can plant falling on `day`}. A new stream adds its own
ON_A_DAY = {"card_dispute": _card_dispute, "over_ship": _over_ship, "item_setup": _item_setup, "stale_price_own_file": _stale, "late_load": _late_load, "ship_notice": _ship_notice,
            "partner_deduction": _partner_deduction, "wrong_tier": _wrong_tier, "stale_price_retailer_file": _stale_file, "label_misprint": _label_misprint}


@pytest.mark.parametrize("stream", [s for s in inj.STREAMS if s not in (seed_price_inversion.STREAM, seed_case_pack.STREAM)])        # a disaster's one error is scripted, on its day
def test_no_stream_plants_an_error_or_a_charge_after_the_ledgers_last_day(stream, monkeypatch):
    monkeypatch.delenv(inj.WORLD_VAR, raising=False)
    monkeypatch.setattr(seed_retailer, "stale_cells", lambda: {(p["sku"], y, q) for p in seed_retailer.ALL_SKUS for y in (2024, 2025) for q in range(1, 5)})
    errors, charged = ON_A_DAY[stream](inj.LEDGER_END)
    assert errors and charged, "the plant shows nothing on the last day, so a clean January says nothing"
    assert ON_A_DAY[stream](NEW_YEAR) == ([], [])


def test_a_charge_is_refused_by_its_events_day():
    inj.check_charge_days("a stream", [date(2023, 1, 1), inj.LEDGER_END])
    inj.check_charge_days("a stream", [])
    with pytest.raises(ValueError, match="^a stream: a charge is written for an event after the ledger's last day$"):
        inj.check_charge_days("a stream", iter([inj.LEDGER_END, NEW_YEAR]))


def test_a_found_error_with_no_known_cost_is_open_in_raw():
    """sql/raw_schema.sql's own table, in sqlite: financial_impact is empty only while resolution is."""
    import sqlite3
    made = re.search(r"CREATE TABLE raw\.error_events \(.*?\n\);", (ROOT / "sql/raw_schema.sql").read_text(encoding="utf-8"), re.S)[0]
    db = sqlite3.connect(":memory:")
    db.execute("ATTACH ':memory:' AS raw")
    db.execute(made)
    add = lambda resolution, dollars: db.execute(  # noqa: E731
        f"INSERT INTO raw.error_events ({', '.join(inj.EVENT_COLUMNS)}) VALUES (NULL, '2025-12-20', 'a', NULL, 'b', 'c', 'd', '2025-12-23', 'e', ?, ?)",
        (resolution, dollars))
    for resolution, dollars in (("written_off", 5.0), ("corrected", 0.0), (None, None), (None, 30.0)):
        add(resolution, dollars)
    with pytest.raises(sqlite3.IntegrityError, match="CHECK"):
        add("corrected_after_consequence", None)


@pytest.mark.parametrize("known, impact", [(0.0, None), (30.0, 30.0)])
def test_the_event_of_a_cost_to_come_holds_what_raw_holds(monkeypatch, known, impact):
    """None of it, then part of it. Truth keeps the whole cost and its resolution."""
    events, truth = [], {}
    monkeypatch.setattr(inj, "STREAMS", ("test",))
    monkeypatch.delenv(inj.WORLD_VAR, raising=False)
    monkeypatch.setattr(inj, "missing_rows", lambda *_a: [])
    monkeypatch.setattr(inj, "next_ids", lambda _cur, _t, _c, n: list(range(1, n + 1)))
    monkeypatch.setattr(inj, "execute_values", lambda _cur, _sql, rows: events.extend(dict(zip(inj.EVENT_COLUMNS, r, strict=True)) for r in rows))
    monkeypatch.setattr(inj, "populate_truth", lambda _conn, table, columns, rows: truth.update({table: [dict(zip(columns, r, strict=True)) for r in rows]}))
    inj.write(Rows([]), [(error(1), fate(), [inj.Consequence("raw.t", {"id": 1}, known), inj.Consequence("raw.t", {"id": 2}, 100.0 - known, not_in_raw="made up")]),
                         (error(2), fate(), FULL)])
    assert [(e["resolution"], e["financial_impact"]) for e in events] == [(None, impact), ("corrected_after_consequence", 100.0)]
    assert [(x["resolution"], x["expected_cost"]) for x in truth["injection_ledger"]] == [("corrected_after_consequence", 100.0)] * 2


SOLVES = re.compile(r"\b(?:inj|injection|seed_error_injection|frame)\.(?:draw|write|hidden_chances)\(|"
                    r"from seed_error_injection import[^\n]*\b(?:draw|write|hidden_chances)\b")


def test_only_the_last_step_solves_or_writes_the_ledger():
    found = {p.name for p in (ROOT / "generation").glob("*.py") if SOLVES.search(p.read_text(encoding="utf-8"))}
    assert found == {"seed_error_ledger.py"}
    assert SOLVES.search("ids = injection.write(conn, batch)") and SOLVES.search("from seed_error_injection import Error, draw")


# ---------------------------------------------------------------- what the frame gained
def test_goods_already_shipped_over_are_never_corrected_first(monkeypatch):
    """Both kinds, kept and returned: the rule reads the stream, not the case."""
    monkeypatch.setattr(inj, "STREAMS", ("over_ship", "mixed"))
    kinds = [replace(e, stream="over_ship", error_type=t, magnitude=m) for e in MIXED[:200] for t, m in (("over_ship", 6), ("over_ship_pack", 66))]
    assert not any(map(inj.can_be_caught_first, kinds))
    got = {f.resolution for f in inj.draw(kinds)}
    assert "corrected" not in got and "corrected_after_consequence" in got
    assert "corrected" in {f.resolution for f in inj.draw(MIXED)}


def test_a_dollar_not_yet_in_raw_is_marked_on_its_row(monkeypatch):
    """A load still out at the window's end: its return freight is next year's, and the shipment line it names carries no such dollar."""
    seen = {}
    monkeypatch.setattr(inj, "STREAMS", ("test",))
    monkeypatch.setattr(inj, "missing_rows", lambda *_a: [])
    monkeypatch.setattr(inj, "next_ids", lambda _cur, _t, _c, n: list(range(1, n + 1)))
    monkeypatch.setattr(inj, "execute_values", lambda *_a, **_k: None)
    monkeypatch.setattr(inj, "populate_truth", lambda _conn, table, columns, rows: seen.update({table: [dict(zip(columns, r, strict=True)) for r in rows]}))

    class Conn:
        cursor = lambda self: self  # noqa: E731
        __enter__ = lambda self: self  # noqa: E731
        __exit__ = lambda self, *_a: None  # noqa: E731
    why = "the load was still out on 2025-12-31: return freight to come, at 2025's rate"
    late = error(1, occurred=date(2025, 12, 20))
    open_ = fate(detected=None, detected_by=None, resolution=None)
    inj.write(Conn(), [(late, open_, [inj.Consequence("raw.retailer_shipment_lines", {"id": 1}, 100.0, not_in_raw=why)]),
                       (error(2), fate(), FULL)])
    assert [r["not_in_raw"] for r in seen["injection_consequences"]] == [why, None, None]
    assert [r["amount"] for r in seen["injection_consequences"]] == [100.0, 60.0, 40.0]
    for reason, first, second in ((why, 0.0, 100.0), ("", 100.0, 0.0)):       # a mark on no dollar, and a mark with no reason
        with pytest.raises(ValueError, match="its reason and its dollars"):
            inj.check_planted(late, open_, [inj.Consequence("raw.t", {"id": 1}, first, not_in_raw=reason),
                                            inj.Consequence("raw.t", {"id": 2}, second)])


# ---------------------------------------------------------------- the own site's lost card disputes (owner, 2026-12-24)
LOST = [(f"CB-{i:05d}", f"SO-{i:07d}", reason, date(2024, 5, 1), date(2024, 6, 1 + i), 30.0 + i)
        for i, reason in enumerate(("fraudulent", "product_not_received", "not_as_described", "subscription_canceled"))]


def test_a_lost_dispute_is_found_by_its_notice_costs_its_order_and_hides_nobody_else(monkeypatch):
    monkeypatch.delenv(inj.WORLD_VAR, raising=False)
    monkeypatch.setattr(inj, "STREAMS", ("mixed", seed_dtc.DISPUTE_STREAM))
    disputes = seed_dtc.lost_disputes(LOST)
    errors = MIXED + [n.error for n in disputes]
    fates = inj.draw(errors)
    assert fates[:len(MIXED)] == inj.draw(MIXED)                                     # A6.07's solve does not see them
    settled = seed_dtc.settle_disputes(None, list(zip(disputes, fates[len(MIXED):], strict=True)))
    for (number, order, reason, _, told, amount), n, (f, rows) in zip(LOST, disputes, settled, strict=True):
        inj.check_planted(n.error, f, rows)
        assert (f.detected, f.detected_by, f.resolution, f.never_detected, f.preventable_by, f.recurs_on) == (told, "consumer", "disputed_lost", False, "none", None)
        assert (n.error.entity_id, n.error.actor_detail, n.error.cost, n.error.cost_borne_by) == (order, reason, amount, "cinderhaven")
        assert [(c.table, c.key, c.amount) for c in rows] == [("raw.shopify_chargebacks", {"chargeback_id": number}, amount)]


def test_a_lost_dispute_is_found_whatever_its_orders_number(monkeypatch):
    """Disaster 2 numbers the site's later orders again. A dispute's draws are keyed on its order's number, and none of them reaches its row."""
    monkeypatch.setattr(inj, "STREAMS", ("mixed", seed_dtc.DISPUTE_STREAM))

    def settled(shift, **changes):
        named = [replace(n, error=replace(n.error, **changes)) for n in seed_dtc.lost_disputes(
            [(f"CB-{i:05d}", f"SO-{i + shift:07d}", "fraudulent", date(2024, 5, 1), date(2024, 6, 1), 30.0) for i in range(60)])]
        fates = inj.draw(MIXED + [n.error for n in named])[len(MIXED):]
        return [f for f, _ in seed_dtc.settle_disputes(None, list(zip(named, fates, strict=True)))]
    assert settled(0) == settled(7) and not any(f.never_detected for f in settled(7))
    loose = dict(announced=False, always_found=None)
    assert settled(0, **loose) != settled(7, **loose)                 # drawn like the others, the number would show


def test_the_share_never_found_is_read_over_both_ledgers():
    """The same hidden errors over those that could go unfound, and over every error: the second is smaller, by the disputes."""
    errors = MIXED + [replace(e, announced=True, always_found=e.occurred) for e in MIXED]
    fates = [fate(never_detected=i < 120) for i in range(len(errors))]
    assert inj.undetected(errors, fates) == (120 / 400, 120 / 800)
    rows = [r7_ledger_check.Row(f"L{i}", r7_ledger_check.SCORED, date(2024, 1, 1), None if i < 120 else date(2024, 2, 1), 10.0, "",
                                resolution="disputed_lost" if i >= 400 else "corrected", error_type="card_dispute" if i >= 400 else "short_ship")
            for i in range(800)]
    assert r7_ledger_check.undetected_share(rows, lambda _r: False) == (0.3, 0.3)
    assert r7_ledger_check.undetected_share(rows, lambda _r: False, whole=True) == (0.15, 0.15)
    assert r7_ledger_check.resolution_mix(rows) == {"corrected": 1.0}


def test_an_announced_error_without_its_day_is_refused(monkeypatch):
    monkeypatch.setattr(inj, "STREAMS", ("test",))
    with pytest.raises(ValueError, match="day of its notice"):
        inj.check_error(error(announced=True))
