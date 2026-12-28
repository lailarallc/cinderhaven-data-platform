"""What a missed target does in the data (A10.02, A10.03, A10.07; ruling 20261225-2130). No database."""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import pytest  # noqa: E402
import realism_bundle  # noqa: E402


class Heard(random.Random):
    """A trial's stream that counts the breaches chain_schedule draws on it: it picks a breach's quarter once, and only then."""
    picked = 0

    def randrange(self, *args):
        self.picked += 1
        return super().randrange(*args)


def breaches_drawn(bundle, trial: int) -> tuple[int, dict]:
    """(the breaches the trial drew in any year, the delists of them that land inside the window)."""
    rng = Heard()
    rng.setstate(bundle.constant("group10_floors", "trial_rng")(trial, "chain").getstate())
    delists = bundle.constant("group11_compliance", "chain_schedule")(rng)
    return rng.picked, delists


def test_the_pinned_trial_drew_no_walmart_breach_in_any_year():
    """Its replay records exits alone, so a breach whose delist falls after 2025-12-31 would not show there."""
    b = realism_bundle.load()
    assert breaches_drawn(b, b.manifest["pinned_trial"]["index"]) == (0, {})


def test_the_count_sees_a_breach_whose_delist_falls_after_the_window():
    """Some other trial draws one: a count that is always 0 would prove nothing."""
    b = realism_bundle.load()
    assert any(n and not out for n, out in (breaches_drawn(b, t) for t in range(1, 500)))


# ---------------------------------------------------------------- the writer, on made-up orders and bills
import dataclasses  # noqa: E402
import datetime as dt  # noqa: E402

import seed_consequences as sq  # noqa: E402
import seed_over_ship as so  # noqa: E402
import survivability_check as sc  # noqa: E402
import survivability_series as ss  # noqa: E402

B = realism_bundle.load()
QUARTERS = [dt.date(y, m, 10) for y in (2023, 2024, 2025) for m in (1, 4, 7, 10)]
RETAILERS = ("RET-WALMART", "RET-KROGER", "RET-WHOLEFOODS", "RET-SPROUTS")


def orders(short: dict) -> list:
    """A line of 1,000 units a quarter at every account with a line, 30 of them cut, or `short`'s {(account, quarter): units cut}."""
    return [(a, day, f"{a} {n}", "S", 1000, short.get((a, n), 30), 0, 0, 0)
            for a in (*RETAILERS, "DIST-UNFI", "DIST-KEHE") for n, day in enumerate(QUARTERS)]


SHIPS = [(a, day, day) for a in RETAILERS for day in QUARTERS]


def chains(short, moves=(), disaster=None):
    return sq.account_chains(B, orders(short), SHIPS, list(moves), disaster or {})


def test_a_sound_world_has_no_chain_and_one_quarter_below_is_no_breach():
    assert chains({}) == [] == chains({("RET-SPROUTS", 5): 150})


def test_two_quarters_below_lead_to_one_review_in_the_half_year_after():
    [(who, metric, start, end, stages, cause)] = chains({("RET-WHOLEFOODS", 7): 150, ("RET-WHOLEFOODS", 8): 150})
    assert (who, metric, start, end, cause) == ("RET-WHOLEFOODS", "fill", dt.date(2024, 10, 1), dt.date(2025, 3, 31), sq.MISSES)
    [(stage, day)] = stages
    assert stage == "delist review" and end < day <= end + dt.timedelta(days=183)


def test_a_breach_the_hold_made_is_the_holds():
    """Undone, one of the two quarters clears the line; undone where neither does, the misses are the cause."""
    short = {("RET-SPROUTS", 7): 150, ("RET-SPROUTS", 8): 150}
    order = "RET-SPROUTS 7"
    assert [c[-1] for c in chains(short, [(order, "S", 100, None)])] == [sq.HOLD]
    assert [c[-1] for c in chains(short, [(order, "S", 10, None)])] == [sq.MISSES]
    # ordered again on the later order: that one was asked for more than it would have been, and still falls short
    assert [c[-1] for c in chains(short, [(order, "S", 10, "RET-SPROUTS 8")])] == [sq.MISSES]


