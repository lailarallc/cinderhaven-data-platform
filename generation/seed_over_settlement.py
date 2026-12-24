"""What an account takes in trade above what its orders accrued (plan U11 slice 9; A4.15, A4.30). Owner queue 20261223-2140, ruled by the
reviewer, for owner review.

**Accrued** (`accrued`, always written): A11.29's card on what each retailer and distributor order invoiced, in the order's own
`trade_allowance`, as a small account's order has always carried it. A month's orders add up to the card on that month's payment to the cent.

**Taken** (`taken`, behind OVERSETTLE_ON): one even draw in A4.15's 8 to 15% an account and order month, on what the month accrued, on a stream of
its own. It is taken once, whole, on the account's first payment at least 30 days after the month's own payment (A4.30). A retailer or a distributor
pays once a month or less, so in some months no payment falls inside the row's 30 to 60 days, and the next one takes it. A small account pays order
by order, a few times a year: it takes the excess on a payment 30 to 60 days on, or never (owner queue 20261224-0705). A payment too small to carry
the top of the band is passed over. A month not paid inside the window, or whose turn never comes, is never taken: nothing is written.

It lands in the payment's own `trade_allowance`, up, and its net, down by the same cents. No raw column names it: a reader compares the two. It is
trade and not an error, so it is in no truth table and no sum of `financial_impact`. A small account pays order by order, so its month is paid when
the last of the month's orders is. SWITCHED OFF.
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, timedelta

from seed_config import keyed_rng
from seed_ladder import CENTS, PERCENT, cents
from seed_trade_claims import A430_LAG_DAYS

OVERSETTLE_ON = False
OVERSETTLE_SEED = 1206                                   # an account and order month's own stream
A415_EXCESS = (8, 15)                                    # A4.15: % of what the month accrued


@dataclass(frozen=True)
class Month:
    """`accrued` in cents. `paid`: the day of the month's own payment, None where the ledger ends first."""
    account: str
    year: int
    month: int
    accrued: int
    paid: date | None


@dataclass(frozen=True)
class Payment:
    """`net`: what it pays before any excess, in cents."""
    remittance: str
    account: str
    day: date
    net: int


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


def share(m: Month) -> float:
    """The month's own draw, %."""
    return keyed_rng(OVERSETTLE_SEED, m.account, m.year, m.month).uniform(*A415_EXCESS)


def taken(months: Iterable[Month], payments: Iterable[Payment], latest: int | None = None) -> tuple[dict[str, int], list[Month]]:
    """({payment: cents it takes over the card}, the months no payment takes). `latest`: the last day after a month's own payment its excess can
    be taken; None, any later payment will do."""
    room, by_account, out, left = {}, defaultdict(list), defaultdict(int), []
    for p in sorted(payments, key=lambda p: (p.day, p.remittance)):
        room[p.remittance] = p.net
        by_account[p.account].append(p)
    for m in sorted(months, key=lambda m: (m.year, m.month, m.account)):
        if not m.accrued:
            continue
        top = round(m.accrued * A415_EXCESS[1] / PERCENT)
        on = next((p.remittance for p in by_account[m.account]
                   if m.paid and p.day >= m.paid + timedelta(days=A430_LAG_DAYS[0]) and room[p.remittance] >= top
                   and (latest is None or p.day <= m.paid + timedelta(days=latest))), None)
        if on is None:
            left.append(m)
            continue
        room[on] -= top
        out[on] += round(m.accrued * share(m) / PERCENT)
    return dict(out), left


def on_payments(rows: list[tuple], month_of: dict[str, tuple[str, int, int]], accrual: dict[tuple[str, int, int], int],
                columns: tuple[str, ...]) -> tuple[list[tuple], float]:
    """(a seeder's finished remittances with the excess on them, the $ of it). `month_of`: {remittance: (account, year, month)}, one each;
    `accrual`: cents by that month; `columns`: what a row holds, in order."""
    net, deductions, trade = map(columns.index, ("net", "deductions", "trade"))
    named = [dict(zip(columns, r)) for r in rows]
    paid = {month_of[r["remittance"]]: date.fromisoformat(r["day"]) for r in named}
    months = [Month(*k, v, paid.get(k)) for k, v in accrual.items()]       # one not paid inside the window is never taken
    more, _ = taken(months, [Payment(r["remittance"], r["account"], date.fromisoformat(r["day"]), cents(r["net"])) for r in named])
    out = []
    for r in rows:
        r, extra = list(r), more.get(r[0], 0)
        for at, sign in ((net, -1), (deductions, 1), (trade, 1)):
            r[at] = (cents(r[at]) + sign * extra) / CENTS
        out.append(tuple(r))
    return out, sum(more.values()) / CENTS


def by_month(orders: Iterable[tuple], trade: dict[str, float]) -> dict[tuple[str, int, int], int]:
    """{(account, year, month): cents its orders accrued}."""
    out = defaultdict(int)
    for order, account, _po, day, *_ in orders:
        out[account, int(day[:4]), int(day[5:7])] += cents(trade[order])
    return dict(out)
