"""What each promotion costs, and every billback and MCB claimed for one, right and wrong alike (plan U11 slice 9; A4.13, A4.18, A4.31, A4.33).
Owner, 2026-12-23: a promotion costs the registered allowance rates on wholesale, and the chain carries the rest of the shelf cut.
Owner queue 20261223-2020 to 2022, 2245 and 2316, ruled by the reviewer, for owner review.

**Cost** (`event_cost`, the one place): A4.13's middle rates on what the account paid for the units that sold on the event. An MCB window
uses its own rate, which raw prints, drawn evenly in A4.13's band. A retail event's cost goes to raw.promotions.promo_cost. A phantom's is
what it would have cost had it run, worked out the same way.

**Claims.** Every event claimed on is one claim, worth its own billback or MCB, and one row in raw. Three things go wrong with one: the
promotion never ran, it was billed a second time (seed_promo_calendar.marks), which is a second row, or it was billed at the wrong rate type
(A4.33), over by the registered spread, which is one whole row at the wrong rate. A claim can hold two errors: truth names both, and `parts`
splits its dollars between them. Scan-down is settled on units scanned, so nobody claims it wrongly here. A4.13 and A4.30 give an MCB claim
to its distributor.

**When.** A distributor claims monthly (A4.30, every distributor alike) and is paid its 30 to 60 days later. No row gives a retailer's
lag. Claims are placed in the order of their days, never by whether they are right: each goes on its account's first payment from its day on
that has room for it, else the next, off an order in that payment. One that finds none before the ledger or the account ends is not written.

**Inside the card.** A claim is a part of its payment's trade allowance, never on top of it: the allowance, the other deductions, the residual
and the net are worked out without the claims and do not move. `over_the_card` names a payment whose claims come to more than its allowance,
and the seeders stop on one. The old random billbacks, which sat on top of the card, are not written.

**Disputes.** Cinderhaven argues over the wrong part of a wrong claim and nothing else (`argued`): a right claim never reaches its clerk.

No raw row says a claim is right or wrong; truth.deduction_errors does. SWITCHED OFF (CLAIMS_ON).
"""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import date, timedelta

import seed_orders
import seed_promo_calendar as calendar
import seed_promo_response as response
from seed_config import WINDOW_START, keyed_rng, wholesale_price
from seed_error_injection import LEDGER_END
from seed_ladder import CENTS, PERCENT, cents

CLAIMS_ON = False
CLAIM_SEED, WRONG_RATE_SEED = 1205, 1204                 # a distributor's lag; which claims are at the wrong rate: a stream an event
A413_OFF_INVOICE, A413_SCAN_DOWN = (8, 12), (1, 3)       # A4.13: % of the wholesale value of the units on promotion
A430_LAG_DAYS = (30, 60)                                 # A4.30
A413_EVERYDAY, A413_COOP = {"RET-WALMART": 3}, (1, 2)    # A4.13: % of gross on the account, Walmart's everyday allowance; % of gross
A430_SWELL, SWELL_AT = (1.5, 2), ("DIST-UNFI", "DIST-KEHE")     # A4.30: % of their purchases. A11.13 puts it on the trade side
KIND = "promo_billback"                                  # the deduction's type in raw
PHANTOM, DOUBLE, WRONG = "phantom_promotion", "double_funded_event", "wrong_rate_claim"
REASONS = (PHANTOM, DOUBLE, WRONG)
OF_MARK = {calendar.PHANTOM: PHANTOM, calendar.DOUBLE_FUNDED: DOUBLE}
MCB, BILLBACK, OFF_INVOICE, SCAN_DOWN = "mcb", "billback", "off_invoice", "scan_down"
CLAIMED = (BILLBACK, MCB)                                # A4.31's two: an off-invoice allowance is on the invoice


@dataclass(frozen=True)
class Event:
    """`value`: what the account paid for the units on it, $."""
    event_id: str
    account: str
    sku: str
    first: date
    last: date
    funding: str
    value: float
    rate: float | None = None            # an MCB window's own

    @property
    def key(self) -> tuple:
        return self.account, self.sku, self.first