#: Two quarters below at one account, 50 units past the line in each: what is undone in the first, by the hold and by the disaster, and who made the breach.
CAUSES = {"the hold's": (60, 10, sq.HOLD), "the disaster's": (10, 60, sq.DISASTER), "it takes both": (30, 30, sq.BOTH), "either would clear it": (60, 60, sq.BOTH),
          "neither, with both there": (10, 10, sq.MISSES), "nothing to undo": (0, 0, sq.MISSES)}


@pytest.mark.parametrize("held, took, cause", CAUSES.values(), ids=CAUSES)
def test_a_breach_names_what_made_it(held, took, cause):
    order = "RET-SPROUTS 7"
    moves, disaster = [(order, "S", held, None)] * bool(held), {(order, "S"): took} if took else {}
    short = {("RET-SPROUTS", 7): 150, ("RET-SPROUTS", 8): 150}
    assert [c[-1] for c in chains(short, moves, disaster)] == [cause]


def test_what_the_disaster_left_of_a_line_and_never_shipped_is_undone_with_it():
    """The plant ships none of what a cut leaves, so half the miss is a fill failure and no cut."""
    lines = [(a, day, o, s, asked, 30, 120, *rest) if (a, day) in (("RET-SPROUTS", QUARTERS[7]), ("RET-SPROUTS", QUARTERS[8])) else (a, day, o, s, asked, cuts, *more)
             for a, day, o, s, asked, cuts, *more in orders({}) for rest in [more[1:]]]
    found = lambda disaster: [c[-1] for c in sq.account_chains(B, lines, SHIPS, [], disaster)]  # noqa: E731
    assert found({("RET-SPROUTS 7", "S"): 0}) == [sq.DISASTER] and found({}) == [sq.MISSES]


def test_kroger_below_its_line_stops_the_build_whatever_made_it():
    """Naming the disaster does not pass it: it goes to the reviewer with the world's number (ruling 20261226-1730, condition 3)."""
    short = {("RET-KROGER", n): 900 for n in range(12)}
    with pytest.raises(RuntimeError, match="Kroger fill"):
        chains(short, disaster={(f"RET-KROGER {n}", "S"): 900 for n in range(12)})


def test_the_writer_never_tells_a_cut_by_its_reason():
    """raw says allocation_shortage for the hold's cuts and the disaster's alike. The one reason the writer reads is a cancelled order's."""
    source = Path(sq.__file__).read_text(encoding="utf-8")
    assert source.count("reason_code") == 1 and "reason_code <> 'late_cancel'" in source and "allocation_shortage" not in source


def test_a_breach_no_rule_answers_stops_the_build():
    for account in ("RET-WALMART", "DIST-UNFI"):
        short = {(account, n): 300 for n in (7, 8)}
        lines = orders(short) if account == "RET-WALMART" else orders({}) + [
            (account, QUARTERS[7] + dt.timedelta(weeks=w), f"w{w}", "S", 5000, 1500, 0, 0, 0) for w in range(1, 9)]
        with pytest.raises(RuntimeError, match="no rule says what follows"):
            sq.account_chains(B, lines, SHIPS, [], {})
    late = [(a, day, day + dt.timedelta(days=30 * (a == "RET-WALMART" and n in (7, 8)))) for a in RETAILERS for n, day in enumerate(QUARTERS)]
    with pytest.raises(RuntimeError, match="Walmart on-time"):
        sq.account_chains(B, orders({}), late, [], {})


def test_the_writer_and_the_check_read_the_same_periods():
    """Their own arithmetic each: a year, a quarter and a week, at the edges of the window and over a leap day."""
    day = dt.date(2023, 1, 1)
    while day <= dt.date(2025, 12, 31):
        for kind in ("year", "quarter", "week"):
            assert sq.period(day, kind) == ss.period(day, kind)
        day += dt.timedelta(days=1)


