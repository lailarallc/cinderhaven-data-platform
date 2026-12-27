"""Disaster 2, the channel price inversion (plan U11, slice 12; spec 07 and scripted-disasters.md): the own site's 25% code undercuts wholesale.

Marketing mails a 25% code to the business-email list. Sales works the same list and moves a gift shop to wholesale, where a jar lands at more than the
code's price. The shop goes back to the site and buys by the case to resell; two more do the same. Nobody owns the price across channels. A Faire shop
complains that the jars are resold under its own cost, Faire declines, and it stops ordering.

ON since 2026-12-25 (INVERSION_ON; owner queue ruling 20261225-1200). One switch for all of it: the shops' orders on the site (seed_dtc), their accounts and the Faire shop's lost orders
(seed_small_accounts), and here the lines that break A3.12's price policy, the complaint and the ledger's one error. Printed figures stay "without
the disaster", with the other figures beside them (owner, 2026-12-24).

The policy itself is no part of the disaster: raw.map_policy is written in every world, switch or no switch (ruling 20261224-2230). FLOOR is the
script's and never goes in it.

SCRIPTED below is the one place a scripted value lives. The spec's A3.18 marks its choices "scripted for the disaster, not measured"."""
from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta

import psycopg2

import realism_bundle
import seed_error_injection as injection
import seed_map_policy
import seed_marketplace
import seed_own_site as site
import seed_own_site_after as after
from seed_config import ALL_SKUS, DATABASE_URL, DTC_SHOPS, LAUNCH_SKUS, keyed_rng, on_sale
from seed_ladder import CENTS, cents

INVERSION_ON = False
INVERSION_SEED = 979


@dataclass(frozen=True)
class Script:
    windows: tuple
    code_ends: date
    before: int
    before_on_code: int
    resale_orders: int
    resale_cases: int
    moved: date
    called: date
    complaint: date


#: Scripted for the disaster, not measured. No row gives any of these
SCRIPT = {
    # the owner's four choices, 2026-12-24. The fourth, "without the disaster", is how figures are printed
    "windows": ((date(2025, 3, 17), date(2025, 3, 23)), (date(2025, 4, 14), date(2025, 4, 20)),     # the days the code works, both ends in
                (date(2025, 5, 19), date(2025, 5, 26)), (date(2025, 6, 30), date(2025, 7, 6))),
    "code_ends": date(2025, 7, 28),  # the floor starts, and the code ends
    "before": 4,                     # the first shop's orders on the site before it moves to wholesale
    "before_on_code": 2,             # of those, on the code in the first window
    "resale_orders": 2,              # a shop
    "resale_cases": 8,               # an order: 96 jars, $647
    # the script's own days (scripted-disasters.md, from spec 07)
    "moved": date(2025, 3, 31),      # the first shop's account and wholesale order
    "called": date(2025, 4, 7),      # it calls the rep: the error is found
    "complaint": date(2025, 5, 26),  # the Faire shop complains
}
SCRIPTED = Script(**SCRIPT)
FRIDAY = 5
SHOPS = 3                                # A11.04: accounts converted from the own site, all in 2025
FIRST_CASES = 3                          # A3.17: the landed price is on three cases, one a size
OFF = 25                                 # A3.18: percent off, its deepest promo
FLOOR = 717                              # A3.18's floor after the disaster, the top of A3.17's landed band, cents on the 12 oz jar
CODE = "BUSINESS25"
REP = "inside rep"
STREAM = "price_inversion"
KIND, CONTROL = "channel_price_inversion", "price_book_governance"
PRICES = {p["sku"]: cents(p["msrp"]) for p in ALL_SKUS + LAUNCH_SKUS}
CASE = {p["sku"]: p["case_pack_qty"] for p in ALL_SKUS + LAUNCH_SKUS}
NEVER_PLACED = "the orders were never placed"
NET_OF_SITE = "the wholesale orders it never placed, less what its orders on the site left"


def active() -> bool:
    """The disaster is an injected error: the world with no errors has none of it, switch or no switch."""
    return INVERSION_ON and injection.injecting()


@dataclass(frozen=True)
class Shop:
    """One of the three shops, before anyone knows which it is."""
    moved: date                          # its wholesale account and its one order
    sizes: tuple[str, ...]               # that order's, one case each; it resells the same jars
    resale: tuple[datetime, ...]         # its orders on the code afterwards


def _at(rng, first: date, last: date) -> datetime:
    day = first + timedelta(days=rng.randint(0, (last - first).days))
    return datetime(day.year, day.month, day.day, rng.randint(site.OPEN_FROM, site.OPEN_TO), rng.randint(0, site.LAST_MINUTE))


