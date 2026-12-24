"""Amazon's writer (plan U13): the year's dollars, jars and seven fees land to the cent, and the search that lands them."""
from __future__ import annotations

import sys
from collections import Counter
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import realism_bundle  # noqa: E402
import seed_marketplace as sm  # noqa: E402

G9 = "group9_ledger"


@pytest.fixture(scope="module")
def bundle():
    return realism_bundle.load()


@pytest.fixture(scope="module")
def rows(bundle):
    return sm.plan(bundle)


def _cents(x) -> int:
    return round(float(x) * 100)


def test_each_years_orders_land_group_9s_dollars_and_whole_jars(bundle, rows):
    got, jars = Counter(), Counter()
    for _, _, day, units, value in rows["raw.amazon_orders"]:
        got[int(day[:4])] += _cents(value)
        jars[int(day[:4])] += units
    g9 = lambda n: bundle.constant(G9, n)  # noqa: E731
    assert got == {sm.WINDOW_START.year + t: _cents(g9("amazon_dollars")(t)) for t in range(len(g9("GROSS")))}
    assert jars == {sm.WINDOW_START.year + t: round(g9("real_amz")(t)) for t in range(len(g9("GROSS")))}


def test_each_fee_type_sums_to_group_9s_component_by_year(bundle, rows):
    got = Counter()
    for _, _, _, kind, day, amount in rows["raw.amazon_fees"]:
        got[int(day[:4]), kind] += _cents(amount)
    fees = bundle.constant(G9, "marketplace_fees")
    want = {(sm.WINDOW_START.year + t, kind): _cents(fees(t)[k] * 1e6)
            for t in range(len(bundle.constant(G9, "GROSS"))) for k, kind in sm.FEE_TYPE.items()}
    assert got == want


def test_an_order_is_one_listed_size_and_its_header_is_its_line(bundle, rows):
    lines = {oid: (sku, n, total) for oid, sku, n, _, total in rows["raw.amazon_order_lines"]}
    assert len(lines) == len(rows["raw.amazon_order_lines"])
    assert all(lines[o[0]][1:] == o[3:] for o in rows["raw.amazon_orders"])
    sizes = {p["sku"]: (p["kind"], p["size_index"]) for p in sm.ALL_SKUS + sm.LAUNCH_SKUS}
    off = {(k, bundle.constant("group10_floors", "A203_SIZE")[k].index(oz))
           for k, oz in bundle.constant("group10_floors", "amazon_unlisted")()}
    assert not {sizes[s] for s, _, _ in lines.values()} & off


def test_per_order_fees_carry_their_order_and_fall_on_its_day_and_monthly_fees_carry_none(rows):
    day = {o[0]: o[2] for o in rows["raw.amazon_orders"]}
    for _, _, oid, kind, when, _ in rows["raw.amazon_fees"]:
        assert (oid is not None) == (kind in ("referral", "fba_fulfillment", "returnless_refund"))
        assert oid is None or day[oid] == when


def test_the_peak_window_is_15_october_to_14_january():
    assert [sm.in_peak(d) for d in (date(2023, 10, 14), date(2023, 10, 15), date(2024, 1, 14), date(2024, 1, 15))] == \
        [False, True, True, False]


def test_close_moves_few_orders_and_lands_every_component():
    vector = {"a": (1, 899, 72), "b": (2, 1798, 270), "c": (3, 3447, 517), "d": (1, 1049, 84)}
    counts = Counter(a=500, b=300, c=200, d=100)

    def total():
        return tuple(sum(n * vector[k][i] for k, n in counts.items()) for i in range(3))
    before = counts.copy()
    counts.update(a=2, c=1)
    counts.subtract(b=2, d=1)
    target, counts = total(), before.copy()      # what six orders' moves make, so it can be reached
    sm.close(counts, vector, target)
    assert total() == target and sum(abs(counts[k] - before[k]) for k in counts) <= 12


def test_close_says_so_when_no_orders_reach_the_target():
    with pytest.raises(RuntimeError, match="no six orders"):
        sm.close(Counter(a=10), {"a": (2,)}, (21,))