BILL = dt.date(2024, 9, 14)      # due October 14, 45 days past on November 28


@pytest.fixture(autouse=True)
def ledger(monkeypatch):
    """A ledger that holds SUP-1 from November 28 to December 1, 2024."""
    monkeypatch.setattr(sq, "holds", lambda b: {"SUP-1": (dt.date(2024, 11, 28), dt.date(2024, 12, 1))})


def supplier(paid, *more):
    due = BILL + dt.timedelta(days=30)
    return sq.supplier_chains(B, [("SUP-1", BILL, due, paid), *more])


def test_a_supplier_goes_through_a10_07s_stages_on_their_days():
    [(who, metric, start, end, stages, cause)] = supplier(dt.date(2024, 12, 1))
    assert (who, metric, start, end) == ("SUP-1", "days past terms", dt.date(2024, 11, 28), dt.date(2024, 11, 30))
    assert stages == [("priority loss", dt.date(2024, 10, 29)), ("late fee", dt.date(2024, 11, 13)),
                      ("credit hold", dt.date(2024, 11, 28)), ("release", dt.date(2024, 12, 1))]


def test_a_bill_a_day_into_the_hold_keeps_the_ledgers_day_and_one_outside_it_stops_the_build():
    """Costing bills by the run: a supplier's own bill may reach the line after the hold starts, never before it or after the release."""
    day, paid = dt.timedelta(days=1), dt.date(2024, 12, 1)
    [chain] = sq.supplier_chains(B, [("SUP-1", BILL + day, BILL + 31 * day, paid)])
    assert chain[2] == dt.date(2024, 11, 29) and dict(chain[4])["credit hold"] == dt.date(2024, 11, 28)
    for bills, words in (([("SUP-1", BILL - day, BILL + 29 * day, paid)], "outside"),                 # past the line a day before the hold
                         ([("SUP-1", BILL, BILL + 30 * day, paid + day)], "outside"),                 # and still past it on the release
                         ([("SUP-2", BILL, BILL + 30 * day, paid)], "outside"),                       # a supplier the ledger does not hold
                         ([("SUP-1", BILL, BILL + 30 * day, BILL + 75 * day)], "no bill")):           # paid the day it would have been 45 past
        with pytest.raises(RuntimeError, match=words):
            sq.supplier_chains(B, bills)


#: A made-up hold with a payment run inside it, December 1: the run pays the oldest bill and leaves the next, which reaches the line on December 12.
LONG = dt.date(2024, 11, 28), dt.date(2024, 12, 16)
FIRST = ("SUP-1", dt.date(2024, 9, 14), dt.date(2024, 10, 14), dt.date(2024, 12, 1))
AGAIN = ("SUP-1", dt.date(2024, 9, 28), dt.date(2024, 10, 28), dt.date(2024, 12, 16))


def test_a_second_crossing_inside_the_hold_gets_its_own_chain_and_the_hold_is_recorded_once(monkeypatch):
    monkeypatch.setattr(sq, "holds", lambda b: {"SUP-1": LONG})
    alone, (first, second) = sq.supplier_chains(B, [FIRST]), sq.supplier_chains(B, [FIRST, AGAIN])
    assert [first] == alone, "the first breach's chain is the one it has with no second"
    assert first[2:4] == (dt.date(2024, 11, 28), dt.date(2024, 11, 30)) and first[5] == sq.CASH
    assert second == ("SUP-1", "days past terms", dt.date(2024, 12, 12), dt.date(2024, 12, 15), [("release", LONG[1])], sq.SAME_HOLD)
    assert [stage for c in (first, second) for stage, _ in c[4]].count("credit hold") == 1


