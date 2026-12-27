"""The survivability suite (plan U7): `tests/survivability_check.py`'s pytest wrapper. PYTEST_DONT_REWRITE

The planted cases run on in-memory series and chains, so they hold in the fast
tier. The lines are synthetic: these tests prove the check's logic, not the
registry's levels, which the world run reads from the vendored bundle.
"""
from __future__ import annotations

from datetime import date

import pytest

import survivability_check as sc

QUARTERS = [(date(2025, m, 1), date(2025, m + 2, 28)) for m in (1, 4, 7, 10)]
LINE = sc.Line("Acct", "in-full", "pct", 98, 90, 85, "two consecutive quarters", "reduced orders, then delist")
DAYS = sc.Line("supplier", "days past terms", "days", 0, 15, 45, "days past terms", "credit hold")


def series(values):
    return [(s, e, v) for (s, e), v in zip(QUARTERS, values)]


def test_one_quarter_below_the_drop_is_not_a_two_quarter_breach():
    assert sc.breaches(LINE, series([88, 84, 88, 88])) == []


def test_two_consecutive_quarters_below_the_drop_are_one_breach():
    got = sc.breaches(LINE, series([88, 84, 83, 88]))
    assert [(b.start, b.end) for b in got] == [(QUARTERS[1][0], QUARTERS[2][1])]


def test_a_planted_breach_with_no_consequence_fails():
    ok, binding, problems = sc.evaluate([LINE], {("Acct", "in-full"): series([88, 84, 83, 88])}, [])
    assert not ok and binding == "Acct in-full" and "no consequence follows" in problems[0]


def test_a_breach_answered_after_the_window_passes():
    """A10.12: the account has entered the consequence state; the stage itself may fall after 2025-12-31."""
    chain = [("Acct", "in-full", QUARTERS[2][0], QUARTERS[3][1], date(2026, 2, 1))]
    ok, _, problems = sc.evaluate([LINE], {("Acct", "in-full"): series([88, 88, 84, 83])}, chain)
    assert ok, problems


def test_a_consequence_for_another_breach_does_not_answer_this_one():
    chain = [("Acct", "on-time", QUARTERS[1][0], QUARTERS[2][1], date(2025, 11, 1))]
    ok, _, _ = sc.evaluate([LINE], {("Acct", "in-full"): series([88, 84, 83, 88])}, chain)
    assert not ok


def test_a_day_count_breaches_upward():
    day = [(date(2025, 1, d), date(2025, 1, d), v) for d, v in ((1, 10), (2, 46))]
    assert [b.start for b in sc.breaches(DAYS, day)] == [date(2025, 1, 2)]


def test_a_supplier_holds_on_day_45_and_not_on_day_44():
    """A10.07: the hold falls at 45 days past due (ruling 20261225-2130, question 3)."""
    day = [(date(2025, 1, d), date(2025, 1, d), v) for d, v in ((1, 44), (2, 45), (3, 0))]
    assert [(b.start, b.end) for b in sc.breaches(DAYS, day)] == [(date(2025, 1, 2), date(2025, 1, 2))]


def test_a_score_on_the_drop_is_not_below_it():
    assert sc.breaches(LINE, series([85, 85, 88, 88])) == []


def test_a_line_with_a_drop_and_no_series_fails_unmeasured():
    ok, binding, problems = sc.evaluate([LINE], {}, [])
    assert not ok and "not yet measured" in problems[0]


def test_a_line_with_no_drop_in_window_needs_no_series():
    regional = sc.Line("Regional", "fill", "pct", (90, 95), 85, None, "none in window", "fees only")
    assert sc.evaluate([regional], {}, []) == (True, None, [])


def test_an_unread_duration_wording_fails_loudly():
    odd = sc.Line("Acct", "in-full", "pct", 98, 90, 85, "three fortnights", "x")
    with pytest.raises(ValueError, match="three fortnights"):
        sc.breaches(odd, series([80, 80, 80, 80]))