def script(s: Script = SCRIPTED) -> list[Shop]:
    """The three shops in the order they move. The later two move on a working day after the second window opens and before the third, so each
    still has two windows to come back in; which day, which jars and when in a window are drawn, on this module's own stream."""
    rng = keyed_rng(INVERSION_SEED, "script")
    jars = sorted(p["sku"] for p in ALL_SKUS + LAUNCH_SKUS if (p["kind"], p["size_index"]) == ("sauce", 0)
                  and on_sale(p, s.windows[0][0]) and on_sale(p, s.windows[-1][1]))
    after_call = [s.windows[1][0] + timedelta(days=d) for d in range((s.windows[2][0] - s.windows[1][0]).days)]
    days = [s.moved, *sorted(rng.sample([d for d in after_call if d.isoweekday() <= FRIDAY], SHOPS - 1))]
    out, taken = [], set()
    for moved in days:
        sizes, times = tuple(sorted(rng.sample(jars, FIRST_CASES))), []
        for w in [w for w in s.windows if w[0] > moved][:s.resale_orders]:
            while (at := _at(rng, *w)) in taken:                     # a shop is known by its orders' times (converted)
                pass
            taken.add(at)
            times.append(at)
        out.append(Shop(moved, sizes, tuple(times)))
    return out


# ---------------------------------------------------------------- the own site
def choose(orders: Sequence[dict], s: Script = SCRIPTED) -> list[list[dict]]:
    """The three shops' own orders among the plan's, the first shop first. Taken are the shops that order nothing else on the site once the first
    window opens, the list's order between equals; the first is the one whose orders so far come nearest the script's, and never over it if one can."""
    by = defaultdict(list)
    for o in orders:
        name = o["email"].partition("@")[2].removesuffix(".example")
        if name in DTC_SHOPS:
            by[name].append(o)
    if len(by) < SHOPS:
        raise ValueError("fewer shops buy on the site than the disaster needs")
    room = s.before - s.before_on_code
    later = lambda n: sum(o["at"].date() >= s.windows[0][0] for o in by[n])  # noqa: E731
    ranked = sorted(by, key=lambda n: (later(n), DTC_SHOPS.index(n)))
    first = min(ranked, key=lambda n: (later(n), max(0, len(by[n]) - room), max(0, room - len(by[n])), DTC_SHOPS.index(n)))
    return [by[n] for n in (first, *[n for n in ranked if n != first][:SHOPS - 1])]


def _order(b, shop: list[dict], at: datetime, basket: dict[str, int]) -> dict:
    listed, net = site.listed(basket, PRICES), site.net(basket, PRICES, OFF)
    ship = 0 if net >= site.FREE_SHIPPING else cents(b.constant("group9_ledger", "SHIP_CHARGE"))
    return dict(at=at, email=shop[0]["email"], state=shop[0]["state"], subtotal=net, shipping=ship, total=net + ship, code=CODE, discount=listed - net,
                first=False, subscription=None, status="paid", lines=[(sku, q, PRICES[sku]) for sku, q in sorted(basket.items())])