@pytest.mark.parametrize("bill", [
    ("SUP-1", dt.date(2024, 8, 2), dt.date(2024, 9, 1), dt.date(2024, 10, 20)),        # at the line in October, before the hold
    AGAIN[:3] + (dt.date(2024, 12, 17),),                                               # the second crossing, still at the line on the release day
    ("SUP-1", dt.date(2024, 11, 20), dt.date(2024, 12, 20), dt.date(2025, 2, 10))],      # at the line in February, after the release
    ids=["before the hold", "open on the release day", "after the release"])
def test_a_second_crossing_outside_the_hold_still_stops_the_build(monkeypatch, bill):
    monkeypatch.setattr(sq, "holds", lambda b: {"SUP-1": LONG})
    with pytest.raises(RuntimeError, match="outside the ledger's hold"):
        sq.supplier_chains(B, [FIRST, bill])


def test_the_check_catches_a_second_crossing_with_no_chain_of_its_own(monkeypatch):
    """The planted break: with both chains the check passes; with either gone, or one stretched over both breaches, it fails."""
    monkeypatch.setattr(sq, "holds", lambda b: {"SUP-1": LONG})
    line = next(x for x in sc.lines(B) if x.unit == "days")
    line = sc.Line("SUP-1", *sc.astuple_rest(line))
    found = sc.breaches(line, ss.overdue([(who, due, paid) for who, _, due, paid in (FIRST, AGAIN)], ["SUP-1"])["SUP-1"])
    assert len(found) == 2

    def missed(chains):
        return len(sc.unanswered(found, [(r[2], r[4], r[5], r[6], r[8]) for r in sq.chain_rows(chains)]))
    first, second = sq.supplier_chains(B, [FIRST, AGAIN])
    assert [missed(c) for c in ([first, second], [first], [second])] == [0, 1, 1]
    assert missed([first[:3] + (second[3],) + first[4:]]) == 2


def test_cash_in_advance_is_a_stage_only_where_the_next_bill_shows_it():
    after, terms = dt.date(2024, 12, 5), dt.timedelta(days=30)
    for paid, want in ((after, True), (after + terms, False)):
        [chain] = supplier(dt.date(2024, 12, 1), ("SUP-1", after, after + terms, paid))
        assert (("cash in advance", after) in chain[4]) is want


def test_the_writer_stops_at_the_windows_last_day():
    """WINDOW_END is January 2, 2026: two days of a quarter that no breach may be read from."""
    assert sq.LAST_DAY == sc.WINDOW_END == ss.WINDOW[1] < sq.WINDOW_END
    assert max(sq.days_past([(BILL, BILL, None)])) == sq.LAST_DAY


def test_the_checks_supplier_days_are_the_writers_and_no_bill_is_no_days():
    due = BILL + dt.timedelta(days=30)
    got = ss.overdue([("SUP-1", due, dt.date(2024, 12, 1))], ["SUP-1", "SUP-2"])
    assert {d: v for d, _, v in got["SUP-1"]} == sq.days_past([(BILL, due, dt.date(2024, 12, 1))])
    assert {v for *_, v in got["SUP-2"]} == {0} and len(got["SUP-2"]) == 1096


def test_the_rows_answer_the_check():
    """Keyed as the check keys them, one row a stage, and the release is on or after the breach's end."""
    rows = sq.chain_rows(supplier(dt.date(2024, 12, 1)))
    assert [r[:3] for r in rows] == [(1, n, "SUP-1") for n in (1, 2, 3, 4)] and {len(r) for r in rows} == {len(sq.COLUMNS)}
    line = next(x for x in sc.lines(B) if x.unit == "days")
    [breach] = sc.breaches(line, ss.overdue([("SUP-1", BILL + dt.timedelta(days=30), dt.date(2024, 12, 1))], ["SUP-1"])["SUP-1"])
    assert (breach.start, breach.end) == rows[0][5:7] and max(r[8] for r in rows) >= breach.end


def test_the_writer_writes_truth_alone():
    source = Path(sq.__file__).read_text(encoding="utf-8").upper()
    assert not any(f"{verb} " in source.replace("\"", " ") for verb in ("INSERT INTO", "UPDATE RAW", "DELETE FROM", "TRUNCATE", "ALTER TABLE"))


