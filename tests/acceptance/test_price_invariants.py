"""The price-invariant suite (plan U7): `tests/price_invariants.py`'s pytest wrapper. PYTEST_DONT_REWRITE

The planted cases run on in-memory price rows, so they hold in the fast tier. Their prices are synthetic: these
tests prove the check's logic, not the registry's levels, which the world run reads from the vendored bundle.
Each case plants one breach and asserts which invariant fires, then that a ledger row (or, for invariant 5, the
registered exception) answers it.
"""
from __future__ import annotations

import collections
from datetime import date

import pytest

import yaml

import price_invariants as pi

REGISTRY = yaml.safe_load((pi.VENDOR / "anchors.yml").read_text(encoding="utf-8"))

W = date(2025, 3, 3)          # a week inside A3.12's MAP year
PRE = date(2024, 3, 4)        # a week before it
MAP_FROM = date(2025, 1, 1)


def P(**kw):
    base = dict(sku="S1", account="Kroger", kind="direct", week=W, cogs=2.0, landed=2.4, wholesale=5.0)
    base.update(kw)
    return pi.Price(**base)


def fired(found):
    return sorted({v.invariant for v in found})


# ---------------------------------------------------------------- one planted breach per invariant
def test_1_wholesale_at_or_below_landed_fires():
    assert fired(pi.inv1([P(wholesale=2.3)])) == [1]
    assert pi.inv1([P()]) == []


def test_2_a_distributor_at_or_above_the_lowest_direct_fires():
    rows = [P(), P(account="UNFI", kind="distributor", wholesale=5.0)]
    assert fired(pi.inv2(rows)) == [2]
    assert pi.inv2([P(), P(account="UNFI", kind="distributor", wholesale=4.0)]) == []


def test_3_a_margin_under_the_banner_floor_fires():
    bands = {"Kroger": (0.25, 0.40)}
    assert fired(pi.inv3([P(shelf=6.0)], bands, {2025})) == [3]        # margin 1/6, under the floor
    assert pi.inv3([P(shelf=7.5)], bands, {2025}) == []


def test_3_a_ceiling_breach_binds_only_in_the_ceiling_years():
    """07:75: under 07:60's reading every year binds; a y3-only ruling narrows the years and the y2 breach goes."""
    bands = {"Kroger": (0.25, 0.40)}
    y2 = P(week=PRE, shelf=10.0)                                        # margin 0.5, over the ceiling
    assert fired(pi.inv3([y2], bands, {2023, 2024, 2025})) == [3]
    assert pi.inv3([y2], bands, {2025}) == []


def test_3_the_ceiling_follows_the_year_of_the_list_in_effect():
    """A size that left on 1 January 2025 has a last order that month, billed on its 2024 list (2026-12-20): that
    list's margin answers to y2's rule. A 2025 list over the ceiling still fires."""
    bands = {"Kroger": (0.25, 0.40)}
    last = P(week=date(2025, 1, 1), shelf=10.0, listed=date(2024, 1, 1))          # margin 0.5 on the 2024 list
    assert pi.inv3([last], bands, {2025}) == []
    assert fired(pi.inv3([P(week=date(2025, 1, 1), shelf=10.0, listed=date(2025, 1, 1))], bands, {2025})) == [3]


def test_3_wholesale_at_or_above_the_shelf_fires():
    assert fired(pi.inv3([P(shelf=5.0)], {"Kroger": (0.0, 1.0)}, {2025})) == [3]


def test_4_a_promo_under_wholesale_fires_and_club_reads_the_promoted_wholesale():
    assert fired(pi.inv4([P(shelf=7.0, promo_shelf=4.9)])) == [4]
    club = P(account="Costco", kind="club", shelf=7.0, promo_shelf=4.9, promo_wholesale=4.5)
    assert pi.inv4([club]) == []                                         # club floors on the promoted wholesale