# ---------------------------------------------------------------- A10.10's rule, planted
def test_a_flagged_row_with_no_lines_and_no_mean_blocks():
    bad = sc.fallback_problems({"A1", "A2", "A3"}, lined={"A1"}, at_mean={"A2"})
    assert [b.split(":")[0] for b in bad] == ["A3"] and "blocked" in bad[0]


def test_a_classed_row_that_lost_its_flag_fails():
    bad = sc.fallback_problems({"A1"}, lined={"A1", "A9"}, at_mean=set())
    assert bad == ["A9: classed for the check but not flagged survivability_metric"]


# ---------------------------------------------------------------- the vendored bundle
@pytest.fixture(scope="module")
def bundle():
    import realism_bundle
    return realism_bundle.load()


def test_every_vendored_line_reads_and_its_duration_has_a_reading(bundle):
    got = sc.lines(bundle)
    assert got, "group 10 printed no A10.02 lines"
    assert [ln.duration for ln in got if ln.duration not in sc.DURATIONS] == []


def test_every_flagged_row_is_classed_and_none_blocks():
    """7(a): A4.12 generates at the open-dispute age its row derives (owner, 2026-12-01), so nothing blocks."""
    assert sc.fallback_problems(sc.flagged()) == []


# ---------------------------------------------------------------- account ids (spec DECISIONS#u7-start)
def test_every_worded_account_maps_to_an_id_and_the_supplier_line_to_the_supplier_table(bundle):
    ids = sc.account_ids(bundle)
    assert {ln.account for ln in sc.lines(bundle)} == set(ids) and ids["supplier"] == sc.SUPPLIERS


def test_every_vendored_id_resolves_to_exactly_one_seeded_account_row(bundle):
    """The seeders' own account rows (generation/seed_config.py), which raw.retailers and raw.distributors carry."""
    import seed_config
    rows = [(r["retailer_id"], r["name"]) for r in seed_config.RETAILERS]
    rows += [(r["distributor_id"], r["name"]) for r in seed_config.DISTRIBUTORS]
    assert sc.id_problems(sc.account_ids(bundle), rows) == []


def test_a_worded_account_on_the_wrong_row_or_on_two_rows_fails():
    ids = {"Regional": "RET-REGIONAL", "Kroger": "RET-KROGER"}
    assert sc.id_problems(ids, [("RET-REGIONAL", "Regional Group"), ("RET-KROGER", "Kroger")]) == []
    assert sc.id_problems(ids, [("RET-REGIONAL", "Kroger"), ("RET-KROGER", "Kroger"), ("RET-KROGER", "Kroger")]) == [
        "Kroger: RET-KROGER matches 2 account rows, not one", "Regional: RET-REGIONAL is the Kroger row"]


def test_the_supplier_line_is_read_per_supplier_and_none_fails():
    ids = {"supplier": sc.SUPPLIERS}
    lns, bad = sc.keyed([DAYS], ids, ["SUP-1", "SUP-2"])
    assert [ln.account for ln in lns] == ["SUP-1", "SUP-2"] and bad == []
    assert sc.keyed([DAYS], ids, [])[1] == ["supplier days past terms: no supplier in costing.dim_suppliers"]


# ---------------------------------------------------------------- the world (U11's pre-corruption split)
@pytest.fixture(scope="module")
def judged(db, bundle):
    """(measured, chains, accounts, suppliers) of the built world, read once."""
    import survivability_series
    chains, accounts, suppliers = sc.read_world(db)
    with db.cursor() as cur:
        return survivability_series.measured(cur, bundle, suppliers), chains, accounts, suppliers


@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_the_pre_corruption_world_survives(db, bundle, judged):
    """Every line of A10.02 with a drop is read off the world, and every breach has a consequence in truth.consequence_chains."""
    ok, binding, problems = sc.run(bundle, *judged)
    assert ok, f"binding {binding}: " + "; ".join(problems)