def test_the_writer_writes_one_truth_table():
    source = Path(sq.__file__).read_text(encoding="utf-8")
    assert source.count("populate_truth(") == 1 == source.count('populate_truth(conn, "consequence_chains"')


# ---------------------------------------------------------------- the clubs' sell-through (ruling 20261227-0600)
DAY, WEEK, AFTER = dt.timedelta(days=1), dt.timedelta(weeks=1), dt.date(2026, 1, 1)
SATURDAYS = [ss.CLUB_OPENS + 6 * DAY + n * WEEK for n in range(39)]


def costco() -> list:
    import seed_orders
    return [po for v in seed_orders.schedule(None, "Costco", B).values() for po in v]


def test_a_depot_is_every_fourth_po_as_the_schedule_deals_them():
    pos = costco()
    assert len(pos) == 36 and [po.ship_to for po in pos] == [i % 4 for i in range(36)]
    got = ss.by_depot([(i, po.arrives, 1) for i, po in enumerate(pos)], 4)
    assert [sorted(d) for d in got] == [[po.arrives for po in pos if po.ship_to == j] for j in range(4)]


def test_a_po_that_never_arrives_keeps_its_place_and_two_arrivals_on_a_day_are_one():
    day = ss.CLUB_OPENS
    pos = [("A", day, 5), ("B", day, 7), ("C", None, 9), ("D", day + 3 * DAY, 0), ("E", day, 1), ("F", AFTER, 4)]
    assert ss.by_depot(pos, 2) == [{day: 6}, {day: 7}]


def test_a_steady_seller_at_four_staggered_depots_reads_ten_weeks_of_twelve():
    """Ten units a day, and each delivery holds its depot's quarter of the days it serves from the clubs' first."""
    pos = costco()
    after = lambda i: next((po.arrives for po in pos[i + 1:] if po.ship_to == pos[i].ship_to), AFTER)  # noqa: E731
    came = [(i, po.arrives, 2.5 * (after(i) - max(po.arrives, ss.CLUB_OPENS)).days) for i, po in enumerate(pos)]
    got = ss.rotations(ss.by_depot(came, 4), [(w, 70) for w in SATURDAYS])
    assert [round(v, 6) for *_, v in got] == [round(100 * 10 / 12, 6)] * 3
    assert [(a, b) for a, b, _ in got] == [(ss.CLUB_OPENS + 12 * k * WEEK, SATURDAYS[12 * k + 9]) for k in range(3)]


def test_a_delivery_is_shared_over_the_rotations_whose_days_it_serves():
    opens = ss.CLUB_OPENS
    depots = [{opens - 9 * DAY: 100, opens + 6 * WEEK: 200, opens + 18 * WEEK: 0.5}]      # the second serves six weeks of each of two rotations
    first = ss.rotations(depots, [(w, 10) for w in SATURDAYS])[0]
    assert first[2] == pytest.approx(100 * 100 / (100 + 100))


def test_a_rotation_that_sells_nothing_is_still_judged():
    """The three are the calendar's, not the sales': clubs that stop selling in September still have a third rotation, and it reads 0."""
    sold = [(w, 70 if i < 24 else 0) for i, w in enumerate(SATURDAYS)]
    assert [round(v) for *_, v in ss.rotations([{ss.CLUB_OPENS: 3000}], sold)][2:] == [0]
    assert [v for *_, v in ss.rotations([{}], [])] == [0, 0, 0]