@dataclass(frozen=True)
class Claim:
    event_id: str
    account: str
    sku: str
    day: date                            # taken from the first payment with room received from this day on
    amount: float
    reasons: tuple[str, ...] = ()        # what is wrong with it: truth's, and never read by `placed`
    copy: int = 0                        # 1: the event's second bill


def _middle(band) -> float:
    return sum(band) / len(band)


def event_cost(e: Event, b) -> dict[str, float]:
    """{allowance: $}, what the event costs Cinderhaven. The only place a rate meets an event."""
    if e.funding == MCB:
        return {MCB: e.value * e.rate}
    rate = {BILLBACK: _middle(b.constant("group10_floors", "A413_BILLBACK")), OFF_INVOICE: _middle(A413_OFF_INVOICE) / PERCENT}
    return {e.funding: e.value * rate[e.funding], SCAN_DOWN: e.value * _middle(A413_SCAN_DOWN) / PERCENT}


def promo_costs(events: Iterable[Event], b) -> dict[str, float]:
    """{promo_id: promo_cost}, to the cent."""
    return {e.event_id: cents(sum(event_cost(e, b).values())) / CENTS for e in events if e.funding != MCB}


def bridge(account: str, purchases: float, spent: dict[str, float], card: float) -> dict[str, float]:
    """One account-year's rate-card trade as named lines, each on its own row, then what no row carries: the shortfall, never spread and
    never closed (owner, 2026-12-23). `spent`: its events' costs by allowance. Slotting and free-fill (A4.16, A4.17) are not here: A4.14's
    14% leaves them out."""
    share = lambda rate: purchases * rate / PERCENT  # noqa: E731
    lines = {"billback (A4.13)": spent.get(BILLBACK, 0.0), "off-invoice (A4.13)": spent.get(OFF_INVOICE, 0.0),
             "scan-down (A4.13)": spent.get(SCAN_DOWN, 0.0), "distributor chargeback on deals, MCB (A4.13)": spent.get(MCB, 0.0),
             "everyday allowance (A4.13)": share(A413_EVERYDAY.get(account, 0)), "ad, display and other coop (A4.13)": share(_middle(A413_COOP)),
             "swell in lieu of returns (A4.30, A11.13)": share(_middle(A430_SWELL)) if account in SWELL_AT else 0.0}
    return lines | {"shortfall": card - sum(lines.values())}


def overbilled(b) -> float:
    """A4.33: what a claim at the wrong rate type takes over the authorized one, as a share of it: A4.13's billback against its MCB."""
    billback, mcb = (_middle(b.constant("group10_floors", n)) for n in ("A413_BILLBACK", "A413_MCB"))
    return billback / mcb - 1


def parts(amount: float, reasons: Iterable[str], over: float) -> dict[str, float]:
    """{error: $}: what each error on a claim is worth, adding up to what should not have been taken. The one place a claim's row is split. A
    wrong rate is the excess over the agreed one; a claim that never should have been made is worth the rest, or the whole."""
    reasons, whole = set(reasons), cents(amount)
    agreed = cents(amount / (1 + over)) if WRONG in reasons else whole
    return {r: (whole - agreed if r == WRONG else agreed) / CENTS for r in sorted(reasons)}


def argued(deductions: Iterable[dict], b) -> list[dict]:
    """The deductions Cinderhaven can dispute, each at the dollars it disputes. `errors`: the partner's mistakes on it, or None."""
    over, out = overbilled(b), []
    for d in deductions:
        if d["type"] != KIND:
            out.append(d)
        elif d["errors"]:
            out.append(dict(d, amount=cents(sum(parts(d["amount"], d["errors"], over).values())) / CENTS))
    return out


