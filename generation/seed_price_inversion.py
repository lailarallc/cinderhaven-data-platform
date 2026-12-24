"""Disaster 2, the channel price inversion (plan U11, slice 12; spec 07 and scripted-disasters.md): the own site's 25% code undercuts wholesale.

Marketing mails a 25% code to the business-email list. Sales works the same list and moves a gift shop to wholesale, where a jar lands at more than the
code's price. The shop goes back to the site and buys by the case to resell; two more do the same. Nobody owns the price across channels. A Faire shop
complains that the jars are resold under its own cost, Faire declines, and it stops ordering.

SWITCHED OFF (INVERSION_ON). One switch for all of it: the shops' orders on the site (seed_dtc), their accounts and the Faire shop's lost orders
(seed_small_accounts), and here A3.12's price policy, the lines that break it, the complaint and the ledger's one error. Printed figures stay "without
the disaster", with the other figures beside them (owner, 2026-12-24).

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
    drawn: none of those moves. Every order added is on the code, so the site without the code is the site without the disaster. The first shop's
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
    """The Faire shop that complains and never orders again: the first by id that ordered in the year before the complaint (ruling 20261224-1215).
    `orders`: (account, day) of the Faire accounts."""
    return min(who for who, day in orders if date(s.complaint.year, 1, 1) <= day < s.complaint)


# ---------------------------------------------------------------- the ledger's one error
@dataclass(frozen=True)
class Resale:
    order_id: str
    wholesale: float                     # the same jars at tier 3, less the trade the tier takes
    kept: float                          # what the site's order left: its total less the card's fee and the parcel


def error(b, accounts: Sequence[tuple[str, date]], complainer: str, resale: Sequence[Resale], flags: Sequence[str]) -> injection.Named:
    """The inversion, in A6.12's and A6.13's terms for the price book. `accounts`: (id, the day of its one order), the first shop first. Its dollars are three
    (start-ruling item 3, ruling 20261224-1215), each worked out and none typed:

    1. the wholesale margin the resale jars displace, less what the site's order left. The jars cost the same either way, so their cost drops out;
    2. the orders the three shops never place, A11.04's orders a year at its order size, from the call, or the shop's own move if later, to the year's end;
    3. the same for the Faire shop, from its complaint.

    2 and 3 are at tier 3's margin after trade, and are in no raw row. Every flag the price policy raised is a consequence at no dollars of its own."""
    import seed_small_accounts as small            # it reads this module for the shops
    g9 = lambda n: b.constant("group9_ledger", n)  # noqa: E731
    t = SCRIPTED.moved.year - site.WINDOW_START.year
    trade = float(g9("trade_rate_card")(t)["small"])
    goods = g9("COST_12") * g9("_cost_index")()[t] * (1 + g9("TARIFF")[t]) / small.TIERS[0][1]
    year = (date(SCRIPTED.moved.year + 1, 1, 1) - date(SCRIPTED.moved.year, 1, 1)).days

    def lost(since: date) -> float:
        left = (injection.LEDGER_END - since).days + 1
        return cents(small.ORDERS_A_YEAR * g9("FAIRE_ORDER") * left / year * (1 - trade - goods)) / CENTS

    rows = [injection.Consequence("raw.shopify_orders", {"order_id": r.order_id}, cents(r.wholesale - r.kept) / CENTS) for r in resale]
    rows += [injection.Consequence("raw.small_accounts", {"small_account_id": who}, lost(since), not_in_raw=NEVER_PLACED)
             for who, since in (*((a, max(day, SCRIPTED.called)) for a, day in accounts), (complainer, SCRIPTED.complaint))]
    rows += [injection.Consequence("raw.map_violations", {"violation_id": v}) for v in flags]
    cost = sum(cents(r.amount) for r in rows) / CENTS
    return injection.Named(injection.Error(
        STREAM, SCRIPTED.moved, "cinderhaven_staff", KIND, "small_account", accounts[0][0], cost, "pricing_error", "pricing", "cinderhaven",
        control=CONTROL, always_found=SCRIPTED.called), tuple(rows))


def named(conn) -> list[injection.Named]:
    if not active():
        return []
    b = realism_bundle.load()
    trade = float(b.constant("group9_ledger", "trade_rate_card")(SCRIPTED.moved.year - site.WINDOW_START.year)["small"])
    with conn.cursor() as cur:
        cur.execute("SELECT small_account_id, first_order_date FROM raw.small_accounts WHERE origin = 'converted_from_dtc' ORDER BY 2, 1")
        accounts = cur.fetchall()
        cur.execute("SELECT small_account_id FROM raw.marketplace_events WHERE event_type = 'channel_conflict_complaint'")
        (complainer,), = cur.fetchall()
        # the shop's own wholesale price for the jar, on the order it placed: tier 3
        cur.execute("""SELECT o.order_id, sum(l.quantity * w.unit_price), min(o.total - t.processing_fee - o.fulfillment_cost)
            FROM raw.shopify_orders o JOIN raw.shopify_order_lines l USING (order_id) JOIN raw.shopify_transactions t USING (order_id)
            JOIN raw.small_accounts a ON a.dtc_customer_id = o.email JOIN raw.small_account_orders p USING (small_account_id)
            JOIN raw.small_account_order_lines w ON w.order_id = p.order_id AND w.sku = l.sku
            WHERE o.discount_code = %s AND o.created_at::date > p.po_date GROUP BY 1 ORDER BY 1""", (CODE,))
        resale = [Resale(i, float(dollars) * (1 - trade), float(kept)) for i, dollars, kept in cur.fetchall()]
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
        cur.execute("SELECT small_account_id, po_date FROM raw.small_account_orders JOIN raw.small_accounts USING (small_account_id) WHERE origin = 'faire'")
        complaint = ("MKE-00001", "MKT-FAIRE", SCRIPTED.complaint, "channel_conflict_complaint", churned(cur.fetchall()), "declined")
        _insert(cur, "map_price_monitor", seed_map_policy.READING_COLUMNS, readings)
        _insert(cur, "map_violations", seed_map_policy.VIOLATION_COLUMNS, violations)
        _insert(cur, "marketplace_events", ("event_id", "marketplace_account_id", "event_date", "event_type", "small_account_id", "resolution"), [complaint])


def main():
    if not INVERSION_ON:
        print("The channel price inversion is off: nothing written.")
        return
    conn = psycopg2.connect(DATABASE_URL)
    with conn:
        write(conn)
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
