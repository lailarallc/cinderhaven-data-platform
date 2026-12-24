"""What a promotion does to store sales (generation/seed_promo_response.py), on made-up shelves. Every rate is read off its row's own text.
The built world's share on promotion and its prices: tests/acceptance/test_scan_revenue.py. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import re
from array import array
from collections import defaultdict
from datetime import date, timedelta

import pytest
import yaml

import realism_bundle
import seed_config as c
import seed_promo_calendar as cal
import seed_promo_response as r

WEEKS = [date(2023, 1, 7) + timedelta(7 * i) for i in range(30)]
YEAR = [0] * len(WEEKS)
SIZES = [p["sku"] for p in c.ALL_SKUS if (p["sku"], "Kroger", 0) in c.SHELF_BY_YEAR][:3]
SKU, SISTER, OTHER = SIZES
STORES = {f"S{i:04d}": "RET-KROGER" for i in range(400)}
AT = range(5, 9)
SALES = {SKU: 40.0, SISTER: 30.0, OTHER: 10.0}
EVENT = ("PROMO-0001", SKU, "RET-KROGER", WEEKS[AT.start] - timedelta(6), WEEKS[AT.stop - 1], 0.20, "TPR", None, "billback")


def text(anchor: str) -> str:
    rows = yaml.safe_load((realism_bundle.VENDOR / "anchors.yml").read_text(encoding="utf-8"))
    return " ".join(next(x["value"] for x in rows if x["anchor_id"] == anchor).split())


def shelf(first: int = 0) -> dict:
    return {s: (first, array("d", [v] * (len(WEEKS) - first))) for s, v in SALES.items()}


def response(marks=None, events=(EVENT,), stores=STORES) -> r.Response:
    return r.Response(list(events), marks or {}, stores, WEEKS, YEAR)


@pytest.fixture(scope="module")
def ran():
    got = response()
    return got, {s: got.settle(s, "RET-KROGER", shelf()) for s in STORES}


def test_it_is_off_reads_nothing_and_refuses_to_run_without_the_marks(monkeypatch):
    assert r.RESPONSE_ON is False and r.read(None, {}, WEEKS, YEAR, None) is None
    monkeypatch.setattr(r, "RESPONSE_ON", True)
    with pytest.raises(RuntimeError, match="marks are off"):
        r.read(None, {}, WEEKS, YEAR, None)


def test_the_constants_are_the_rows():
    low, high = re.search(r"execution (\d+)-(\d+)%", text("A4.18")).groups()
    assert r.A418_EXECUTION == (int(low), int(high))
    shown = re.search(r"TPR only (\d+), feature (\d+), display (\d+), feature\+display (\d+), price-only-unadvertised (\d+)", text("A7.16"))
    assert list(r.A716_SHOWN.values()) == [int(v) for v in shown.groups()]
    row = text("A7.17")
    assert r.A717_ELASTICITY == float(re.search(r"price elasticity (-[\d.]+)", row).group(1))
    times = re.search(r"feature x([\d.]+), display x([\d.]+), feature\+display x(\d+\.\d+)", row).groups()
    assert [r.A717_TIMES[k] for k in ("feature", "display", "feature_and_display")] == [float(v) for v in times]
    dip, weeks = re.search(r"dip = (\d+)% of the promotion-week lift, spread over the following (\d+) weeks", row).groups()
    assert (r.A717_DIP, r.A717_DIP_WEEKS) == (int(dip), int(weeks))
    assert r.A717_OWN == int(re.search(r"own-SKU (\d+)% of the lift", row).group(1))


def test_the_price_lift_is_the_rows_own_table():
    for off, more in re.findall(r"(\d+)% off \+(\d+)%", text("A7.17")):
        assert 100 * r.price_lift(100.0, 100.0 - int(off)) == pytest.approx(int(more), abs=0.5)


def test_a_store_that_does_not_run_it_sells_as_before_and_one_that_does_sells_more(ran):
    got, moved = ran
    e = got.events[0]
    assert 0 < len(e.shown) < len(STORES)
    for store in STORES:
        ratio = moved[store][SKU]
        for i in AT:
            code = e.code(store, i)
            assert ratio[i] == pytest.approx(1 + r.price_lift(e.everyday[0], e.paid[0]) * r.TIMES[code])
            assert (code == r.NOT_RUN) == (store not in e.shown) == (ratio[i] == 1)
            assert got.price(e, store, i, e.everyday[0]) == (e.paid[0] if code else e.everyday[0])
        assert all(v == 1 for i, v in enumerate(ratio) if i not in range(AT.start, AT.stop + r.A717_DIP_WEEKS))


def test_the_dip_is_its_share_of_the_last_weeks_lift_over_the_weeks_after(ran):
    got, moved = ran
    store = next(iter(got.events[0].shown))
    ratio = moved[store][SKU]
    after = [1 - ratio[i] for i in range(AT.stop, AT.stop + r.A717_DIP_WEEKS)]
    assert sum(after) == pytest.approx(r.A717_DIP / 100 * (ratio[AT.stop - 1] - 1)) and after[0] == pytest.approx(after[1])


def test_the_sisters_lose_their_share_of_the_lift_by_what_each_sells(ran):
    got, moved = ran
    store, i = next(iter(got.events[0].shown)), AT.start
    lift = SALES[SKU] * (moved[store][SKU][i] - 1)
    lost = {s: SALES[s] * (1 - moved[store][s][i]) for s in (SISTER, OTHER)}
    assert sum(lost.values()) == pytest.approx(r.A717_OWN / 100 * lift)
    assert lost[SISTER] / lost[OTHER] == pytest.approx(SALES[SISTER] / SALES[OTHER])


def test_a_phantom_event_moves_no_sale_and_no_price_at_any_store_and_keeps_what_it_would_have_sold():
    honest, never = response(), response({"PROMO-0001": cal.PHANTOM})
    for x in (honest, never):
        for store in STORES:
            ratio = x.settle(store, "RET-KROGER", shelf())
            if x is never:
                assert all(v == 1 for sales in ratio.values() for v in sales)
                assert all(x.price(x.events[0], store, i, 5.55) == 5.55 for i in AT)
            for i in AT:
                x.sold(x.events[0], store, i, SALES[SKU] * ratio[SKU][i])
    assert {row[5] for row in never.rows([{"Kroger": 1.0}])} == {"on_deal"} and never.clamps() == []
    assert set(never.on_deal) == set(honest.on_deal)
    for k, (units, paid) in honest.on_deal.items():
        assert never.on_deal[k] == [pytest.approx(units), pytest.approx(paid)]


def test_a_double_funded_event_sells_like_any_other():
    a, b = response(), response({"PROMO-0001": cal.DOUBLE_FUNDED})
    store = next(iter(a.events[0].shown))
    assert a.settle(store, "RET-KROGER", shelf()) == b.settle(store, "RET-KROGER", shelf())


def test_the_parts_add_up_to_what_the_chain_sold(ran):
    got, moved = ran
    level = 1.7
    for store in STORES:
        for i in AT:
            got.sold(got.events[0], store, i, round(level * SALES[SKU] * moved[store][SKU][i]))
    rows, whole = got.rows([{"Kroger": level}]), defaultdict(float)
    for _promo, sku, _a, week, _how, component, units, _d in rows:
        if sku == SKU and component != "on_deal" and week in [WEEKS[i] for i in AT]:
            whole[week] += units
    assert whole == pytest.approx({WEEKS[i]: got.actual["PROMO-0001", i] for i in AT})


def test_a_cut_under_wholesale_stops_there_and_is_written_down():
    deep = response(events=[(*EVENT[:5], 0.90, *EVENT[6:])])
    floor = float(c.wholesale_price("RET-KROGER", SKU, WEEKS[AT.start]))
    assert deep.events[0].paid == pytest.approx([floor] * len(AT))
    assert [dict(zip(r.LEDGER_COLUMNS, x))["error_type"] for x in deep.clamps()] == ["promo_clamp"] and response().clamps() == []


def test_one_events_draws_do_not_turn_on_another_event_or_on_the_shelf(ran):
    other = ("PROMO-0000", OTHER, *EVENT[2:])
    both = response(events=[other, ("PROMO-0002", *EVENT[1:])])
    assert both.events[1].shown == ran[0].events[0].shown != both.events[0].shown


def test_stores_run_events_inside_the_band_and_show_them_at_the_rows_incidence():
    sizes = [s for s, b, t in c.SHELF_BY_YEAR if (b, t) == ("Kroger", 0)]
    x = response(events=[(f"P{i}", sizes[i % len(sizes)], "RET-KROGER", *(d - timedelta(7 * (i // len(sizes))) for d in (EVENT[3], EVENT[4])),
                          *EVENT[5:]) for i in range(4 * len(sizes))])
    low, high = r.A418_EXECUTION
    assert all(low <= 100 * e.rate <= high for e in x.events)
    n = len(STORES)
    for e in x.events:
        assert abs(len(e.shown) - n * e.rate) < 5 * (n * e.rate * (1 - e.rate)) ** 0.5
    codes = [code for e in x.events for how in e.shown.values() for code in how]
    for k, share in enumerate(r.A716_SHOWN.values(), 1):
        p = share / 100
        assert abs(codes.count(k) / len(codes) - p) < 5 * (p * (1 - p) / len(codes)) ** 0.5