def claims(events: Iterable[Event], marks: dict[str, str], b) -> list[Claim]:
    """Every claim, right and wrong. Each event draws on its own streams, so no event moves another's."""
    rate, over, out = b.constant("group10_floors", "WRONG_RATE"), overbilled(b), []
    for e in events:
        if e.funding not in CLAIMED:
            continue
        due, day, mark = event_cost(e, b)[e.funding], e.last, OF_MARK.get(marks.get(e.event_id))
        if not cents(due):
            continue                     # nothing sold on it
        if e.funding == MCB:
            day += timedelta(days=keyed_rng(CLAIM_SEED, *e.key).randint(*A430_LAG_DAYS))
        whole = due * (1 + over)
        bad = keyed_rng(WRONG_RATE_SEED, *e.key).random() < rate and parts(whole, (WRONG,), over)[WRONG] > 0
        one = Claim(e.event_id, e.account, e.sku, day, cents(whole if bad else due) / CENTS, (PHANTOM,) * (mark == PHANTOM) + (WRONG,) * bad)
        out.append(one)
        if mark == DOUBLE:
            out.append(replace(one, amount=cents(due) / CENTS, reasons=(DOUBLE,), copy=1))
    return out


def placed(found: Iterable[Claim], paid: Iterable[tuple[str, str, date]], orders: dict[str, list[tuple[date, str, set]]],
           allowance: dict[str, float]) -> list[tuple[Claim, str, str, date]]:
    """[(claim, order id, remittance id, the day it is deducted)]. `paid`: (remittance, account, day received); `orders`: {remittance:
    its shipped orders as (day, id, sizes)}; `allowance`: {remittance: its trade allowance}, which its claims share out. In the order of the
    claims' days, on the first payment with room, off its last order with the claim's size, or its last order. It never reads `reasons`:
    a rule that did would show in raw which claims are wrong."""
    by_account, room = defaultdict(list), {rem: cents(v) for rem, v in allowance.items()}
    for rem, account, day in paid:
        if orders.get(rem) and day <= LEDGER_END:
            by_account[account].append((day, rem))
    for v in by_account.values():
        v.sort()
    out = []
    for c in sorted(found, key=lambda c: (c.day, c.event_id, c.copy)):
        lands = next((x for x in by_account[c.account] if x[0] >= c.day and room[x[1]] >= cents(c.amount)), None)
        if lands:
            room[lands[1]] -= cents(c.amount)
            _has, _day, order = max((c.sku in sizes, day, order) for day, order, sizes in orders[lands[1]])
            out.append((c, order, lands[1], lands[0]))
    return out


def over_the_card(claimed: Iterable[tuple[str, float]], allowance: dict[str, float]) -> list[str]:
    """The payments whose claims come to more than the trade allowance they are part of. `claimed`: (remittance, $)."""
    total = defaultdict(int)
    for rem, amount in claimed:
        total[rem] += cents(amount)
    return sorted(rem for rem, v in total.items() if v > cents(allowance[rem]))


def check_the_card(claimed: Iterable[tuple[str, float]], allowance: dict[str, float]) -> None:
    if over := over_the_card(claimed, allowance):
        raise RuntimeError(f"trade claims come to more than the allowance they are part of on {', '.join(over)}: bring it sized, move no cost")


def bought(sales: dict, invoiced: dict[tuple[str, int], float], price=wholesale_price) -> dict[tuple[str, int], float]:
    """{(account, year): what it paid for each $ of its sales at wholesale}: an account orders ahead, and a year's dollars are A5.38's."""
    sold = defaultdict(float)
    for a, s in sales.items():
        for sku, weeks in s.units.items():
            for w, n in weeks.items():
                sold[a, w.year] += n * float(price(a, sku, w))
    return {k: invoiced.get(k, 0.0) / v for k, v in sold.items() if v}


