"""The day an account pays a PO month, for the sizings, by two clocks. Nothing here is a built world's: the days are made up on the caller's stream.

BEFORE is what both wholesale seeders drew until 2026-12-24: days from the month's first, and a payment due after the window moved back to its last
day. NOW is the seeders' own rule (generation/seed_payment_days.py, owner queue 20261224-0545): A9.11's days, read through the bundle, from the
month's mean ship day. One due after the window does not come. A5.06's lead gives each PO its ship day; revisions and late shipments are left out."""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "generation"))
import seed_payment_days
from seed_config import WINDOW_END
from seed_orders import LEAD

BEFORE, NOW = CLOCKS = ("before", "A9.11")
DISTRIBUTORS = ("UNFI", "KeHE", "DPI")
RETAILER_DAYS, DISTRIBUTOR_DAYS = (25, 55), (28, 60)      # history: the old draws, from a month's first to its payment


def before(rng, name, year, month):
    return min(date(year, month, 1) + timedelta(days=rng.randint(*(DISTRIBUTOR_DAYS if name in DISTRIBUTORS else RETAILER_DAYS))), WINDOW_END)


def now(rng, name, pos, b):
    """The day `name` pays one month's `pos`, [(PO day, cents)]; None where none of them ships, or the day is after the window."""
    shipped = [(day + timedelta(days=rng.randint(*LEAD[name])), v) for day, v in pos]
    shipped = [(day, v) for day, v in shipped if day <= WINDOW_END and v]
    if not shipped:
        return None
    day, _held = seed_payment_days.pay_day(shipped, b.constant("group9_ledger", "DAYS_TO_PAY")[name])
    return day if day <= WINDOW_END else None


def paid(clock, rng, name, year, month, pos, b):
    return before(rng, name, year, month) if clock == BEFORE else now(rng, name, pos, b)


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
