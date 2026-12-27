"""A loss just before a plant stockout week starts no run (ruling 20261227-1600; owner, 2026-12-26). A case a partner kept left the plant's plan a few jars
short of a stockout week; the run made for them was raised to a minimum run, the shelf ended the week with stock, and the calendar took the stockout back.

Made-up loads on one in-house size and flat sales. No database."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_over_ship import LEAST, LINE, PACK, SKU, WEEKS, _load, _online_sales, _waited, cal, ps, sc, so  # noqa: E402

LEAD = sc.lead_weeks_of(SKU)
ONLINE = 1300                       # _online_sales()'s, the only units a stockout week ships


def _run(loads, s, sales=None, **k):
    """(the walk, simulate's), with the size out in week `s`."""
    over = so.Walk(loads) if loads is not None else None
    sold = [x for x in sales or _online_sales() if x["channel"] == "dtc" or ps.week_ending(x["sold_on"]) != WEEKS[s]]
    return over, sc.simulate({SKU: {"product_line": LINE}}, {}, {SKU: sold}, {SKU: {WEEKS[s]}}, [], {SKU: LEAST}, weeks=WEEKS, over=over, **k)


def _shelf(got):
    return {w: n for w, _s, n, *_ in got[3]}


def _landing(got, s):
    """[(day ordered, units)] of the runs that land before week `s`."""
    return [(r[3], r[5]) for r in got[0] if r[4] < WEEKS[s]]


def _verdict(loads, s):
    return cal.resolve({SKU: _online_sales()}, WEEKS, [], {SKU: LINE}, {SKU: LEAST}, drawn=lambda _sku, w: w == WEEKS[s], loads=loads)[SKU][WEEKS[s]]


def _kept(at, units=PACK):
    return _load(at, units, kind=so.ONE_CASE)


@pytest.fixture(scope="module")
def at_risk():
    """(s, a, b): stockout week `s` ends empty with no load, and the last run that lands before it was ordered before week `a`. Weeks `a` to `b` are the ones
    in which a loss could still start one more, and there are two or more."""
    for s in range(40, 100):
        _none, got = _run(None, s)
        last = max(WEEKS.index(r[3]) for r in got[0] if r[4] < WEEKS[s] and r[3] in WEEKS)
        a, b = last + 1, s - LEAD - 1
        if not _shelf(got)[WEEKS[s]] and b > a and _shelf(got)[WEEKS[b]] > LEAST + PACK:
            return s, a, b
    pytest.fail("no stockout week has room for a loss after its last run: the case is not exercised")


def test_a_kept_case_starts_no_run_and_the_stockout_stands(at_risk):
    s, a, _b = at_risk
    _none, plain = _run(None, s)
    over, got = _run([_kept(a)], s)
    assert sum(over.kept.values()) == PACK and _landing(got, s) == _landing(plain, s)
    assert _shelf(got)[WEEKS[s]] == 0 and _verdict([_kept(a)], s) is None
    assert not over.short and sum(n for *_, n in _waited(got)) == PACK, "the stockout week's last online order waits, and no wholesale line is cut"
    assert {ps.week_ending(x["ship_date"]) for _lot, x, _n in _waited(got)} == {WEEKS[s + 1]}, "it leaves from the run that restocks the size"


@pytest.mark.parametrize("units", [1000, ONLINE + 500])
def test_a_larger_loss_under_a_minimum_run_starts_none_either(at_risk, units):
    """Over what the stockout week itself ships, the wholesale lines of the week before go short by the rest. The shelf is empty a week early by a load,
    which refuses no week (seed_plant_calendar)."""
    s, a, _b = at_risk
    over, got = _run([_kept(a, units)], s)
    assert _landing(got, s) == _landing(_run(None, s)[1], s) and _shelf(got)[WEEKS[s]] == 0
    assert sum(n for *_, n in _waited(got)) == min(units, ONLINE), "the stockout week's online orders wait for the restock"
    assert sum(over.short.values()) == max(0, units - ONLINE) and _verdict([_kept(a, units)], s) is None


def test_a_loss_of_a_minimum_run_or_more_still_starts_one(at_risk):
    s, a, _b = at_risk
    units = LEAST + PACK
    over, got = _run([_kept(a, units)], s)
    assert sum(n for _, n in _landing(got, s)) == sum(n for _, n in _landing(_run(None, s)[1], s)) + units
    assert not over.short and not _waited(got) and _shelf(got)[WEEKS[s]] == 0


def test_with_no_load_the_walk_is_the_one_there_was(at_risk):
    s, *_ = at_risk
    assert _run([], s)[1] == _run(None, s)[1]


def test_two_losses_in_one_stretch_add(at_risk):
    s, a, b = at_risk
    loads = [_kept(a), _kept(b)]
    over, got = _run(loads, s)
    assert sum(over.kept.values()) == 2 * PACK and _landing(got, s) == _landing(_run(None, s)[1], s)
    assert _shelf(got)[WEEKS[s]] == 0 and sum(n for *_, n in _waited(got)) == 2 * PACK and _verdict(loads, s) is None


def test_a_loss_before_the_last_run_is_made_up_by_it_and_a_later_one_by_none(at_risk):
    s, a, _b = at_risk
    _none, plain = _run(None, s)
    early, late = _kept(a - 1), _kept(a)
    made = lambda got: sum(n for _, n in _landing(got, s))  # noqa: E731
    _over, one = _run([early], s)
    assert made(one) == made(plain) + PACK and not _waited(one) and _shelf(one)[WEEKS[s]] == 0
    _over, both = _run([early, late], s)
    assert _landing(both, s) == _landing(one, s) and sum(n for *_, n in _waited(both)) == PACK and _shelf(both)[WEEKS[s]] == 0


def test_a_load_that_is_back_only_after_the_week_is_the_same_loss(at_risk):
    s, a, _b = at_risk
    load = _load(a, 1000, weeks_out=s - a + 3)
    over, got = _run([load], s)
    assert over.sent and not over.kept and load.back > WEEKS[s]
    assert _landing(got, s) == _landing(_run(None, s)[1], s) and _shelf(got)[WEEKS[s]] == 0 and _verdict([load], s) is None


def test_a_stockout_too_early_for_a_run_to_land_before_it_is_as_it_was():
    s = LEAD - 1
    _none, plain = _run(None, s)
    _over, got = _run([_kept(0)], s)
    assert _shelf(plain)[WEEKS[s]] == _shelf(got)[WEEKS[s]] == 0 and _landing(got, s) == _landing(plain, s)


def test_where_nothing_restocks_the_size_after_the_week_the_run_is_still_made(at_risk, monkeypatch):
    """A size that leaves the catalogue right after: no later stock would fill an online order left waiting."""
    s, *_ = at_risk
    monkeypatch.setitem(sc.DISCONTINUED, SKU, WEEKS[s + 1])
    sales = [x for x in _online_sales() if ps.week_ending(x["sold_on"]) <= WEEKS[s]]
    _none, plain = _run(None, s, sales)
    last = max(WEEKS.index(r[3]) for r in plain[0] if r[3] in WEEKS)
    assert last + 1 < s - LEAD, "a loss after the last run could still start one"
    over, got = _run([_kept(last + 1)], s, sales)
    assert sum(r[5] for r in got[0]) >= sum(r[5] for r in plain[0]) + PACK and not over.owed(SKU) and not _waited(got)


def test_the_hold_replays_the_same_runs_with_a_loss_in_the_stretch(at_risk):
    s, a, _b = at_risk
    import seed_plant_hold
    _over, got = _run([_kept(a)], s)
    again = _run([_kept(a)], s, replay={SKU: seed_plant_hold.replayed(got[0], SKU, WEEKS[s + 3])})[1]
    assert _landing(again, s + 3) == _landing(got, s + 3) and _shelf(again)[WEEKS[s]] == 0