def retail_events(cur, sales, invoiced, b) -> list[Event]:
    """raw.promotions with what each sold on deal (truth.promo_events: a phantom's is what it would have sold)."""
    cur.execute("SELECT promo_id, week_ending, sum(units) FROM truth.promo_events WHERE component = 'on_deal' GROUP BY 1, 2 ORDER BY 1, 2")
    units = defaultdict(dict)
    for promo_id, w, n in cur.fetchall():
        units[promo_id][w] = float(n)
    cur.execute("SELECT promo_id, retailer_id, sku, start_week, end_week, funding_mechanism FROM raw.promotions ORDER BY 1")
    pays, leg = bought(sales, invoiced), seed_orders.leg_units(b)
    # Whole Foods buys part of its sales through UNFI (A7.30), which has its own allowances
    own = lambda a, w: 1 - leg[min(w.year - WINDOW_START.year, len(leg) - 1)] if a == "RET-WHOLEFOODS" else 1.0  # noqa: E731
    return [Event(i, a, sku, first, last, funding, sum(n * own(a, w) * float(wholesale_price(a, sku, w)) * pays.get((a, w.year), 0.0)
                                                       for w, n in units[i].items()))
            for i, a, sku, first, last, funding in cur.fetchall()]


def mcb_events(cur, sales, invoiced) -> list[Event]:
    """raw.distributor_mcb_windows with what each distributor's stores sold of the size in the window."""
    cur.execute("SELECT mcb_id, distributor_id, sku, start_date, end_date, mcb_rate_pct FROM raw.distributor_mcb_windows ORDER BY 1")
    pays = bought(sales, invoiced)
    return [Event(i, a, sku, first, last, MCB, sum(n * float(wholesale_price(a, sku, w)) * pays.get((a, w.year), 0.0)
                                                   for w, n in (sales[a].units.get(sku, {}) if a in sales else {}).items() if first <= w <= last),
                  float(rate)) for i, a, sku, first, last, rate in cur.fetchall()]


def drawn_marks(cur, b) -> dict[str, str]:
    """The marks drawn again (seed_promo_calendar.marks): the same call on the same rows."""
    cur.execute(response.EVENTS_SQL)
    events = cur.fetchall()
    cur.execute("SELECT mcb_id, sku, distributor_id, start_date, end_date, mcb_rate_pct FROM raw.distributor_mcb_windows ORDER BY 1")
    return calendar.marks(events, cur.fetchall(), b)


def plan(cur, channel: str, invoiced: dict[tuple[str, int], float], b) -> list[Claim]:
    """One channel's claims, and for the retailers each event's cost written to raw.promotions. Call it only when CLAIMS_ON."""
    if not (response.RESPONSE_ON and calendar.MARKS_ON):
        raise RuntimeError("the claims are on and the response or the marks are off: an event with no sales has no cost")
    sales = seed_orders.load_sales(cur)
    events = retail_events(cur, sales, invoiced, b) if channel == "retailer" else mcb_events(cur, sales, invoiced)
    if channel == "retailer":
        cur.executemany("UPDATE raw.promotions SET promo_cost = %s WHERE promo_id = %s", [(v, i) for i, v in promo_costs(events, b).items()])
    return claims(events, drawn_marks(cur, b), b)


def taken(cur, channel: str, orders: list[tuple], billed: dict[str, float], payment_of: dict[str, str], sizes: dict[str, set], paid: list[tuple],
          allowance: dict[str, float], b) -> list:
    """`placed` for a seeder, from its own rows. `orders`: (id, account, _, PO date, ...); `billed`: what each was invoiced; `payment_of`: the
    remittance of each SHIPPED order paid inside the window; `sizes`: what each came to; `paid`: its remittances; `allowance`: the trade allowance on each."""
    invoiced, on_payment = defaultdict(float), defaultdict(list)
    for o in orders:
        day = date.fromisoformat(o[3])
        invoiced[o[1], day.year] += billed.get(o[0], 0.0)
        if o[0] in payment_of:
            on_payment[payment_of[o[0]]].append((day, o[0], sizes[o[0]]))
    return placed(plan(cur, channel, invoiced, b), [(r[0], r[1], date.fromisoformat(r[2])) for r in paid], on_payment, allowance)
