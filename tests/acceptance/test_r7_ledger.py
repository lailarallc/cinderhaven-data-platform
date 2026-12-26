"""The R7 ledger suite (plan U7): `tests/r7_ledger_check.py`'s pytest wrapper. PYTEST_DONT_REWRITE

The planted cases run on in-memory ledger rows, so they hold in the fast tier; their amounts are synthetic and
prove the check's logic, never the registry's centres, which the world run reads from the vendored bundle. The
world run needs U11's injections and their consequence chains.

The corruption ledger's world tests are here too, apart: nothing pools the two ledgers.
"""
from __future__ import annotations

import json
import math
from datetime import date
from pathlib import Path

import pytest

import corruption_reversal
import costing_world
import gather_reads
import own_site
import own_site_linked
import r7_ledger_check as r7
import realism_bundle
from seed_config import ALL_SKUS, LAUNCH_SKUS

D = date(2024, 5, 1)


def row(i, impact=100.0, detected=D, favors="cinderhaven", cls="injected_error", cells=(), **kw):
    base = dict(preventable_by="three_way_match", cost_if_caught=1.0, benchmark_detection_rate=0.5)
    base.update(kw)
    return r7.Row(f"L{i}", cls, D, detected, impact, favors, tuple(cells), **base)


def test_an_injection_with_no_consequence_is_an_orphan():
    assert r7.orphans([row(1), row(2)], {"L1"}) == ["L2: no queryable consequence"]


def test_price_integrity_rows_leave_every_score():
    rows = [row(1), row(2, cls="price_integrity", detected=None, preventable_by=None)]
    assert r7.orphans(rows, {"L1"}) == [] and r7.r10_columns(rows) == []
    assert r7.undetected_share(rows, lambda r: False) == (0.0, 0.0)


def test_an_injected_row_missing_an_r10_column_fails():
    assert r7.r10_columns([row(1, preventable_by=None)]) == ["L1: no preventable_by"]


def test_the_undetected_share_is_counted_and_weighed_separately():
    rows = [row(1, impact=10.0, detected=None), row(2, impact=90.0), row(3, impact=100.0), row(4, impact=0.0)]
    by_count, by_dollars = r7.undetected_share(rows, lambda r: False)
    assert (by_count, by_dollars) == (1 / 4, 10 / 200)


def test_a_censored_row_leaves_both_sides():
    rows = [row(1, detected=None), row(2, detected=None), row(3)]
    censor = lambda r: r.ledger_id == "L2"   # noqa: E731
    assert r7.undetected_share(rows, censor)[0] == 1 / 2


def test_a_near_uniform_spread_fails_and_a_concentrated_one_passes():
    exposure = {("actor", "a"): 100, ("actor", "b"): 100}
    flat = [row(i, cells=[("actor", "a" if i % 2 else "b")]) for i in range(1, 21)]
    assert r7.spread_problems(flat, exposure, {"actor": 2})[0].startswith("actor: spread 1x")
    peaked = [row(i, cells=[("actor", "a" if i % 10 else "b")]) for i in range(1, 21)]   # 18 a, 2 b
    assert r7.spread_problems(peaked, exposure, {"actor": 2}) == []


def test_a_dimension_the_world_did_not_measure_fails():
    assert "quarter: not measured" in r7.spread_problems([], {("actor", "a"): 10}, {"actor": 2, "quarter": 2})


def test_a_cell_with_exposure_and_no_error_makes_the_spread_infinite():
    got = r7.spreads([row(1, cells=[("actor", "a")])], {("actor", "a"): 10, ("actor", "b"): 10})
    assert math.isinf(got["actor"])


def test_the_favor_ratio_is_by_dollars_and_by_count():
    rows = [row(1, impact=60.0), row(2, impact=60.0), row(3, impact=40.0, favors="partner")]
    dollars, count = r7.favor_ratio(rows)
    assert (round(dollars, 6), count) == (round(120 / 40, 6), 2 / 1)


def test_the_budget_is_impact_over_that_years_gross():
    assert r7.budget([row(1, impact=50.0), row(2, impact=25.0)], {2024: 1000.0, 2025: 1000.0}) == {
        2024: 75 / 1000, 2025: 0.0}


def test_a_row_whose_raw_amount_differs_by_a_cent_fails_and_one_with_none_found_fails():
    rows = [row(1, impact=12.34), row(2, impact=5.0), row(3, impact=7.0)]
    assert r7.unreconciled(rows, {"L1": 12.34, "L2": 5.01}) == [
        "L2: financial_impact does not reconcile to raw (differs)",
        "L3: financial_impact does not reconcile to raw (none found)"]


def test_a_cost_still_to_come_is_no_mismatch_and_an_empty_amount_with_no_mark_fails():
    """Owner queue 20261223-1530: all of L1 and part of L2 fall after the window; nothing says L3's do, and L4's rest is a cent out."""
    rows = [row(1, impact=12.34), row(2, impact=5.0), row(3, impact=7.0), row(4, impact=9.0)]
    assert r7.unreconciled(rows, {"L1": None, "L2": 2.0, "L3": None, "L4": 2.0}, {"L1": 12.34, "L2": 3.0, "L4": 7.01}) == [
        "L3: financial_impact does not reconcile to raw (none found)",
        "L4: financial_impact does not reconcile to raw (differs)"]