@pytest.mark.parametrize("sold,arrives,reads", [(50, 0, 100 * 500 / 840), (70, 5, 100 * 350 / 840)], ids=["slow", "late, and the goods pile up"])
def test_a_slow_rotation_and_a_late_delivery_breach_the_rows_line(sold, arrives, reads):
    opens = ss.CLUB_OPENS
    depots = [{opens + arrives * WEEK: 840, opens + 12 * WEEK: 840, opens + 24 * WEEK: 1100}]
    got = ss.rotations(depots, [(w, sold if i < 12 else 70) for i, w in enumerate(SATURDAYS) if i >= arrives])
    line = next(x for x in sc.lines(B) if x.duration == "by week 10")
    assert got[0][2] == pytest.approx(reads)
    assert [b.start for b in sc.breaches(line, got)] == [opens]


# ---------------------------------------------------------------- loads that Costco sends back (U11; ruling 20261227-0600's addition)
def club_row(order, day, units, over=0, back=0) -> tuple:
    sku = next(p["sku"] for p in so.ALL_PRODUCTS if p["pack_format"] == "club")
    return order, sku, day, day, units, over, back


def test_only_what_went_back_comes_off_a_delivery_and_one_sent_back_whole_takes_no_days():
    day, case = ss.CLUB_OPENS, so.PRODUCT[club_row("A", None, 0)[1]]["case_pack_qty"]
    rows = [club_row("A", day, 100 * case, 40 * case, 40 * case), club_row("B", day + WEEK, 30 * case, 30 * case, 30 * case),
            club_row("C", day + 2 * WEEK, 50 * case, case, 0), club_row("D", day + 3 * WEEK, 80 * case, 20 * case, 0), ("E", None, None, None, 0, 0, 0)]
    got = ss.to_sell(rows)
    assert got == [("A", day, 60 * case), ("B", day + WEEK, 0), ("C", day + 2 * WEEK, 50 * case), ("D", day + 3 * WEEK, 60 * case), ("E", None, 0)]
    assert ss.by_depot(got, 1) == [{day: 60 * case, day + 2 * WEEK: 50 * case, day + 3 * WEEK: 60 * case}]
    assert ss.by_depot(got, 4)[1] == {} and ss.by_depot(got, 4)[2] == {day + 2 * WEEK: 50 * case}      # B keeps its place


def test_the_check_takes_off_the_units_the_clubs_stock_step_does(monkeypatch):
    """seed_club_stock takes off seed_over_ship.refused's units; the check reads raw, where what is back is raw.wholesale_returns' and what is still out is not."""
    from types import SimpleNamespace
    sku, case = club_row("A", None, 0)[1], so.PRODUCT[club_row("A", None, 0)[1]]["case_pack_qty"]
    sent = {("RO-1", sku): 12 * case, ("RO-2", sku): 9 * case, ("RO-3", sku): case}         # back, still out at the window's end, one case kept
    monkeypatch.setattr(so, "ON", True)
    monkeypatch.delenv(so.seed_error_injection.WORLD_VAR, raising=False)
    monkeypatch.setattr(so, "_SETTLED", ((), SimpleNamespace(sent=sent, kept={("RO-3", sku): case})))
    back, day = {"RO-1": 12 * case}, ss.CLUB_OPENS
    for (order, _), n in sent.items():
        [(_order, _day, units)] = ss.to_sell([club_row(order, day, 50 * case + n, n, back.get(order, 0))])
        assert units == 50 * case + n - so.refused(order, sku), order
    assert {o: so.refused(o, sku) for o in ("RO-1", "RO-2", "RO-3")} == {"RO-1": 12 * case, "RO-2": 9 * case, "RO-3": 0}


