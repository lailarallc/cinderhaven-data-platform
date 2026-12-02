"""The price-invariant check (spec:07 §The invariants, §Acceptance tests; plan U7). PYTEST_DONT_REWRITE

Every invariant in 07's table, invariant 11 included, across SKU x account x week: each one holds, or each
violation carries a ledger row with a cause (07:60). There is no third state; a silent violation fails.

This module is pure: it takes price rows and ledger keys as arguments and names no table. The world wiring reads
them from the warehouse once their writers land (U9 for invariants 1-4 and 7-10, U11 for the rest: plan U7's
suite table), and every level (A3.06's bands, A3.12's MAP and its date) comes from the vendored bundle, never a
literal here.

Rulings it follows:
- Invariant 5's registered exception (07:68, 07:168; spec DECISIONS#u7-start item 16): a DTC price below MAP
  passes only when its ledger row is the registered exception. Any other invariant-5 breach fails, ledgered or
  not. Which orders the exception covers (07:77, ruled at U10's start) is the ledger's to say; the check reads
  the ledger rows as given.
- Invariant 7 (spec DECISIONS#u7-start item 12): the cost side is asserted exactly; the retail gap is reported,
  never asserted.
- Invariant 3 in y1 and y2 (07:75, ruled at U9's start): until it is ruled, the check takes 07:60's reading, so
  a ceiling breach in any year needs a ledger row. A ruling that scopes the ceiling to y3 narrows `ceiling_years`.
- Invariant 10 and stale prices (owner, 2026-12-02): a line at a superseded price is the registered mechanism, stale
  price on file after A3.22's increases. Each such line carries its own injection-ledger row with its cause; one row
  never answers two lines, and a row with a blank cause answers none.
- Two stale-price mechanisms (owner, 2026-12-02), each a named cause, with opposite consequences. OWN_FILE: the
  company's own price file is stale, so it invoices the old price. It underbills: lost revenue, no pricing_error
  deduction. RETAILER_FILE: the retailer's file is stale after an increase, so the PO comes in at the old price, the
  invoice carries the new one, and the retailer short-pays the difference as a pricing_error deduction. Invariant 10
  sees only the first. `stale_price_problems` tells the two apart, and one's row never answers the other's line.
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Price:
    """One SKU x account x week. `kind` is distributor, direct, club, dtc, amazon or small (N37's tier).

    `shelf` is everyday retail and `promo_shelf` the promoted retail, where the account has a shelf; `dtc` rows carry
    the effective consumer price (after promotion, after shipping) in `shelf`. `landed_wholesale` is a small
    account's unit + freight + handling (invariant 11). `family` groups a SKU with its club twin for $/oz."""
    sku: str
    account: str
    kind: str
    week: date
    cogs: float
    landed: float
    wholesale: float | None = None
    shelf: float | None = None
    promo_shelf: float | None = None
    promo_wholesale: float | None = None
    oz: float | None = None
    family: str | None = None
    landed_wholesale: float | None = None


@dataclass(frozen=True)
class Violation:
    invariant: int
    sku: str
    account: str
    week: date
    detail: str
    line: str | None = None       # invariant 10: the order the line is on, so each line needs its own row

    @property
    def key(self):
        k = (self.invariant, self.sku, self.account, self.week)
        return k if self.line is None else k + (self.line,)


GROCERY = ("direct",)


def _by_sku_week(rows):
    out = defaultdict(list)
    for r in rows:
        out[(r.sku, r.week)].append(r)
    return out


def inv1(rows):
    """COGS < landed < every wholesale price."""
    return [Violation(1, r.sku, r.account, r.week, f"cogs {r.cogs}, landed {r.landed}, wholesale {r.wholesale}")
            for r in rows if r.wholesale is not None and not (r.cogs < r.landed < r.wholesale)]


def inv2(rows):
    """Every distributor wholesale < every direct retailer wholesale, per SKU and week."""
    out = []
    for (sku, week), rs in _by_sku_week(rows).items():
        direct = [r.wholesale for r in rs if r.kind == "direct" and r.wholesale is not None]
        if not direct:
            continue
        out += [Violation(2, sku, r.account, week, f"distributor {r.wholesale} >= lowest direct {min(direct)}")
                for r in rs if r.kind == "distributor" and r.wholesale is not None and r.wholesale >= min(direct)]
    return out


def inv3(rows, bands, ceiling_years):
    """Wholesale < everyday retail, with realized margin 1 - wholesale/shelf inside that banner's band (A3.06).
    `bands` maps account -> (floor, ceiling); the ceiling binds in `ceiling_years` (07:75)."""
    out = []
    for r in rows:
        if r.kind not in GROCERY + ("club",) or r.shelf is None or r.wholesale is None:
            continue
        if r.wholesale >= r.shelf:
            out.append(Violation(3, r.sku, r.account, r.week, f"wholesale {r.wholesale} >= shelf {r.shelf}"))
            continue
        lo, hi = bands[r.account]
        m = 1 - r.wholesale / r.shelf
        if m < lo or (m > hi and r.week.year in ceiling_years):
            out.append(Violation(3, r.sku, r.account, r.week, f"margin {m:.4f} outside [{lo}, {hi}]"))
    return out


def inv4(rows):
    """Promo retail >= the retailer's wholesale; at club, against the promoted wholesale (A3.10, A3.24)."""
    out = []
    for r in rows:
        if r.promo_shelf is None:
            continue
        floor = r.promo_wholesale if r.kind == "club" and r.promo_wholesale is not None else r.wholesale
        if floor is not None and r.promo_shelf < floor:
            out.append(Violation(4, r.sku, r.account, r.week, f"promo {r.promo_shelf} < wholesale {floor}"))
    return out


def inv5(rows, map_price, map_from):
    """DTC >= the lowest everyday retail across banners; from A3.12's effective date, DTC >= MAP as well.
    `map_price` maps SKU -> MAP."""
    out = []
    for (sku, week), rs in _by_sku_week(rows).items():
        shelves = [r.shelf for r in rs if r.kind in GROCERY and r.shelf is not None]
        for r in rs:
            if r.kind != "dtc" or r.shelf is None:
                continue
            if shelves and r.shelf < min(shelves):
                out.append(Violation(5, sku, r.account, week, f"dtc {r.shelf} < lowest shelf {min(shelves)}"))
            elif week >= map_from and r.shelf < map_price[sku]:
                out.append(Violation(5, sku, r.account, week, f"dtc {r.shelf} < MAP {map_price[sku]}"))
    return out


def inv6(rows, map_price, map_from):
    """From A3.12's effective date, Amazon's listed price >= MAP. Before it the invariant is undefined (07:69)."""
    return [Violation(6, r.sku, r.account, r.week, f"amazon {r.shelf} < MAP {map_price[r.sku]}")
            for r in rows if r.kind == "amazon" and r.week >= map_from and r.shelf is not None
            and r.shelf < map_price[r.sku]]


def inv7(rows, distributor_margin, natural_list):
    """The cost side exactly (A3.05): a distributor's price / (1 - its margin) equals the natural list, to the
    cent. `distributor_margin` maps account -> margin on the sell price; `natural_list` maps SKU -> list."""
    out = []
    for r in rows:
        if r.kind != "distributor" or r.wholesale is None:
            continue
        sell = round(r.wholesale / (1 - distributor_margin[r.account]), 2)
        if sell != round(natural_list[r.sku], 2):
            out.append(Violation(7, r.sku, r.account, r.week, f"sell {sell} != natural list {natural_list[r.sku]}"))
    return out


def retail_gap(rows, served):
    """Invariant 7's retail side, reported never asserted (item 12): per SKU and week, each distributor-served
    shelf over the direct shelf it shares a street with. `served` maps a distributor-served account -> the direct
    account it is compared with."""
    gaps = []
    for (sku, week), rs in _by_sku_week(rows).items():
        shelf = {r.account: r.shelf for r in rs if r.shelf is not None}
        gaps += [(sku, week, a, d, shelf[a] / shelf[d] - 1) for a, d in served.items() if a in shelf and d in shelf]
    return gaps


def inv8(history):
    """No overlapping effective ranges for one SKU x retailer. `history` is (sku, retailer, start, end or None)."""
    out, by = [], defaultdict(list)
    for sku, acct, start, end in history:
        by[(sku, acct)].append((start, end or date.max))
    for (sku, acct), spans in by.items():
        spans.sort()
        out += [Violation(8, sku, acct, b[0], f"{a[0]}..{a[1]} overlaps {b[0]}..{b[1]}")
                for a, b in zip(spans, spans[1:]) if b[0] <= a[1]]
    return out


def inv9(rows):
    """Club $/oz < every grocery $/oz in the same family and week (A3.07)."""
    out, by = [], defaultdict(list)
    for r in rows:
        if r.shelf is not None and r.oz and r.family:
            by[(r.family, r.week)].append(r)
    for (_, week), rs in by.items():
        grocery = [r.shelf / r.oz for r in rs if r.kind in GROCERY]
        if not grocery:
            continue
        out += [Violation(9, r.sku, r.account, week, f"club {r.shelf / r.oz:.4f}/oz >= grocery {min(grocery):.4f}/oz")
                for r in rs if r.kind == "club" and r.shelf / r.oz >= min(grocery)]
    return out


def effective(history, sku, acct, on):
    """The price_history price in effect on `on`: the latest start at or before it. `history` rows here are
    (sku, retailer, start, price)."""
    live = [(s, p) for k, a, s, p in history if k == sku and a == acct and s <= on]
    return max(live)[1] if live else None


def stale(price, history, sku, acct, on) -> bool:
    """The price is one this SKU x retailer had on file before the price in effect on `on`."""
    starts = sorted((s, p) for k, a, s, p in history if k == sku and a == acct and s <= on)
    return any(round(p, 2) == round(price, 2) for _, p in starts[:-1])


def ledger_keys(rows) -> set:
    """The violation keys answered by ledger rows, given as (key, cause). A row with no cause answers nothing."""
    return {key for key, cause in rows if cause and cause.strip()}


def inv10(invoices, history):
    """Invoice unit price = the price_history price effective on the PO date. `invoices` is
    (invoice id, sku, retailer, po date, unit price)."""
    out = []
    for inv_id, sku, acct, po_date, price in invoices:
        want = effective(history, sku, acct, po_date)
        if want is None or round(price, 2) != round(want, 2):
            kind = "a stale price" if stale(price, history, sku, acct, po_date) else "a price never on file before it"
            out.append(Violation(10, sku, acct, po_date, f"invoice {inv_id} at {price}, {kind}, price_history {want}",
                                 line=inv_id))
    return out


OWN_FILE = "stale_price_own_file"
RETAILER_FILE = "stale_price_retailer_file"


@dataclass(frozen=True)
class PricedLine:
    """One order line. `po_price` is the price on the retailer's PO, `invoice_price` the one billed, and `deducted`
    the pricing_error dollars the retailer took on the line. `cause` is its ledger row's cause, None with no row."""
    line: str
    sku: str
    account: str
    po_date: date
    po_price: float
    invoice_price: float
    units: int
    deducted: float = 0.0
    cause: str | None = None


def stale_price_problems(lines, history) -> list[str]:
    """Each line against the mechanism its prices show. Stale means a price once on file that the one in effect
    replaced and that is lower: A3.22 only raises prices, so a higher old price is not this mechanism."""
    bad = []
    for x in lines:
        want = effective(history, x.sku, x.account, x.po_date)

        def old(price):
            return (want is not None and round(price, 2) < round(want, 2)
                    and stale(price, history, x.sku, x.account, x.po_date))

        shows = OWN_FILE if old(x.invoice_price) else (
            RETAILER_FILE if old(x.po_price) and round(x.invoice_price, 2) == round(want, 2) else None)
        at = f"{x.line} {x.sku} {x.account}"
        if shows and x.cause != shows:
            bad.append(f"{at}: prices show {shows}, ledger cause {x.cause or 'none'}")
        if shows is None and x.cause in (OWN_FILE, RETAILER_FILE):
            bad.append(f"{at}: ledger cause {x.cause}, and neither price is stale")
        if shows == OWN_FILE and x.deducted:
            bad.append(f"{at}: underbilled, yet a pricing_error deduction was taken")
        if shows == RETAILER_FILE:
            short = round((x.invoice_price - x.po_price) * x.units, 2)
            if round(x.deducted, 2) != short:
                bad.append(f"{at}: the short-pay is not (invoice price - PO price) x units")
    return bad


def inv11(rows):
    """DTC effective price >= small-account wholesale landed (unit + freight + handling), per SKU and week."""
    out = []
    for (sku, week), rs in _by_sku_week(rows).items():
        landed = [r.landed_wholesale for r in rs if r.kind == "small" and r.landed_wholesale is not None]
        if not landed:
            continue
        out += [Violation(11, sku, r.account, week, f"dtc {r.shelf} < small-account landed {min(landed)}")
                for r in rs if r.kind == "dtc" and r.shelf is not None and r.shelf < min(landed)]
    return out


def unledgered(found, ledger, exceptions=frozenset()):
    """07:60 and 07:211. `ledger` is the set of (invariant, sku, account, week) keys that carry a ledger row with
    a cause; `exceptions` the keys whose row is invariant 5's registered exception. A violation with no row fails;
    an invariant-5 violation passes only as a registered exception, ledgered or not."""
    bad = []
    for v in found:
        if v.invariant == 5:
            if v.key not in exceptions:
                bad.append(f"invariant 5: {v.sku} {v.account} {v.week}: {v.detail} -- not the registered exception")
        elif v.key not in ledger:
            bad.append(f"invariant {v.invariant}: {v.sku} {v.account} {v.week}: {v.detail} -- no ledger row")
    return bad


# ---------------------------------------------------------------- the world
#: Invariants 8 and 10 read tables today's world already carries. price_history keys a price by its start; a row's
#: range runs to the day before the next start for that SKU x retailer. An invoice carries no line price (raw.invoices
#: is header-level), so invariant 10 reads the order line's unit_price, the price the line is invoiced at, against the
#: price in effect on its PO's po_date.
HISTORY_SQL = "select sku, retailer_id, effective_date, wholesale_price from raw.price_history"
ORDER_PRICES_SQL = ("select l.order_id, l.sku, o.retailer_id, o.po_date, l.unit_price from raw.retailer_order_lines l "
                    "join raw.retailer_orders o on o.order_id = l.order_id")
#: What the other nine invariants and the ledger match read that U9 and U11 design: each a named failure in the world
#: run, removed in the commit that gives the check its input.
OWED = ("U9: the shelf series by banner and week (A3.08), with promo retail and the promoted club wholesale",
        "U9: A3.06's per-banner bands and A3.05's distributor margins, read from the bundle",
        "U10/U11: the DTC effective price by SKU and week, after promotion and shipping",
        "U11: N37's small-account landed cost per unit (A3.17), and Amazon's listed price",
        "U9: stale_price_own_file, one injection-ledger row per underbilled line, keyed by order and SKU, at A6.04's "
        "system price-file drift (owner, 2026-12-02)",
        "U10: stale_price_retailer_file, the PO price beside the invoice price, its ledger row and its pricing_error "
        "deduction; the rate is U10's start ruling (A3.21 against A4.05)",
        "U11: the ledger key of every other price violation, (invariant, sku, account, week), and the registered "
        "exception's")


def read_history(conn) -> list[tuple]:
    with conn.cursor() as cur:
        cur.execute(HISTORY_SQL)
        return [(s, r, d, float(p)) for s, r, d, p in cur.fetchall()]


def ranges(history) -> list[tuple]:
    """(sku, retailer, start, end) with end the day before the next start, None for the last."""
    from datetime import timedelta
    by: dict = {}
    for s, r, d, _ in history:
        by.setdefault((s, r), []).append(d)
    out = []
    for (s, r), starts in by.items():
        starts.sort()
        out += [(s, r, a, (b - timedelta(days=1)) if b else None) for a, b in zip(starts, starts[1:] + [None])]
    return out


def read_order_prices(conn) -> list[tuple]:
    with conn.cursor() as cur:
        cur.execute(ORDER_PRICES_SQL)
        return [(o, s, r, d, float(p)) for o, s, r, d, p in cur.fetchall()]