def test_the_cross_seed_band_tests_the_mean_never_one_seed():
    seeds = [0.25 + 0.01 * ((i % 5) - 2) for i in range(30)]   # one seed far off would not move the verdict
    ok, mean, lo, hi = r7.seed_band(0.25, seeds)
    assert ok and lo < mean < hi
    assert not r7.seed_band(0.35, seeds)[0]


def test_a_band_over_one_seed_is_refused():
    with pytest.raises(ValueError):
        r7.seed_band(0.25, [0.25])


def test_a_carry_truth_does_not_hold_and_one_raw_puts_elsewhere_are_caught():
    pay = lambda rid, net: (rid, "A", D, 100, 10, net, 0, 0)   # noqa: E731
    paired, charged = {("A", 1): pay("P1", 90), ("A", 2): pay("P2", 5)}, {("A", 1): 85}
    carry = ("chargeback", "a fine", 85, "P1", "P2")
    assert r7.carry_problems(paired, charged, [carry], {}) == []
    assert [p.split(":")[0] for p in r7.carry_problems(paired, charged, [], {})] == ["P1", "P2"]
    assert r7.carry_problems(paired, charged, [carry, ("deduction", "D1", 5, "P1", "P2")], {"D1": "P1"}) == [
        "D1: raw names another payment than the one that took it"]
    assert r7.carry_problems(paired, charged, [carry, ("deduction", "D1", 5, "P1", None)], {"D1": None}) == []


def test_the_clubs_check_passes_a_right_cut_and_fails_each_wrong_one():
    sales, arrivals, lost = good = ({("A", 1, "x"): 6, ("A", 1, "y"): 3, ("A", 2, "x"): 2, ("A", 2, "y"): 1}, [("A", 1, 9), ("A", 2, 3)],
                                    [("A", 2, "x", 6, 2), ("A", 2, "y", 3, 1)])
    assert r7.club_problems(*good) == []
    assert r7.club_problems({**sales, ("A", 1, "x"): 7}, arrivals, lost), "sold early"
    assert r7.club_problems({**sales, ("A", 2, "x"): 0, ("A", 2, "y"): 0}, arrivals,
                            [("A", 2, "x", 6, 0), ("A", 2, "y", 3, 0)]), "cut with stock left"
    assert r7.club_problems(sales, arrivals, [("A", 2, "x", 6, 1), ("A", 2, "y", 3, 1)]), "truth and raw differ"
    assert r7.club_problems({**sales, ("A", 2, "x"): 0, ("A", 2, "y"): 3}, arrivals, [("A", 2, "x", 6, 0)]), "one club took it all"


# ---------------------------------------------------------------- the world (U11's pre-corruption split)
@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_every_payment_adds_up_with_its_carries(db):
    import trade_share

    def query(sql):
        with db.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()
    w = trade_share.read(query)
    assert r7.carry_problems(trade_share.pair(w)[0], w["chargebacks"], query(r7.CARRIES_SQL), dict(query(r7.TAKEN_SQL))) == []


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_no_payment_nets_a_deduction_dated_after_it_arrived(db):
    with db.cursor() as cur:
        cur.execute(r7.EARLY_SQL)
        assert cur.fetchone() is None, "a payment took a deduction that was not made yet"


@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_the_ledger_has_injected_rows_and_every_one_carries_r10s_columns(db):
    rows = r7.injected(r7.read_ledger(db))
    assert rows, "no injected_error row: the ledger is empty until U11 injects"
    assert r7.r10_columns(rows) == []


@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_what_one_world_cannot_answer_yet_is_named(db):
    """Red by design: each entry is an input U11 designs (platform DECISIONS 2026-12-01). U11 removes an entry in
    the same commit that gives the check the input, never otherwise."""
    assert r7.OWED_BY_U11 == (), "awaiting U11: " + "; ".join(r7.OWED_BY_U11)


#: Lines that shipped above their PO's current quantity with no row of their own in the ledger (U11, slice 5).
OVER_UNRECORDED = " UNION ALL ".join(f"""
    SELECT 1 FROM raw.{c}_shipment_lines l JOIN raw.{c}_shipments s USING (shipment_id)
    JOIN raw.{c}_order_lines ol ON ol.order_id = s.order_id AND ol.sku = l.sku
    WHERE l.units_shipped > ol.units_current AND NOT EXISTS (SELECT 1 FROM truth.injection_ledger i
        WHERE i.error_type = 'over_ship' AND i.entity_type = 'order_line' AND i.entity_id = s.order_id || '/' || l.sku)"""
    for c in ("retailer", "distributor", "small_account"))