@pytest.mark.db
def test_a_line_sent_back_comes_off_its_delivery_once_and_raw_holds_no_second_return_of_it(db):
    """One line of Costco's is sent back, rolled back after: it leaves its own delivery and no other PO moves. raw refuses a second row for the same
    line, so none can double it; CLUB_POS sums them all the same. seed_consequences takes off the same units in its own SQL, and those of a load still out."""
    import psycopg2
    def writers(cur) -> list:
        cur.execute(sq.CLUB_POS, (sq.CLUB,))
        total: dict = {}
        for place, _raised, _day, units, _dollars in cur.fetchall():
            total[place] = total.get(place, 0) + units
        return [total[k] for k in sorted(total)]
    def read(cur) -> dict:
        cur.execute(ss.CLUB_POS)
        total: dict = {}
        for order, _day, units in ss.to_sell(cur.fetchall()):
            total[order] = total.get(order, 0) + units
        return total
    try:
        with db.cursor() as cur:
            before = read(cur)
            assert writers(cur) == list(before.values())
            cur.execute("""SELECT o.order_id, l.shipment_id, l.sku, l.units_shipped, s.delivery_date FROM raw.retailer_shipments s
                JOIN raw.retailer_shipment_lines l USING (shipment_id) JOIN raw.retailer_orders o USING (order_id)
                JOIN raw.retailer_order_lines ol ON ol.order_id = o.order_id AND ol.sku = l.sku
                WHERE o.retailer_id = 'RET-COSTCO' AND l.units_shipped BETWEEN 1 AND ol.units_current AND s.delivery_date IS NOT NULL ORDER BY 1, 3 LIMIT 1""")
            order, shipment, sku, units, day = cur.fetchone()
            write = ("INSERT INTO raw.wholesale_returns (return_id, retailer_shipment_id, sku, units_returned, received_date, weight_lbs, return_freight)"
                     " VALUES (%s, %s, %s, %s, %s, 1, 1)")
            cur.execute(write, ("TEST-BACK-1", shipment, sku, units, day))
            assert read(cur) == before | {order: before[order] - units} and writers(cur) == list(read(cur).values())
            with pytest.raises(psycopg2.errors.UniqueViolation):
                cur.execute(write, ("TEST-BACK-2", shipment, sku, units, day))
            db.rollback()
            out = "UPDATE raw.retailer_shipment_lines SET units_shipped = units_shipped + %s WHERE shipment_id = %s AND sku = %s"
            case = so.PRODUCT[sku]["case_pack_qty"]
            cur.execute("UPDATE raw.retailer_shipment_lines l SET units_shipped = ol.units_current FROM raw.retailer_order_lines ol"
                        " WHERE l.shipment_id = %s AND l.sku = %s AND ol.order_id = %s AND ol.sku = l.sku", (shipment, sku, order))
            whole = read(cur)
            for over, kept in ((case, case), (4 * case, 0)):                 # a case kept, then a load over a case with no return yet
                cur.execute(out, (over, shipment, sku))
                assert read(cur) == whole | {order: whole[order] + kept} and writers(cur) == list(read(cur).values())
    finally:
        db.rollback()


# ---------------------------------------------------------------- Costco did not renew (ruling 20261227-1100)
CLUB_LINE = next(x for x in sc.lines(B) if x.duration == "by week 10")
THIRD = (dt.date(2025, 9, 14), dt.date(2025, 11, 22))
END = dt.date(2025, 12, 31)


def clubs(*sells, dollars=2_000_000, last_po=dt.date(2025, 11, 5)):
    """(CLUB_POS's rows, CLUB_SOLD's) of a year whose three rotations sell `sells` % by week 10 of the 12,000 units each is shipped."""
    pos = [(4 * k + d, last_po if (k, d) == (2, 3) else ss.CLUB_OPENS + k * ss.ROTATION, ss.CLUB_OPENS + k * ss.ROTATION, 3000, dollars / 12)
           for k in range(3) for d in range(4)]
    pos[8:] = [(n, raised, day, units * (END + DAY - day).days / 84, d) for n, raised, day, units, d in pos[8:]]   # these serve to the window's end
    sold = [(ss.CLUB_OPENS + 6 * DAY + (12 * k + w) * WEEK, 12000 * s / 100 / 10 if w < 10 else 0) for k, s in enumerate(sells) for w in range(12)]
    return pos, sold


def judged(pos, sold):
    """What the check reads off the same rows, in its own code."""
    return ss.rotations(ss.by_depot([(n, day, units) for n, _r, day, units, _d in pos], 4), sold)