def test_5_dtc_under_the_lowest_shelf_fires_in_any_year():
    rows = [P(week=PRE, shelf=7.0), P(account="DTC", kind="dtc", week=PRE, shelf=6.5)]
    assert fired(pi.inv5(rows, {"S1": 6.0}, MAP_FROM)) == [5]


def test_5_dtc_under_map_fires_only_from_the_effective_date():
    under = {"S1": 6.0}
    assert fired(pi.inv5([P(account="DTC", kind="dtc", shelf=5.5)], under, MAP_FROM)) == [5]
    assert pi.inv5([P(account="DTC", kind="dtc", week=PRE, shelf=5.5)], under, MAP_FROM) == []


def test_6_amazon_under_map_fires_only_from_the_effective_date():
    amazon = dict(account="Amazon", kind="amazon", shelf=5.5)
    assert fired(pi.inv6([P(**amazon)], {"S1": 6.0}, MAP_FROM)) == [6]
    assert pi.inv6([P(week=PRE, **amazon)], {"S1": 6.0}, MAP_FROM) == []


def test_7_the_cost_side_is_exact_to_the_cent():
    unfi = P(account="UNFI", kind="distributor", wholesale=4.0)
    assert pi.inv7([unfi], {"UNFI": 0.2}, {"S1": 5.0}) == []
    assert pi.inv7([unfi], {"UNFI": 0.2}, {"S1": 5.01}) == []      # $4.008: within the cent both prices round to
    assert fired(pi.inv7([unfi], {"UNFI": 0.2}, {"S1": 5.02})) == [7]   # $4.016: off by more than a cent


def test_7_the_retail_gap_is_reported_not_asserted():
    rows = [P(account="Whole Foods", shelf=8.0), P(account="Indep", shelf=8.8)]
    [(sku, week, a, d, gap)] = pi.retail_gap(rows, {"Indep": "Whole Foods"})
    assert (sku, a, d) == ("S1", "Indep", "Whole Foods") and gap > 0


def test_8_overlapping_ranges_fire_and_adjacent_ones_do_not():
    a, b, c = date(2024, 1, 1), date(2024, 6, 30), date(2024, 7, 1)
    assert fired(pi.inv8([("S1", "Kroger", a, c), ("S1", "Kroger", c, None)])) == [8]
    assert pi.inv8([("S1", "Kroger", a, b), ("S1", "Kroger", c, None)]) == []


def test_9_club_at_or_above_grocery_per_ounce_fires():
    grocery = P(shelf=6.0, oz=12, family="CHP")                          # 0.50/oz
    club = P(sku="S1-T", account="Costco", kind="club", shelf=18.0, oz=36, family="CHP")   # 0.50/oz
    assert fired(pi.inv9([grocery, club])) == [9]
    assert pi.inv9([grocery, P(sku="S1-T", account="Costco", kind="club", shelf=16.0, oz=36, family="CHP")]) == []


def test_10_an_invoice_off_the_effective_price_fires():
    history = [("S1", "Kroger", date(2024, 1, 1), 5.0), ("S1", "Kroger", date(2025, 1, 1), 5.2)]
    assert pi.inv10([("I1", "S1", "Kroger", W, 5.2)], history) == []
    assert fired(pi.inv10([("I2", "S1", "Kroger", W, 5.0)], history)) == [10]       # the superseded price
    assert fired(pi.inv10([("I3", "S1", "Kroger", date(2023, 6, 1), 5.0)], history)) == [10]   # no price yet


STALE = [("S1", "Kroger", date(2024, 1, 1), 5.0), ("S1", "Kroger", date(2025, 1, 1), 5.2)]


def test_10_two_stale_lines_on_one_day_need_a_row_each():
    """Owner, 2026-12-02: each stale-price line is its own ledger row."""
    found = pi.inv10([("I1", "S1", "Kroger", W, 5.0), ("I2", "S1", "Kroger", W, 5.0)], STALE)
    assert all("a stale price" in v.detail for v in found)
    one = pi.ledger_keys([(found[0].key, "stale price on file")])
    [bad] = pi.unledgered(found, one)
    assert "I2" in bad and "no ledger row" in bad
    assert pi.unledgered(found, pi.ledger_keys([(v.key, "stale price on file") for v in found])) == []


