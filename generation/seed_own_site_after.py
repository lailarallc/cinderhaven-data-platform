"""What follows an own-site order (plan U10; G4): its cost, its card, its fee, and the disputes and refunds that come back.

Readings ruled by the reviewer, 2026-12-19, for owner review (20261219-2350). Each mechanism draws on a stream of its own.
Orders are seed_own_site.plan()'s dicts; money is whole cents. seed_dtc.py writes the rows.
"""
from __future__ import annotations

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction

from seed_config import ALL_SKUS, LAUNCH_SKUS, SKU_PACKAGING, WINDOW_END, init_rng
from seed_ladder import CENTS
from seed_own_site import spread

CARD_SEED, SURCHARGE_SEED, DISPUTE_SEED, REFUND_SEED = 983, 984, 985, 986
OTHER_CARDS = (("amex", "discover"), (50, 50))           # A8.21's "other" 15 points; no row splits it
DISPUTE_REASONS = {"fraudulent": 40, "product_not_received": 25, "not_as_described": 20}       # A8.04, percent
CANCEL_REASON, CANCEL_SHARE = "subscription_canceled", 15                                      # A8.04, percent
WON = 12                                                 # A8.04, percent of contested cases; read as if all are contested
REFUNDED = 4.5                                           # A8.14, percent of orders
BREAKAGE = {True: 3.0, False: 0.8}                       # A8.14, percent of mostly-glass orders, and of the rest
BREAKAGE_REASON = "breakage_in_transit"
REFUND_REASONS = {"late_or_never_arrived": 25, "wrong_item": 15, "taste_or_quality": 15}       # A8.14's split of what breakage leaves
REFUND_WAIT = (3, 30)                                    # days from order to refund
WHOLE_ORDER = 0.7                                        # refunds that return the whole order
PART_OF_ORDER = (0.20, 0.80)                             # the rest return this much of it


FILLED = 2                                               # `unit_weights` is net, packaging, filled (A2.20)


def share_of(n: int, percent: float) -> int:
    return round(n * Fraction(str(percent)) / CENTS)


def mostly_glass(order) -> bool:
    """A glass order is mostly glass by value (ruling 20261219-2350); breakage's share of refunds follows from what is sold."""
    value = [(q * p, SKU_PACKAGING[s] == "glass") for s, q, p in order["lines"]]
    return sum(v for v, glass in value if glass) > sum(v for v, glass in value if not glass)


def cards(b, orders) -> None:
    """A8.21: each order's card, on its mix."""
    rng, mix = init_rng(CARD_SEED), b.constant("group8_dtc", "MIX")
    for o, net in zip(orders, rng.choices(list(mix), list(mix.values()), k=len(orders))):
        o["card"] = net if net != "other" else rng.choices(*OTHER_CARDS)[0]
        o["network"] = net


def costs(b, orders) -> None:
    """A8.12's parcel on the order's own filled weight and A8.13's 3PL on its own units (owner, 2026-12-22), and A8.12's
    surcharge on its share of each year's parcels.
    A8.11's payment is on `subtotal`, as the ledger charges it."""
    g8, g9 = (lambda n: b.constant("group8_dtc", n)), (lambda n: b.constant("group9_ledger", n))
    x = lambda v: Fraction(str(v))  # noqa: E731
    order = x(g9("CARTON")) + x(g9("PICK")) + x(g9("PACK_MATERIAL"))
    pound = x(g9("CASE_RATE")) / x(g9("CASE_LB"))
    unit = {p["sku"]: pound * x(p["unit_weights"][FILLED]) + x(g9("PER_UNIT")) for p in ALL_SKUS + LAUNCH_SKUS}
    often, extra = map(x, g8("SURCHARGE"))
    rng, by_year = init_rng(SURCHARGE_SEED), defaultdict(list)
    for o in orders:
        by_year[o["at"].year].append(o["order_id"])
    drew = {i for ids in by_year.values() for i in rng.sample(ids, round(often * len(ids)))}
    for o in orders:
        moved = sum(q * unit[s] for s, q, _p in o["lines"])
        o["shipped"] = round(CENTS * (order + moved + (extra if o["order_id"] in drew else 0)))
        o["fee"] = round(x(g9("PAYMENT")) * o["subtotal"])


