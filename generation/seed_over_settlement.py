"""What a retailer's or distributor's order accrues in trade: A11.29's card on what it invoiced, in the order's own `trade_allowance`, paid
or not, as a small account's order has always carried it. A month's orders add up to the card on that month's payment to the cent (owner
queue 20261223-2140 and 20261224-0545, ruled by the reviewer, for owner review). What was taken is on the payment: never add the two.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable

from seed_ladder import CENTS, cents


def stored(dollars: float) -> float:
    """To the cent, by the rule finalize_remittances keeps a payment's trade: the two must not part on a half cent."""
    return float(f"{dollars:.2f}")


def accrued(orders: Iterable[tuple], billed: dict[str, float], rate: Callable[[str, int], float]) -> dict[str, float]:
    """{order: its trade, $}. `orders`: (id, account, _, PO date, ...); `rate`: an account's card in a year. Each order takes the step the
    month's running total makes, so none is a cent off its own card and the month's orders add up to the month's."""
    out, run, had = {}, defaultdict(float), defaultdict(int)
    for order, account, _po, day, *_ in orders:
        year, month, _ = map(int, day.split("-"))
        key = account, year, month
        run[key] += billed.get(order, 0.0)
        due = cents(stored(rate(account, year) * stored(run[key])))
        out[order] = (due - had[key]) / CENTS
        had[key] = due
    return out