def passes(world, chains) -> bool:
    answers = [(who, metric, start, end, max(d for _, d in stages)) for who, metric, start, end, stages, _cause in chains]
    line = dataclasses.replace(CLUB_LINE, account=sq.CLUB)
    return sc.evaluate([line], {(sq.CLUB, line.metric): judged(*world)}, answers)[0]


def test_every_world_records_that_costco_did_not_renew():
    [chain] = sq.club_chains(B, *clubs(80, 80, 80))
    assert chain[:5] == ("RET-COSTCO", "dollars per club-week", dt.date(2025, 4, 1), END, [("not renewed", END)])


def test_a_weak_last_rotation_alone_is_answered_with_the_rows_own_words():
    world = clubs(80, 80, 55)
    renewal, answer = sq.club_chains(B, *world)
    assert answer[:5] == ("RET-COSTCO", "sell-through", *THIRD, [("no re-order", END)]) and "not renewed" in answer[5]
    assert passes(world, [renewal, answer]) and not passes(world, [renewal]), "only the second chain answers the check"
    assert [stage for *_, stages, _c in (renewal, answer) for stage, _d in stages].count("not renewed") == 1


@pytest.mark.parametrize("sells", [(55, 80, 80), (80, 55, 80), (55, 80, 55), (80, 55, 55), (55, 55, 80), (55, 55, 55)], ids=str)
def test_a_weak_first_or_second_rotation_gets_no_answer_and_fails(sells):
    """Even with the last rotation's chain planted: the second and third together are one breach, and it starts in June."""
    world = clubs(*sells)
    chains = sq.club_chains(B, *world)
    assert len(chains) == 1 and not passes(world, chains)
    planted = sq.club_chains(B, *clubs(80, 80, 55))
    assert not passes(world, planted)


def test_the_writer_and_the_check_part_at_the_same_line():
    over, under = clubs(80, 80, 60.001), clubs(80, 80, 59.999)
    assert [round(v, 2) for *_, v in judged(*over)] == [80, 80, 60]
    assert len(sq.club_chains(B, *over)) == 1 and passes(over, [])
    assert len(sq.club_chains(B, *under)) == 2 and not passes(under, [])


def test_no_line_of_a10_02_carries_the_every_world_chains_metric():
    assert sq.CLUB_WEEK not in {line.metric for line in sc.lines(B)}


def test_a_po_after_the_last_rotation_stops_the_build():
    sq.club_chains(B, *clubs(80, 80, 80, last_po=dt.date(2025, 12, 6)))
    with pytest.raises(RuntimeError, match="without a re-order"):
        sq.club_chains(B, *clubs(80, 80, 80, last_po=dt.date(2025, 12, 7)))


def test_a_costco_worth_renewing_stops_the_build():
    """$500 a club-week over the row's 39 weeks and 130 clubs."""
    sq.club_chains(B, *clubs(80, 80, 80, dollars=499 * 39 * 130))
    with pytest.raises(RuntimeError, match="not under the band"):
        sq.club_chains(B, *clubs(80, 80, 80, dollars=501 * 39 * 130))


def test_the_writer_and_the_check_read_one_sell_through():
    """Two codes, one rule: late, split, early, missing and past-the-window deliveries, drawn at random."""
    rng = random.Random(7)
    for _ in range(40):
        pos = []
        for place in range(36):
            for _part in range(rng.choice((1, 1, 1, 2))):
                day = dt.date(2025, 3, 1) + rng.randrange(320) * DAY
                pos.append((place, dt.date(2025, 2, 11), rng.choice((day, day, day, None)), rng.choice((0, 500, 900, 1400)), 1))
        sold = [(w, rng.randrange(900)) for w in SATURDAYS]
        mine, theirs = sq.club_rotations(pos, sold, 4), judged(pos, sold)
        assert [r[:2] for r in mine] == [r[:2] for r in theirs]
        assert [r[3] for r in mine] == pytest.approx([r[2] for r in theirs])