def disputes(b, orders) -> list[dict]:
    """Group 8's disputes by network and month, each on an order of the month before. The window's first month has none: its
    orders came before the window. Those on the last month's orders come after it, and are not written."""
    rng, lag = init_rng(DISPUTE_SEED), b.constant("group8_dtc", "LAG")
    by = defaultdict(list)
    for o in orders:
        by[o["network"], f"{o['at']:%Y-%m}"].append(o)
    out = []
    for net, months in b.series("chargebacks_by_network").items():
        names = sorted(months)
        for name, before, n in zip(names[lag:], names, spread(round(sum(months[m] for m in names[lag:])), [months[m] for m in names[lag:]])):
            y, m = map(int, name.split("-"))
            out += [dict(order=o, day=date(y, m, rng.randint(1, monthrange(y, m)[1]))) for o in rng.sample(by[net, before], n)]
    out.sort(key=lambda c: (c["day"], c["order"]["order_id"]))
    boxes = [c for c in out if c["order"]["subscription"]]
    cancelled = {id(c) for c in rng.sample(boxes, share_of(len(out), CANCEL_SHARE))}
    rest = [c for c in out if id(c) not in cancelled]
    names = [r for r, n in zip(DISPUTE_REASONS, spread(len(rest), list(DISPUTE_REASONS.values()))) for _ in range(n)]
    reason = dict(zip(map(id, rest), rng.sample(names, len(names))))
    won = {id(c) for c in rng.sample(out, share_of(len(out), WON))}
    for c in out:
        c["reason"] = reason.get(id(c), CANCEL_REASON)
        c["outcome"] = "won" if id(c) in won else "lost"
    return out


def refunds(orders, disputed: set[str]) -> list[dict]:
    """A8.14's refunds, on orders nobody disputed, at rates over all orders. One due after the window is not written."""
    rng = init_rng(REFUND_SEED)
    free = [o for o in orders if o["order_id"] not in disputed]
    chosen = []
    for glass, rate in BREAKAGE.items():
        n = share_of(sum(mostly_glass(o) == glass for o in orders), rate)
        chosen += [(o, BREAKAGE_REASON) for o in rng.sample([o for o in free if mostly_glass(o) == glass], n)]
    broke = {o["order_id"] for o, _r in chosen}
    left = share_of(len(orders), REFUNDED) - len(chosen)
    others = rng.sample([o for o in free if o["order_id"] not in broke], left)
    names = [r for r, n in zip(REFUND_REASONS, spread(left, list(REFUND_REASONS.values()))) for _ in range(n)]
    chosen += zip(others, names)
    out = []
    for o, reason in sorted(chosen, key=lambda x: x[0]["number"]):
        at = o["at"] + timedelta(days=rng.randint(*REFUND_WAIT))
        back = o["total"] if rng.random() < WHOLE_ORDER else round(o["total"] * rng.uniform(*PART_OF_ORDER))
        if at.date() <= WINDOW_END:
            out.append(dict(order=o, at=at, cents=back, reason=reason))
    return out


def plan(b, orders) -> dict:
    """Adds each order's card, cost, fee and status; returns the disputes and refunds."""
    cards(b, orders)
    costs(b, orders)
    back = disputes(b, orders)
    refunded = refunds(orders, {c["order"]["order_id"] for c in back})
    returned = {r["order"]["order_id"]: r["cents"] for r in refunded}
    for o in orders:
        got = returned.get(o["order_id"])
        o["status"] = "paid" if got is None else "refunded" if got == o["total"] else "partially_refunded"
    return {"disputes": back, "refunds": refunded}