@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_every_line_shipped_over_is_a_row_in_the_ledger(db):
    """Red in a world with loads until the last ledger step is on (seed_error_injection.LEDGER_ON; owner queue 20261223-1700). Pass or fail only: a count is truth's."""
    with db.cursor() as cur:
        cur.execute(f"SELECT NOT EXISTS ({OVER_UNRECORDED})")
        assert cur.fetchone()[0], "a line shipped over and the ledger does not say so"


@pytest.mark.db
@pytest.mark.world("final")
def test_subscription_orders_and_dollars_are_a8_02s_once_the_boxes_disaster_1_stopped_are_put_back(db):
    """Ruling 20261225-0230, condition 4: read with the disaster's link. With it off the ledger names no such box, and the world alone must do.
    Pass or fail only: how many it names is the answer key's."""
    def query(sql):
        with db.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()
    b = realism_bundle.load()
    bad = own_site_linked.linked_problems(*own_site_linked.read_linked(query), b, own_site.registry(b, ALL_SKUS + LAUNCH_SKUS)["dollars"])
    assert not bad, f"with the boxes never sent put back, off: {', '.join(bad)}"


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_costcos_clubs_sell_what_has_arrived_and_lose_only_what_they_had_to(db):
    """Owner, 2026-12-26; ruling 20261226-1600."""
    def query(sql):
        with db.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()
    from seed_over_ship import PARTNER, returns_on, wait_days
    wait = wait_days(realism_bundle.load())[PARTNER]
    sales, landed, lost = {tuple(r[:3]): r[3] for r in query(r7.CLUB_SALES_SQL)}, query(r7.CLUB_ARRIVALS_SQL), query(r7.SALES_LOST_SQL)
    assert sales and landed, "no club sales or no deliveries to read"
    found = [r7.club_problems(sales, r7.club_arrivals(landed, lambda left, day: returns_on(left, day, wait), small), lost) for small in (False, True)]
    assert [] in found, found[0]


# ---------------------------------------------------------------- the corruption ledger (slice 8; ruling 20261223-1300)
# Each holds in the final world and in pre-corruption, where the ledger is empty. A failure says which check failed and no
# more: a count of the lots that disagree with their run is the ledger's own.
DISAGREE = """SELECT l.lot_code FROM costing.dim_inventory_lots l JOIN costing.fct_production_runs r USING (run_id)
    WHERE l.produced_date <> r.completed_date"""
RECORDED = "SELECT target_pk FROM truth.corruption_ledger WHERE target_table = 'costing.dim_inventory_lots'"


@pytest.mark.db
@pytest.mark.world("final")
def test_the_lots_that_disagree_with_their_run_are_exactly_the_ledgers(db):
    with db.cursor() as cur:
        cur.execute(f"SELECT NOT EXISTS (({DISAGREE}) EXCEPT ({RECORDED})), NOT EXISTS (({RECORDED}) EXCEPT ({DISAGREE}))")
        only_recorded, only_visible = cur.fetchone()
        assert only_recorded, "a lot disagrees with its run and the ledger does not say so"
        assert only_visible, "the ledger names a lot whose damage cannot be found"
        corruption_reversal.revert(db)
        cur.execute(f"SELECT NOT EXISTS ({DISAGREE})")
        assert cur.fetchone()[0], "a lot disagrees with its run before the pass"


@pytest.mark.db
@pytest.mark.world("final")
def test_the_canonical_gather_does_not_move_while_the_ledger_names_no_table_it_reads(db):
    """The damaged tables feed no mart the gather reads, so taking the damage back needs no dbt build."""
    with db.cursor() as cur:
        cur.execute("SELECT DISTINCT target_table FROM truth.corruption_ledger")
        read = {t for (t,) in cur.fetchall()} & gather_reads.tables(";".join(gather_reads.statements()))
        assert not read, "the ledger names a table the gather reads: a ruling must say what must then differ"
        final = gather_reads.gathered(cur)
        corruption_reversal.revert(db)
        same = gather_reads.gathered(cur) == final
    assert same, "the gather differs between pre-corruption and final"


# ---------------------------------------------------------------- characterization (U15 step 5)
@pytest.mark.db
@pytest.mark.seed0
@pytest.mark.world("pre_corruption")
def test_seed_costing_moves_nothing_but_due_and_paid_dates(db):
    """On the same raw input, seed_costing writes the rows U9's oldest-lot-first costing writes (recorded in
    costing_world_u9.json; re-recorded only by a unit that means to move them), except paid dates (and the
    days_vs_terms they generate) once the ledger's rule is on: a moved surcharge, MOQ fee, credit or lot shipment
    means the stream moved. Due dates do not move: A9.11's co-packer terms are the 30 days the seeder typed. With
    the rule off the whole world is unchanged, which the baseline check proves.

    It reads the pre-corruption world (ruling 20261223-1300). The seed runs build the final one, so the recorded damage is
    taken back first, in this test's transaction; on a pre-corruption build there is none to take back."""
    before = costing_world.recorded()
    want = {costing_world.INVOICES: {"rows": before["rows"], "hash": before["hash"]}, **before["tables"]}
    moved = [t for t, x in costing_world.read(db).items() if x != want[t]]
    assert not moved, moved