@pytest.mark.parametrize("cause", [None, "", "  "])
def test_10_a_ledger_row_without_a_cause_answers_no_line(cause):
    [v] = pi.inv10([("I1", "S1", "Kroger", W, 5.0)], STALE)
    assert pi.unledgered([v], pi.ledger_keys([(v.key, cause)])) != []


def test_10_a_price_never_on_file_is_not_called_stale():
    [v] = pi.inv10([("I1", "S1", "Kroger", W, 4.7)], STALE)
    assert "a price never on file" in v.detail


# ---------------------------------------------------------------- two stale-price mechanisms (owner, 2026-12-02)
#: One increase: 5.00 to 5.25, in effect a year before W.
RAISED = [("S1", "Kroger", date(2023, 1, 1), 5.0), ("S1", "Kroger", date(2024, 1, 1), 5.25)]


def line(po=5.25, invoice=5.25, deducted=0.0, cause=None, on=W):
    return pi.PricedLine("O1", "S1", "Kroger", on, po, invoice, 10, deducted, cause)


def stale_problems(*lines):
    return pi.stale_price_problems(lines, RAISED)


def test_own_file_stale_underbills_and_its_row_answers_it():
    assert stale_problems(line(po=5.0, invoice=5.0, cause=pi.OWN_FILE)) == []
    assert stale_problems(line(po=5.25, invoice=5.0, cause=pi.OWN_FILE)) == []


def test_retailer_file_stale_is_a_short_pay_and_its_row_answers_it():
    assert stale_problems(line(po=5.0, deducted=2.5, cause=pi.RETAILER_FILE)) == []


def test_a_line_at_the_price_in_effect_needs_no_row():
    assert stale_problems(line()) == []


@pytest.mark.parametrize("bad", [
    line(po=5.0, invoice=5.0),                                        # underbilled, no row
    line(po=5.0, invoice=5.0, cause=pi.RETAILER_FILE),                # underbilled, the other mechanism's row
    line(po=5.0, invoice=5.0, cause="tier_confusion"),                # underbilled, another cause
    line(po=5.0, invoice=5.0, cause=pi.OWN_FILE, deducted=2.5),       # an underbilling cannot be deducted
    line(po=5.0, deducted=2.5),                                       # short-paid, no row
    line(po=5.0, deducted=2.5, cause=pi.OWN_FILE),                    # short-paid, the other mechanism's row
    line(po=5.0, cause=pi.RETAILER_FILE),                             # short-pay missing
    line(po=5.0, deducted=9.0, cause=pi.RETAILER_FILE),               # short-pay of another size
    line(cause=pi.OWN_FILE),                                          # a row on a line with nothing stale
    line(cause=pi.RETAILER_FILE),
    line(po=5.0, invoice=5.0, cause=pi.OWN_FILE, on=date(2023, 6, 1)),  # before any increase nothing is stale
], ids=lambda x: f"po{x.po_price}-inv{x.invoice_price}-ded{x.deducted}-{x.cause}-{x.po_date}")
def test_each_crossed_stale_price_case_fails(bad):
    assert stale_problems(bad) != []


def test_invariant_10_sees_only_the_own_file_mechanism():
    # The retailer-file case is billed right, so invariant 10 cannot find it: the two need separate checks.
    assert pi.inv10([("O1", "S1", "Kroger", W, 5.25)], RAISED) == []
    assert fired(pi.inv10([("O1", "S1", "Kroger", W, 5.0)], RAISED)) == [10]


def test_11_dtc_under_small_account_landed_fires():
    rows = [P(account="Shop", kind="small", landed_wholesale=7.2), P(account="DTC", kind="dtc", shelf=6.9)]
    assert fired(pi.inv11(rows)) == [11]
    assert pi.inv11([rows[0], P(account="DTC", kind="dtc", shelf=7.3)]) == []