def own_site(b, orders: list[dict], s: Script = SCRIPTED) -> list[dict]:
    """The plan's orders with the shops' beside them, numbered again in time order. Call it once the plan's cards, costs, disputes and refunds are
    drawn: none of those moves. Every order added is on the code, so the site without the code is the site without the disaster:
    compare the two by the code, never by order id, since every later order gets another number. The first shop's
    orders at full price are the plan's own, a repeat buyer's that quarter, and only the buyer changes. On the code it buys a basket like theirs."""
    rng, shops, slots = keyed_rng(INVERSION_SEED, "own site"), choose(orders, s), script(s)
    opens, closes = s.windows[0]
    year = date(opens.year, 1, 1)
    theirs = [o for o in orders if year <= o["at"].date() < opens and o["email"].endswith("@mail.example")
              and not (o["subscription"] or o["code"] or o["first"])]
    first, made = shops[0], []
    short = max(0, s.before - s.before_on_code - sum(o["at"].date() < opens for o in first))
    for day in rng.sample(range((closes - opens).days + 1), s.before_on_code):
        on = opens + timedelta(days=day)
        made.append(_order(b, first, _at(rng, on, on), {sku: q for sku, q, _ in rng.choice(theirs)["lines"]}))
    for o in rng.sample(theirs, short):
        o["email"], o["state"] = first[0]["email"], first[0]["state"]
    for shop, slot in zip(shops, slots, strict=True):
        cases = {sku: s.resale_cases // FIRST_CASES + (i < s.resale_cases % FIRST_CASES) for i, sku in enumerate(slot.sizes)}
        made += [_order(b, shop, at, {sku: n * CASE[sku] for sku, n in cases.items()}) for at in slot.resale]
    for i, o in enumerate(made):
        o["order_id"] = f"new {i}"
    after.cards(b, made)
    after.costs(b, made)
    out = sorted([*orders, *made], key=lambda o: o["at"])
    for number, o in enumerate(out, site.FIRST_NUMBER):
        o["order_id"], o["number"] = f"SO-{number:07d}", number
    return out


# ---------------------------------------------------------------- the small accounts
def converted(cur) -> list[tuple[str, str, Shop]]:
    """[(its address on the site, its name, its slot)] of the shops, read off the site's own rows. Nothing is read while the disaster is off."""
    if not active():
        return []
    cur.execute("SELECT created_at, email FROM raw.shopify_orders WHERE discount_code = %s", (CODE,))
    who = dict(cur.fetchall())
    return [(who[slot.resale[0]], who[slot.resale[0]].partition("@")[2].removesuffix(".example").replace("-", " ").title(), slot) for slot in script()]


def churned(orders, s: Script = SCRIPTED) -> str:
    """The Faire shop that complains and never orders again: the first by id with an order from 1 January of that year up to the complaint
    (rulings 20261224-1215 and -1930).
    `orders`: (account, day) of the Faire accounts."""
    return min(who for who, day in orders if date(s.complaint.year, 1, 1) <= day < s.complaint)


# ---------------------------------------------------------------- the ledger's one error
@dataclass(frozen=True)
class Resale:
    order_id: str
    account: str                         # the shop's wholesale account
    jars: int                            # 12 oz sauces, all of them
    kept: float                          # what the site took in: its total less the card's fee and the parcel. The site pays no trade


def _jar(b) -> tuple[float, float]:
    """(what a 12 oz jar costs landed that year, what it leaves at tier 3 after the tier's own trade and that cost)."""
    import seed_small_accounts as small            # it reads this module for the shops
    g9 = lambda n: b.constant("group9_ledger", n)  # noqa: E731
    t = SCRIPTED.moved.year - site.WINDOW_START.year
    goods, price = g9("COST_12") * g9("_cost_index")()[t] * (1 + g9("TARIFF")[t]), small.TIERS[0][1]
    return goods, price * (1 - float(g9("trade_rate_card")(t)["small"])) - goods


def never_placed(b, since: date) -> float:
    """The margin on the wholesale orders a shop would have placed from `since` to the year's end: A11.04's orders a year at its order size, at tier 3,
    after trade and goods."""
    import seed_small_accounts as small
    year = (date(SCRIPTED.moved.year + 1, 1, 1) - date(SCRIPTED.moved.year, 1, 1)).days
    dollars = small.ORDERS_A_YEAR * b.constant("group9_ledger", "FAIRE_ORDER") * ((injection.LEDGER_END - since).days + 1) / year
    return dollars * _jar(b)[1] / small.TIERS[0][1]


def left_on_the_site(b, resale: Sequence[Resale]) -> float:
    """What those orders left on the site, after goods."""
    return sum(r.kept - r.jars * _jar(b)[0] for r in resale)


def error(b, accounts: Sequence[tuple[str, date]], complainer: str, resale: Sequence[Resale], flags: Sequence[str]) -> injection.Named:
    """The inversion, in A6.12's and A6.13's terms for the price book. `accounts`: (id, the day of its one order), the first shop first. Its dollars are
    one sum a shop, worked out and none typed (ruling 20261224-1930):

    - each of the three: the margin on the wholesale orders it would have placed, from the call, or its own move if later, less what its orders on the
      site left. Both are after trade and goods. No floor and no cap: a shop that left more on the site than it would have at wholesale takes from the sum;
    - the Faire shop: the orders it never places, from its complaint. It buys nothing on the site.

    No raw row holds any of it: the small tier's year is held to its signed figure, so raw shows four shops that stop ordering and not a lower total. The
    resale orders and every flag the price policy raised are consequences at no dollars of their own."""
    if {r.account for r in resale} != {a for a, _ in accounts}:
        raise ValueError("an order on the code belongs to none of the shops, or a shop has none")
    rows = [injection.Consequence("raw.small_accounts", {"small_account_id": who},
                                  cents(never_placed(b, max(day, SCRIPTED.called)) - left_on_the_site(b, [r for r in resale if r.account == who])) / CENTS,
                                  not_in_raw=NET_OF_SITE) for who, day in accounts]
    rows.append(injection.Consequence("raw.small_accounts", {"small_account_id": complainer}, cents(never_placed(b, SCRIPTED.complaint)) / CENTS,
                                      not_in_raw=NEVER_PLACED))
    rows += [injection.Consequence("raw.shopify_orders", {"order_id": r.order_id}) for r in resale]
    rows += [injection.Consequence("raw.map_violations", {"violation_id": v}) for v in flags]
    cost = sum(cents(r.amount) for r in rows) / CENTS
    return injection.Named(injection.Error(
        STREAM, SCRIPTED.moved, "cinderhaven_staff", KIND, "small_account", accounts[0][0], cost, "pricing_error", "pricing", "cinderhaven",
        control=CONTROL, always_found=SCRIPTED.called), tuple(rows))


def named(conn) -> list[injection.Named]:
    if not active():
        return []
    b = realism_bundle.load()
    with conn.cursor() as cur:
        cur.execute("SELECT small_account_id, first_order_date FROM raw.small_accounts WHERE origin = 'converted_from_dtc' ORDER BY 2, 1")
        accounts = cur.fetchall()
        cur.execute("SELECT small_account_id FROM raw.marketplace_events WHERE event_type = 'channel_conflict_complaint'")
        (complainer,), = cur.fetchall()
        # by the code, never by an order's number: the site's orders are numbered again when the disaster is on
        cur.execute("""SELECT o.order_id, a.small_account_id, sum(l.quantity), min(o.total - t.processing_fee - o.fulfillment_cost)
            FROM raw.shopify_orders o JOIN raw.shopify_order_lines l USING (order_id) JOIN raw.shopify_transactions t USING (order_id)
            JOIN raw.small_accounts a ON a.dtc_customer_id = o.email
            WHERE o.discount_code = %s AND o.created_at::date > a.first_order_date GROUP BY 1, 2 ORDER BY 1""", (CODE,))
        resale = [Resale(i, who, int(jars), float(kept)) for i, who, jars, kept in cur.fetchall()]
        cur.execute("SELECT violation_id FROM raw.map_violations ORDER BY 1")
        flags = [v for (v,) in cur.fetchall()]
    return [error(b, accounts, complainer, resale, flags)]


def settle(_conn, drawn):
    """The shop called, so its finder is A6.30's `consumer`. A price book nobody owns is one error, not a slip that strikes again."""
    return [(replace(fate, detected_by="consumer", recurs_on=None), n.consequences) for n, fate in drawn]


# ---------------------------------------------------------------- the policy, its flags and the complaint
def _insert(cur, table: str, columns: Sequence[str], rows: Sequence[tuple]) -> None:
    cur.executemany(f"INSERT INTO raw.{table} ({', '.join(columns)}) VALUES ({', '.join(['%s'] * len(columns))})", rows)
    print(f"  {table}: {len(rows)} rows")


def write(conn) -> None:
    """In the caller's transaction, once both channels are in raw."""
    with conn.cursor() as cur:
        policy = seed_map_policy.policy()             # the policy itself is no error: every world has it
        _insert(cur, "map_policy", seed_map_policy.POLICY_COLUMNS, policy)
        if not active():
            return
        cur.execute("""SELECT o.order_id, l.sku, o.created_at::date, l.line_total * o.subtotal / (o.subtotal + o.discount_amount) / l.quantity
            FROM raw.shopify_orders o JOIN raw.shopify_order_lines l USING (order_id) WHERE o.created_at >= %s""", (seed_map_policy.STARTS,))
        readings, violations = seed_map_policy.breaches([(i, sku, day, cents(float(each))) for i, sku, day, each in cur.fetchall()], policy)
        cur.execute(f"SELECT {', '.join(seed_map_policy.READING_COLUMNS)} FROM raw.map_price_monitor")
        readings, violations = seed_map_policy.together(cur.fetchall(), readings, violations)      # beside the readings of other sellers' listings
        cur.execute("DELETE FROM raw.map_price_monitor")
        cur.execute("SELECT small_account_id, po_date FROM raw.small_account_orders JOIN raw.small_accounts USING (small_account_id) WHERE origin = 'faire'")
        complaint = ("MKT-FAIRE", SCRIPTED.complaint, "channel_conflict_complaint", None, churned(cur.fetchall()), None, "declined", None)
        columns = seed_marketplace.COLUMNS["raw.marketplace_events"]
        cur.execute(f"SELECT {', '.join(columns[1:])} FROM raw.marketplace_events")
        events = seed_marketplace.numbered([*cur.fetchall(), complaint])       # it takes its day's number, so later events move up one
        cur.execute("DELETE FROM raw.marketplace_events")
        _insert(cur, "map_price_monitor", seed_map_policy.READING_COLUMNS, readings)
        _insert(cur, "map_violations", seed_map_policy.VIOLATION_COLUMNS, violations)
        _insert(cur, "marketplace_events", columns, events)


def main():
    if not active():
        print("The channel price inversion is off: only the price policy is written.")
    conn = psycopg2.connect(DATABASE_URL)
    with conn:
        write(conn)
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
