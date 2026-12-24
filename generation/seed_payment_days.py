"""The day a retailer or distributor pays a PO month: A9.11's days, counted from shipping (owner queue 20261224-0545, ruled by the
reviewer, for owner review).

One payment covers one account's orders of one PO month. It lands the account's A9.11 days after the month's mean ship day, weighted by what
each shipment invoiced, to the nearest whole day (a half goes up), and never before the month's last shipment. A payment due after the
window has not happened: it is not written, and its orders are open receivables. A month that invoiced nothing has nothing to pay.
"""
from __future__ import annotations

from datetime import date

import realism_bundle
from seed_config import WINDOW_END
from seed_ladder import SHARE_ACCOUNT, cents


def pay_day(invoices: list[tuple[date, int]], days: int) -> tuple[date, bool]:
    """(the day, whether the last shipment held it back). `invoices`: (ship day, cents) for one account's PO month, some of it invoiced."""
    total = sum(v for _, v in invoices)
    mean, rest = divmod(sum(d.toordinal() * v for d, v in invoices), total)
    day, last = date.fromordinal(mean + (rest + rest >= total) + days), max(d for d, _ in invoices)
    return max(day, last), day < last


def received(account: str, month_orders: list[tuple], billed: dict[str, float], shipped: dict[str, str]) -> date | None:
    """The day `account` pays these orders; None where it invoiced nothing or the day is after the window. `shipped`: order -> its ship day."""
    invoices = [(date.fromisoformat(shipped[o[0]]), cents(billed[o[0]])) for o in month_orders if o[0] in shipped and billed.get(o[0])]
    if not invoices:
        return None
    day, _held = pay_day(invoices, realism_bundle.load().constant("group9_ledger", "DAYS_TO_PAY")[SHARE_ACCOUNT[account]])
    return day if day <= WINDOW_END else None