@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_the_check_fails_on_the_built_world_with_any_one_chain_gone(db, bundle, judged):
    measured, chains, accounts, suppliers = judged
    lines = {line.metric for line in sc.lines(bundle)}
    breaches = {c[:4] for c in chains if c[1] in lines}         # Costco's non-renewal is A10.05's own and answers no line
    assert breaches, "the hold's own breaches are in every world"
    for gone in breaches:
        ok, _, _ = sc.run(bundle, measured, [c for c in chains if c[:4] != gone], accounts, suppliers)
        assert not ok, "a breach with no chain left passed"


@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_costcos_record_is_one_event_and_its_answer_is_the_last_rotations_alone(db, bundle, judged):
    """Ruling 20261227-1100. The messages name no reading: which world has the second chain is the answer key's."""
    import seed_consequences as sq
    measured, *_ = judged
    with db.cursor() as cur:
        cur.execute("SELECT metric, stage, breach_period_start, breach_period_end FROM truth.consequence_chains WHERE account_id = %s", (sq.CLUB,))
        rows = cur.fetchall()
        cur.execute(sq.CLUB_POS, (sq.CLUB,))
        pos = cur.fetchall()
        cur.execute(sq.CLUB_SOLD, (sq.CLUB,))
        mine = sq.club_rotations(pos, cur.fetchall(), bundle.constant("group10_floors", "dcs")("Costco", 2))
    [line] = [x for x in sc.lines(bundle) if x.duration == "by week 10"]
    theirs = measured[sq.CLUB, line.metric]
    same = len(mine) == len(theirs) and all(a[:2] == b[:2] and abs(a[3] - b[2]) < 1e-6 for a, b in zip(mine, theirs))
    assert same, "the writer and the check read two sell-throughs"
    once = [stage for _, stage, *_ in rows].count(sq.NOT_RENEWED) == 1
    assert once, "Costco's non-renewal is not recorded once"
    under = [v < line.drop for *_, v in theirs]
    answers = [tuple(r[2:]) for r in rows if r[0] == line.metric]
    right = answers == ([tuple(theirs[-1][:2])] if under == [False, False, True] else [])
    assert right, "a sell-through chain stands where the last rotation alone is not under the line, or is missing where it is"


@pytest.mark.db
@pytest.mark.world("pre_corruption")
def test_each_supplier_past_the_line_is_held_and_released_on_the_ledgers_days(db, bundle, judged):
    """The check passes on any stage from the breach's end, so a release alone would answer it: this holds the hold itself (A10.07)."""
    measured, _, _, suppliers = judged
    [drop] = [ln.drop for ln in sc.lines(bundle) if ln.unit == "days"]
    late = {s for s in suppliers if any(v >= drop for *_, v in measured[s, "days past terms"])}
    held = {tuple(v) for v in bundle.copack_purchases()["hold"].values()} | {tuple(bundle.materials_purchases()["hold"])}
    [held_days] = held
    with db.cursor() as cur:
        cur.execute("SELECT DISTINCT supplier_id FROM costing.fct_supplier_invoices")
        assert late == {s for s, in cur.fetchall()}, "the hold falls on every supplier that bills (A10.07)"
        cur.execute("SELECT account_id, stage, stage_date FROM truth.consequence_chains WHERE metric = 'days past terms'")
        stages = {(s, stage): day for s, stage, day in cur.fetchall()}
    days = {(stages.get((s, "credit hold")), stages.get((s, "release"))) for s in late}
    assert days == {held_days}, "a held supplier's stages are not the ledger's days"
    on, off = held_days
    for s in late:           # its own bills reach the line inside the hold, and are clear by the release
        past = [day for day, _, v in measured[s, "days past terms"] if v >= drop]
        assert on <= min(past) and max(past) < off, "a supplier's bills pass the line outside the hold"
    assert {s for s, _ in stages} == late
