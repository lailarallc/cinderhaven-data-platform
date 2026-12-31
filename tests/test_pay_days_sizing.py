"""docs/sizing/pay_days.py's two clocks, and the two sizings that read them, on made-up orders. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / d) for d in ("generation", "docs/sizing")]
import all_claims  # noqa: E402
import over_settlement as sized  # noqa: E402
import pay_days  # noqa: E402
from seed_config import WINDOW_END  # noqa: E402
from seed_orders import LEAD  # noqa: E402

B, DAY = sized.b, timedelta(days=1)
TERMS = B.constant("group9_ledger", "DAYS_TO_PAY")


@pytest.mark.parametrize("name", sorted(LEAD))
def test_now_an_account_pays_its_a9_11_days_after_shipping_or_not_at_all(name):
    for m in range(1, 13):
        po, (low, high) = date(2025, m, 15), LEAD[name]
        day = pay_days.now(random.Random(m), name, [(po, 100)], B)
        if po + (high + TERMS[name]) * DAY <= WINDOW_END:
            assert po + (low + TERMS[name]) * DAY <= day <= po + (high + TERMS[name]) * DAY
        if po + (low + TERMS[name]) * DAY > WINDOW_END:
            assert day is None
    assert pay_days.now(random.Random(1), name, [(WINDOW_END, 100)], B) is None       # nothing of it shipped


def test_before_a_payment_due_after_the_window_was_moved_back_to_its_last_day():
    days = [pay_days.before(random.Random(i), "UNFI", 2025, 12) for i in range(50)]
    assert max(days) == WINDOW_END and days.count(WINDOW_END) > 25


def test_a_month_with_no_payment_and_one_with_none_after_it_are_counted_apart():
    own = date(2025, 3, 1)
    got = sized.settle(random.Random(1), [(100.0, own), (200.0, None), (400.0, own + 61 * DAY)], [own, own + 61 * DAY])
    assert got["months"] == got["late"] == 1 and got["longest"] == 61
    assert got[sized.UNPAID][0] == got[sized.NONE_AFTER][0] == 1
    assert 16 <= got[sized.UNPAID][1] <= 30 and 32 <= got[sized.NONE_AFTER][1] <= 60 and 8 <= got["late $"] <= 15


def test_an_account_that_pays_order_by_order_takes_it_by_day_sixty_or_never():
    own = date(2025, 3, 1)
    at = lambda n, by_order: sized.settle(random.Random(1), [(100.0, own)], [own, own + n * DAY], by_order)  # noqa: E731
    assert at(60, True)["months"] == 1 and at(61, False)["late"] == 1
    assert at(61, True)["months"] == 0 and at(61, True)[sized.MISSED][0] == 1 and at(29, True)[sized.NONE_AFTER][0] == 1


def test_one_window_leaves_no_month_out_on_either_clock():
    months = sum(12 for a in sized.g9("SHARE") if a != "small" for t in range(3) if sized.trade(a, t))
    seen = {clock: sized.wholesale(0, clock) for clock in pay_days.CLOCKS}
    assert all(w["months"] + w[sized.UNPAID][0] + w[sized.NONE_AFTER][0] == months for w in seen.values())
    assert seen[pay_days.BEFORE][sized.UNPAID][0] == 0 < seen[pay_days.NOW][sized.UNPAID][0]


def test_the_claims_sizing_prints_what_never_lands_and_what_lands_late(monkeypatch, capsys):
    monkeypatch.setattr(all_claims, "DRAWS", 2)
    monkeypatch.setattr(all_claims, "blend", lambda *_: [(100.0, 10.0), (100.0, 12.0)])
    orders = [["RET-KROGER", str(date(y, m, 5)), 1_000_000.0] for y in (2023, 2024, 2025) for m in range(1, 13)]
    claims = [["P1", "RET-KROGER", "S", "2024-03-01", "2024-03-09", "billback", 10.0], ["P2", "RET-KROGER", "S", "2025-12-20", "2025-12-31", "billback", 7.0]]
    for clock in pay_days.CLOCKS:
        all_claims.size(clock, [1], [{"claims": claims, "orders": orders}], B)
        out = capsys.readouterr().out
        assert all_claims.NONE_LEFT in out and "days after the event" in out
