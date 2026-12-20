"""New-item submissions and what each placement costs (R4, N21; ruled 2026-12-20, owner queue 20261220-0110 items 5 and 10).

One submission a size, with a line for each account it was offered to: the nine launches and 2022's three at the launch
accounts (A10.18), and the pruned sizes at every chain. A chain that carries a pruned size accepted it; the launch accounts
turned it down. The review calendar, the other rejections and the missed windows are N21's later half, so A7.10's 40% cannot
be read here yet. A refill is not a launch and is charged nothing.

Placement costs are group 9's slotting(t): Kroger's and Regional's dollars settled A4.29's way, and A4.17's free-fill. Group 9
prices every new item at one case, the 12 oz sauce's, so a row's amount is its part of the year's line and not its own case."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

import realism_bundle
import shelf_plan
from seed_config import (
    ALL_SKUS, DISCONTINUED, LAUNCH_CODE, LAUNCH_SKUS, LAUNCHED_2022, PRE_PERIOD, STORE_BANNERS, WINDOW_START, quarter_start,
)
from seed_ladder import MILLION, account_targets, cents, CENTS

#: A7.10: every chain reviews twice a year, so an item goes in one review ahead of its shelf and is answered halfway.
REVIEWS_PER_YEAR = 2
BETWEEN_REVIEWS = timedelta(days=365) / REVIEWS_PER_YEAR
VELOCITY = "velocity_below_floor"       # A7.10's commonest reason to turn an item down
SUBMISSION_COLUMNS = ["submission_id", "sku", "submitted_date", "decided_date", "outcome"]
LINE_COLUMNS = ["submission_id", "retailer_id", "outcome", "rejection_reason", "listed_date"]
COST_COLUMNS = ["placement_id", "sku", "account_id", "listed_date", "settled_as", "places", "amount", "deduction_id"]


def offers() -> dict[str, list[tuple]]:
    """{size: [(retailer, first day on its shelf, or None where it was turned down)]}."""
    trial = realism_bundle.load().trial()
    code = LAUNCH_CODE | {i: ALL_SKUS[k]["sku"] for i, _r, _m, k in trial["window_start"]["skus"]}
    rid = {b: r for b, (r, *_x) in STORE_BANNERS.items() if r}
    out = {code[x["id"]]: [(rid[chain], quarter_start(q0)) for chain, q0, *_ in x["listings"]] for x in trial["listings"]
           if x["id"] in code}
    launch_chains = {c for c, _s in shelf_plan.launch_listings()}
    for sku in sorted(set(DISCONTINUED) - set(LAUNCH_CODE.values()) - set(LAUNCHED_2022)):
        out[sku] = []
        for chain in [c for c in rid if c != "Costco"]:
            since = next((r[1] for r in shelf_plan.chain_shelf(chain) if r[0] == sku), None)
            if since:                                        # a chain's shelf opens with its first invoiced year
                since = max(since, date(min(account_targets(rid[chain])), 1, 1))
                since = since if since < DISCONTINUED[sku] else None
            if since or chain in launch_chains:
                out[sku].append((rid[chain], PRE_PERIOD if since == WINDOW_START else since))
    return out


def submissions() -> tuple[list[tuple], list[tuple]]:
    """(raw.item_submissions, raw.item_submission_lines), numbered by the day they went in."""
    rows = []
    for sku, lines in offers().items():
        shelf = min((d for _r, d in lines if d), default=PRE_PERIOD)
        rows.append((shelf - BETWEEN_REVIEWS, sku, shelf - BETWEEN_REVIEWS / REVIEWS_PER_YEAR, lines))
    heads, out = [], []
    for n, (sent, sku, answered, lines) in enumerate(sorted(rows), 1):
        sid = f"SUB-{sent.year}-{n:03d}"
        heads.append((sid, sku, sent, answered, "accepted" if any(d for _r, d in lines) else "rejected"))
        out += [(sid, r, "accepted" if d else "rejected", None if d else VELOCITY, d) for r, d in sorted(lines)]
    return heads, out


def _parts(total: int, n: int) -> list[int]:
    """`total` cents in `n` whole parts as even as they go."""
    return [total // n + (i < total % n) for i in range(n)]


def placements(door_counts: dict) -> list[tuple]:
    """[(size, account, listed, settled as, places, cents)]: each year's rows sum to group 9's slotting(t), line by line.
    `door_counts` {(size, distributor): independent doors that took it}."""
    b = realism_bundle.load()
    g9, g10 = (lambda n: b.constant("group9_ledger", n)), (lambda n: b.constant("group10_floors", n))
    year_of = lambda d: d.year - WINDOW_START.year  # noqa: E731
    split = dict(zip(("deducted", "invoiced"), g9("SLOT_SETTLE")))
    out = []
    for t, s in enumerate(g9("pnl")()["slotting"]):
        money = {k: cents(v * MILLION) for k, v in s.items()}
        new = sorted((p["available_from"], p["sku"]) for p in LAUNCH_SKUS if year_of(p["available_from"]) == t)
        grown = [(since, sku) for sku, since, _gone, why in shelf_plan.chain_shelf("Regional") if why == "growth" and year_of(since) == t]
        cash = money["kroger"] + money["regional"]
        for rid, items, places, whole in (("RET-KROGER", new, g9("KROGER_DIVISIONS"), money["kroger"]),
                                          ("RET-REGIONAL", grown, 1, money["regional"])):
            if whole and not items:
                raise RuntimeError(f"group 9 charges {rid} slotting in year {t + 1} and no size was listed there")
            for how, part in (*split.items(), ("in_kind", None)):
                dollars = round(whole * part) if part else round(money["in_kind"] * whole / cash)
                for (day, sku), amount in zip(items, _parts(dollars, max(1, len(items)))):
                    if how == "deducted":                    # each division takes its own off an invoice
                        out += [(sku, rid, day, how, 1, x) for x in _parts(amount, places)]
                    else:
                        out.append((sku, rid, day, how, places, amount))
        for (day, sku), amount in zip(new, _parts(money["wf"], len(new))):
            out.append((sku, "RET-WHOLEFOODS", day, "free_fill", g10("RETAIL_DOORS")["WF"][t], amount))
        if money["sprouts"]:
            first = [(date(WINDOW_START.year + t, 1, 1), sku) for sku, since, gone, _w in shelf_plan.chain_shelf("Sprouts")
                     if since.year <= WINDOW_START.year + t and (gone is None or gone > date(WINDOW_START.year + t, 1, 1))]
            for (day, sku), amount in zip(first, _parts(money["sprouts"], len(first))):
                out.append((sku, "RET-SPROUTS", day, "free_fill", g10("RETAIL_DOORS")["Sprouts"][t], amount))
        took = [(day, sku, d, n) for day, sku in new for d, n in sorted(door_counts.get(sku, {}).items())]
        run, seen, doors = 0, 0, sum(x[3] for x in took)
        for day, sku, d, n in took:
            run += n
            amount = round(money["distributors"] * run / doors) - seen
            seen += amount
            out.append((sku, d, day, "free_fill", n, amount))
    return out


def deductions(rows: list[tuple], orders: list[tuple], taken: dict) -> list[tuple]:
    """[(order id, size, listed, cents, deduction's place in `rows`)]: A4.29's deducted share, taken off the first orders that
    bring the size in. `orders`: [(day, order id, account, cents, sizes)] shipped, in date order; `taken` {order: cents already deducted}."""
    room = {o[1]: o[3] - taken.get(o[1], 0) for o in orders}
    out, used = [], defaultdict(int)
    for i, (sku, rid, day, how, _places, amount) in enumerate(rows):
        if how != "deducted":
            continue
        mine = [o for o in orders if o[2] == rid and room[o[1]] >= amount]
        first = [o for o in mine if sku in o[4]] or [o for o in mine if o[0] >= day]
        if not first:
            raise RuntimeError(f"no order at {rid} can carry the ${amount / CENTS:,.2f} slotting on {sku}")
        o = min(first, key=lambda o: (used[sku, o[1]], o[0], o[1]))          # each division its own order while they last
        used[sku, o[1]] += 1
        room[o[1]] -= amount
        out.append((o[1], sku, day, amount, i))
    return out