# ---------------------------------------------------------------- the ledger answers, or the suite fails
def test_a_silent_violation_fails():
    [v] = pi.inv1([P(wholesale=2.3)])
    assert "no ledger row" in pi.unledgered([v], ledger=set())[0]


def test_a_ledgered_violation_passes():
    [v] = pi.inv4([P(shelf=7.0, promo_shelf=4.9)])
    assert pi.unledgered([v], ledger={v.key}) == []


def test_the_registered_exception_passes_and_is_matched_by_key():
    [v] = pi.inv5([P(account="DTC", kind="dtc", shelf=5.5)], {"S1": 6.0}, MAP_FROM)
    assert pi.unledgered([v], ledger=set(), exceptions={v.key}) == []


def test_an_invariant_5_breach_that_is_ledgered_but_not_the_exception_fails():
    """07:211: any other invariant-5 violation fails the suite, whatever its ledger row says."""
    [v] = pi.inv5([P(account="DTC", kind="dtc", shelf=5.5)], {"S1": 6.0}, MAP_FROM)
    assert "not the registered exception" in pi.unledgered([v], ledger={v.key})[0]


def test_a_band_for_an_unknown_banner_fails_loudly():
    with pytest.raises(KeyError):
        pi.inv3([P(account="Nowhere", shelf=7.0)], {"Kroger": (0.25, 0.40)}, {2025})


# ---------------------------------------------------------------- the world (U11's pre-corruption split)
@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_invariants_8_and_10_hold_or_are_ledgered(db):
    """Runs on today's tables. Until U11 gives a price violation its ledger key, every violation found is unledgered."""
    history = pi.read_history(db)
    found = pi.inv8(pi.ranges(history)) + pi.inv10(pi.read_order_prices(db), history)
    bad = pi.unledgered(found, ledger=set())
    per = sorted(collections.Counter(v.invariant for v in found).items())
    assert bad == [], "unledgered, by invariant: " + ", ".join(f"{i}: {n}" for i, n in per) + "; first: " + bad[0]


@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_invariants_2_3_and_7_hold_on_the_world(db):
    """U9's prices (owner, 2026-12-17): distributor under direct, realized margin inside A3.06's band (the ceiling in
    y3 only), distributor price on A3.05's margin. No ledger row answers these: the pre-corruption world's own prices
    must hold."""
    found, problems = pi.world_violations(db, REGISTRY)
    bad = [f"invariant {v.invariant}: {v.sku} {v.account} {v.week}: {v.detail}" for v in found if v.invariant != 1]
    assert (problems, bad[:5], len(bad)) == ([], [], 0)


@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_invariant_1_holds_but_where_a_size_has_no_dimensions_on_file(db):
    """COGS < landed < wholesale (owner, 2026-12-17). A size with no dimensions on file carries A5.39's default class's
    freight penalty, and its landed cost can pass a distributor's price (seed 0: CHP-SC-002-L at UNFI, 2023-24; none
    at seed 3). That is a violation with a known cause, whose ledger row U11 keys (`pi.OWED`); any other fails."""
    found, _ = pi.world_violations(db, REGISTRY)
    with db.cursor() as cur:
        cur.execute(pi.MISSING_DIMS_SQL)
        no_dims = {r[0] for r in cur.fetchall()}
    bad = [f"{v.sku} {v.account} {v.week}: {v.detail}" for v in found if v.invariant == 1 and v.sku not in no_dims]
    assert bad == [], f"invariant 1, with dimensions on file: {len(bad)}; first: " + bad[0]


@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_what_the_other_invariants_read_is_named_until_it_lands(db):
    """Red by design (platform DECISIONS 2026-12-01): each entry is an input U9-U11 designs."""
    assert pi.OWED == (), "awaiting: " + "; ".join(pi.OWED)