def test_close_never_takes_a_count_past_its_ceiling():
    with pytest.raises(RuntimeError, match="left to move"):
        sm.close(Counter(a=2), {"a": (1,)}, (4,), ceiling=Counter(a=3))


def test_the_same_seed_writes_the_same_rows(bundle, rows):
    assert sm.plan(bundle) == rows


def event_problems(rows) -> set[str]:
    """raw.marketplace_events against the fee rows: one refund event a returnless fee, and the same refund. The Buy Box losses are test_listings'."""
    fees = {f[0]: f for f in rows["raw.amazon_fees"] if f[3] == "returnless_refund"}
    size = {line[0]: line[1] for line in rows["raw.amazon_order_lines"]}
    out, seen = set(), Counter()
    for _, account, day, kind, sku, shop, amount, _, notes in rows["raw.marketplace_events"]:
        if kind == "buy_box_loss" and notes.rpartition(" ")[2].startswith("LST-"):
            continue
        fee = fees.get(notes.rpartition(" ")[2])
        if fee is None:
            out.add("an event with no fee")
            continue
        seen[fee[0]] += 1
        if (account, fee[2] in notes, sku, day, _cents(amount)) != (fee[1], True, size[fee[2]], fee[4], _cents(fee[5])):
            out.add("not its fee's refund")
        if (kind, shop) != ("customer_return_refund", None):
            out.add("not a refund")
    if set(seen) != set(fees) or max(seen.values()) > 1:
        out.add("not one event a fee")
    ids, days = [e[0] for e in rows["raw.marketplace_events"]], [e[2] for e in rows["raw.marketplace_events"]]
    if ids != [f"MKE-{i:05d}" for i in range(1, len(ids) + 1)] or days != sorted(days):
        out.add("not numbered by day")
    return out


def test_every_returnless_refund_has_its_event(rows):
    assert event_problems(rows) == set() and rows["raw.marketplace_events"]


COL = {name: i for i, name in enumerate(sm.COLUMNS["raw.marketplace_events"])}


@pytest.mark.parametrize("column, change, said", [
    ("amount", lambda v: v + 0.01, "not its fee's refund"),
    ("event_date", lambda v: str(date.fromisoformat(v).replace(year=2022)), "not its fee's refund"),
    ("sku", lambda v: "another", "not its fee's refund"),
    ("notes", lambda v: v[:-1] + "x", "an event with no fee"),
    ("event_type", lambda v: "buy_box_loss", "not a refund"),
    ("event_id", lambda v: "EV-1", "not numbered by day")])
def test_an_event_that_is_not_its_fee_is_found(rows, column, change, said):
    events = rows["raw.marketplace_events"]
    at = next(i for i, e in enumerate(events) if e[COL["event_type"]] == "customer_return_refund")
    changed = tuple(change(v) if i == COL[column] else v for i, v in enumerate(events[at]))
    assert said in event_problems({**rows, "raw.marketplace_events": [*events[:at], changed, *events[at + 1:]]})


def test_a_refund_with_no_event_and_one_with_two_are_found(rows):
    events = rows["raw.marketplace_events"]
    last = max(i for i, e in enumerate(events) if e[COL["event_type"]] == "customer_return_refund")
    assert "not one event a fee" in event_problems({**rows, "raw.marketplace_events": [*events[:last], *events[last + 1:]]})
    assert "not one event a fee" in event_problems({**rows, "raw.marketplace_events": [*events, events[last]]})


def test_the_complaint_takes_its_days_number_among_the_refunds(rows):
    """Disaster 2's one event: read back from the database its fields are dates and Decimals, and its id is like any other."""
    from decimal import Decimal
    plain = [(e[1], date.fromisoformat(e[2]), *e[3:6], e[6] and Decimal(str(e[6])), *e[7:]) for e in rows["raw.marketplace_events"]]
    complaint = ("MKT-FAIRE", date(2025, 5, 26), "channel_conflict_complaint", None, "SA-1", None, "declined", None)
    got = sm.numbered([*plain, complaint])
    at = next(i for i, e in enumerate(got) if e[3] == "channel_conflict_complaint")
    assert 0 < at < len(got) - 1 and got[at][0] == f"MKE-{at + 1:05d}" and got[at - 1][2] <= date(2025, 5, 26) <= got[at + 1][2]
