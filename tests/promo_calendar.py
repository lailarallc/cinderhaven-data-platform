"""The promo calendar against its rows (plan U11 slice 4). PYTEST_DONT_REWRITE

raw.promotions against A7.18 (events, types, lengths, promoted weeks), A3.10 (the depth mix) and A3.24 (funding), and
raw.distributor_mcb_windows against A7.18 and A4.13. Every figure is read here from the vendored row's own text, never from the
seeder's constants. Planted failures: tests/test_promo_calendar.py.

`w`: {"events": raw.promotions' rows, "windows": raw.distributor_mcb_windows' rows, "spans": {(account, size): {(first day,
first day off or None)}}}, the spans one a door,
"costs": {event: what it should have cost, $}, or None with the claims off}.
"""
from __future__ import annotations

import calendar
import math
import re
from collections import defaultdict
from datetime import date, timedelta
from functools import lru_cache

import yaml

import realism_bundle

SIGMAS = 4  # contract: not a registry value -- the width of the mean tests, bucket3's
BANNERS = {"RET-WALMART": "Walmart", "RET-KROGER": "Kroger", "RET-WHOLEFOODS": "WF", "RET-SPROUTS": "Sprouts",
           "RET-REGIONAL": "Regional"}                    # Costco: A7.18's "n/a"
DISTRIBUTORS = {"DIST-UNFI": "UNFI", "DIST-KEHE": "KeHE", "DIST-DPI": "DPI"}
YEARS = (2023, 2024, 2025)
WEEK = timedelta(days=7)
DAY = timedelta(days=1)
HALF_CENT = 0.005001  # contract: not a registry value -- a cost is stored to the cent, and floats part on the last bit
EVENT = ("promo_id", "sku", "account", "first", "last", "depth", "type", "cost", "funding")
WINDOW = ("mcb_id", "sku", "account", "first", "last", "rate")


@lru_cache(maxsize=None)
def rows() -> dict:
    """What the four rows say, from their text."""
    index = {r["anchor_id"]: r["value"] for r in
             yaml.safe_load((realism_bundle.VENDOR / "anchors.yml").read_text(encoding="utf-8"))}
    text = {k: " ".join(index[k].split()) for k in ("A7.18", "A3.10", "A3.24", "A4.13")}

    def band(row, before, after=""):
        found = re.search(re.escape(before) + r"(\d+)-(\d+)" + re.escape(after), text[row])
        assert found, f"{row} no longer prints {before!r}"
        return tuple(map(int, found.groups()))

    def one(row, pattern):
        found = re.search(pattern, text[row])
        assert found, f"{row} no longer prints {pattern!r}"
        return int(found[1])
    grocery, natural = band("A7.18", "SKU-retailer-year ", " at grocery"), band("A7.18", "at grocery, ", " at natural")
    return {
        "events": {"Kroger": band("A7.18", "Kroger "), "Walmart": band("A7.18", "Walmart "),
                   "WF": band("A7.18", "Whole Foods "), "Sprouts": band("A7.18", "Sprouts "),
                   "Regional": band("A7.18", "Regional ")},
        "windows": one("A7.18", r"distributors (\d+) \(MCB windows\)"),
        "weeks": {"TPR": band("A7.18", "grocery TPR ", " weeks"), "rollback": band("A7.18", "Walmart rollback "),
                  "feature": (one("A7.18", r"feature week (\d+)"),) * 2},
        "promoted": {"Kroger": grocery, "Regional": grocery, "WF": natural, "Sprouts": natural},
        "cycle": one("A7.18", r"Kroger \d+-\d+ \((\d+)-week ad cycle\)"),
        "depth": {"TPR": (one("A3.10", r"(\d+)% TPR"), *band("A3.10", "TPR ")),
                  "feature": (one("A3.10", r"(\d+)% feature"), *band("A3.10", "feature ")),
                  "deep": (one("A3.10", r"(\d+)% deep"), *band("A3.10", "deep "))},
        "funding": {"billback": one("A3.24", r"brand-funded (\d+)% billback"),
                    "off_invoice": one("A3.24", r"/ (\d+)% off-invoice")},
        "mcb": tuple(x / 100 for x in band("A4.13", "MCB via distributors ")),
    }


def year_of(first: date) -> int:
    """The year of the scan week's Saturday."""
    return (first + WEEK - DAY).year


def weeks_of(e: dict) -> int:
    return ((e["last"] - e["first"]).days + 1) // WEEK.days


def events(w: dict) -> list[dict]:
    return [dict(zip(EVENT, e)) for e in w["events"]]


def windows(w: dict) -> list[dict]:
    return [dict(zip(WINDOW, e)) for e in w["windows"]]


def by(items, *keys) -> dict:
    out = defaultdict(list)
    for x in items:
        out[tuple(k(x) if callable(k) else x[k] for k in keys)].append(x)
    return out


def listed(w: dict, account: str, sku: str, first: date, last: date) -> bool:
    """Whether one door lists the size over all of these days."""
    return any(since <= first and (gone is None or gone > last) for since, gone in w["spans"].get((account, sku), ()))


def whole_year(w: dict, accounts, year: int) -> list[tuple[str, str]]:
    return sorted((a, s) for a, s in w["spans"] if a in accounts and listed(w, a, s, date(year, 1, 1), date(year + 1, 1, 1) - DAY))


def expected_years(bundle) -> dict[str, list[int]]:
    """{account: the years A5.38 gives it dollars}."""
    share = bundle.constant("group10_floors", "SHARE")
    return {a: [y for t, y in enumerate(YEARS) if share[n][t]] for a, n in (BANNERS | DISTRIBUTORS).items()}


# ---------------------------------------------------------------- the retailers' events
def type_problems(w: dict, bundle) -> list[str]:
    """Rollbacks at Walmart, TPRs and features elsewhere, at every chain in every year it buys, and none at Costco."""
    got = {k: {e["type"] for e in v} for k, v in by(events(w), "account", lambda e: year_of(e["first"])).items()}
    want = {(a, y): {"rollback"} if BANNERS[a] == "Walmart" else {"TPR", "feature"}
            for a, years in expected_years(bundle).items() if a in BANNERS for y in years}
    return [f"{a} {y}: {sorted(got.get((a, y), set()))}, not {sorted(want.get((a, y), set()))}"
            for a, y in sorted(set(got) | set(want)) if got.get((a, y)) != want.get((a, y))]


def count_problems(w: dict, bundle) -> list[str]:
    """Events in A7.18's band: a size on a chain's list all year, and the chain's year at A7.26's sizes."""
    band, sizes = rows()["events"], bundle.constant("group10_floors", "AUTH_ALL")
    each = by(events(w), "account", "sku", lambda e: year_of(e["first"]))
    whole = by(events(w), "account", lambda e: year_of(e["first"]))
    bad = []
    for a, years in expected_years(bundle).items():
        if a not in BANNERS:
            continue
        low, high = band[BANNERS[a]]
        for y in years:
            n, places = len(whole[a, y]), sizes[BANNERS[a]][YEARS.index(y)]
            if not low * places <= n <= high * places:
                bad.append(f"{a} {y}: {n} events on {places} sizes")
            bad += [f"{a} {s} {y}: {len(each[a, s, y])} events" for _, s in whole_year(w, {a}, y)
                    if not low <= len(each[a, s, y]) <= high]
    return bad


def length_problems(w: dict) -> list[str]:
    """Whole scan weeks, each type's own length, and one event at a time for a size at a chain."""
    span, bad = rows()["weeks"], []
    for e in events(w):
        whole = e["first"].isoweekday() == 7 and e["last"].isoweekday() == 6
        low, high = span.get(e["type"], (0, 0))
        if not whole or not low <= weeks_of(e) <= high:
            bad.append(f"{e['promo_id']}: a {e['type']} from {e['first']} to {e['last']}")
    for (a, s), v in by(events(w), "account", "sku").items():
        v.sort(key=lambda e: e["first"])
        bad += [f"{a} {s}: {x['promo_id']} runs into {y['promo_id']}" for x, y in zip(v, v[1:]) if y["first"] <= x["last"]]
    return bad


def promoted_week_problems(w: dict, bundle) -> list[str]:
    """A size on the list all year is promoted for the row's weeks. Walmart's rollbacks carry no total."""
    each, bad = by(events(w), "account", "sku", lambda e: year_of(e["first"])), []
    for a, b in BANNERS.items():
        if b not in rows()["promoted"]:
            continue
        low, high = rows()["promoted"][b]
        for y in expected_years(bundle)[a]:
            for _, s in whole_year(w, {a}, y):
                n = sum(map(weeks_of, each[a, s, y]))
                if not low <= n <= high:
                    bad.append(f"{a} {s} {y}: {n} promoted weeks")
    return bad


def cycle_problems(w: dict) -> list[str]:
    """Kroger's events open with its ad cycle, Whole Foods' with the month."""
    bad = []
    for e in events(w):
        year, end = year_of(e["first"]), e["first"] + WEEK - DAY
        nth = (end - date(year, 1, 1)).days // WEEK.days
        if BANNERS.get(e["account"]) == "Kroger" and nth % rows()["cycle"]:
            bad.append(f"{e['promo_id']}: Kroger's week {nth + 1}")
        if BANNERS.get(e["account"]) == "WF" and end.day > WEEK.days:
            bad.append(f"{e['promo_id']}: Whole Foods' {end}")
    return bad


def listing_problems(w: dict) -> list[str]:
    return [f"{e['promo_id']}: {e['sku']} is not on {e['account']}'s list from {e['first']} to {e['last']}"
            for e in events(w) if not listed(w, e["account"], e["sku"], e["first"], e["last"])]


def tier(depth: float) -> str | None:
    """A3.10's tier: a depth on the line between two is the deeper one's."""
    for name, (_share, low, high) in sorted(rows()["depth"].items(), key=lambda kv: -kv[1][1]):
        if low / 100 <= depth <= high / 100:
            return name
    return None


def share_problems(items: list, key, shares: dict, what: str) -> list[str]:
    """Each kind's part of a retailer-year's events, to within one event."""
    bad = []
    for (a, y), v in sorted(by(items, "account", lambda e: year_of(e["first"])).items()):
        got = by(v, key)
        for k in sorted(set(shares) | {x for x, in got}, key=str):
            want = len(v) * shares.get(k, 0) / 100
            if abs(len(got[k,]) - want) >= 1:
                bad.append(f"{a} {y}: {len(got[k,])} {what} {k}, the row gives {want:.1f} of {len(v)}")
    return bad


def even_problems(values: list[float], low: float, high: float, what: str) -> list[str]:
    """An even draw's mean sits at the middle of its range."""
    if not values:
        return [f"{what}: none"]
    room = SIGMAS * (high - low) / math.sqrt(12 * len(values))
    mean = sum(values) / len(values)
    return [f"{what}: mean {mean:.4f}, the range's middle is {(low + high) / 2:.4f}"] if abs(mean - (low + high) / 2) > room else []


def depth_problems(w: dict) -> list[str]:
    """A3.10's 60 / 30 / 10 in every retailer-year, even inside each tier, and a feature at a feature's depth."""
    all_, mix = events(w), rows()["depth"]
    for e in all_:
        e["tier"] = tier(float(e["depth"]))
    bad = share_problems(all_, "tier", {k: v[0] for k, v in mix.items()}, "at depth")
    for k, (_share, low, high) in mix.items():
        bad += even_problems([float(e["depth"]) for e in all_ if e["tier"] == k], low / 100, high / 100, k)
    return bad + [f"{e['promo_id']}: a {e['type']} at {float(e['depth']):.0%}" for e in all_
                  if e["type"] != "rollback" and (e["type"] == "feature") != (e["tier"] == "feature")]


def funding_problems(w: dict) -> list[str]:
    return share_problems(events(w), "funding", rows()["funding"], "funded by")


# ---------------------------------------------------------------- the distributors' windows
def window_problems(w: dict, bundle) -> list[str]:
    """A7.18's windows for a size a distributor lists all year, each opening a month of its own, in the years the distributor
    is an account, while the size is listed; never more than the row's for a size listed part of a year. A window runs to the
    last day of its opening month, so a size never has two open at one distributor."""
    six, all_, bad = rows()["windows"], windows(w), []
    each = by(all_, "account", "sku", lambda x: x["first"].year)
    years = expected_years(bundle)
    for a in DISTRIBUTORS:
        for y in years[a]:
            full = whole_year(w, {a}, y)
            bad += [f"{a} {s} {y}: {len(each[a, s, y])} windows" for _, s in full if len(each[a, s, y]) != six]
            if not full:
                bad.append(f"{a} {y}: lists no size all year")
    for (a, s, y), v in sorted(each.items()):
        if y not in years.get(a, ()):
            bad.append(f"{a} {s}: a window in {y}, when it is no account")
        if len(v) > six or len({x["first"] for x in v}) < len(v):
            bad.append(f"{a} {s} {y}: {len(v)} windows in {len({x['first'] for x in v})} months")
    for x in all_:
        if x["first"].day != 1 or not listed(w, x["account"], x["sku"], x["first"], x["first"]):
            bad.append(f"{x['mcb_id']}: {x['sku']} at {x['account']} from {x['first']}")
        month = x["first"].replace(day=calendar.monthrange(x["first"].year, x["first"].month)[1])
        if x["last"] != month:
            bad.append(f"{x['mcb_id']}: opens {x['first']} and ends {x['last']}, not its month's last day")
    for (a, s), v in sorted(by(all_, "account", "sku").items()):
        v.sort(key=lambda x: x["first"])
        bad += [f"{a} {s}: two windows open on {q['first']}" for p, q in zip(v, v[1:]) if p["last"] is None or q["first"] <= p["last"]]
    return bad


def rate_problems(w: dict) -> list[str]:
    low, high = rows()["mcb"]
    rates = [float(x["rate"]) for x in windows(w)]
    return [f"an MCB rate of {r:.4f}" for r in rates if not low <= r <= high] + even_problems(rates, low, high, "MCB rate")


def cost_problems(w: dict) -> list[str]:
    """An event's cost follows CLAIMS_ON. Off (`w["costs"]` is None), every cost is empty. On, every event carries its own, to the cent.
    No dollar is printed: what a phantom would have sold is truth's."""
    due, out = w["costs"], []
    for e in events(w):
        if due is None:
            out += [f"{e['promo_id']}: a cost with the claims off"] if e["cost"] is not None else []
        elif e["cost"] is None:
            out.append(f"{e['promo_id']}: no cost")
        elif e["promo_id"] not in due or abs(float(e["cost"]) - due[e["promo_id"]]) > HALF_CENT:
            out.append(f"{e['promo_id']}: not what its units cost at A4.13's rates")
    return out


def costs(cur, bundle) -> dict | None:
    """{promo_id: what the event costs, $}: event_cost on what the account paid for the units it sold on deal. None with the claims off."""
    import seed_orders
    import seed_trade_claims as tc
    import trade_share
    if not tc.CLAIMS_ON:
        return None
    cur.execute(trade_share.ORDERS_SQL)
    invoiced = defaultdict(float)
    for account, month, v in cur.fetchall():
        invoiced[account, month.year] += float(v)
    return {e.event_id: sum(tc.event_cost(e, bundle).values()) for e in tc.retail_events(cur, seed_orders.load_sales(cur), invoiced, bundle)}


def problems(w: dict, bundle) -> dict[str, list[str]]:
    return {"types": type_problems(w, bundle), "counts": count_problems(w, bundle), "lengths": length_problems(w),
            "promoted weeks": promoted_week_problems(w, bundle), "cycles": cycle_problems(w), "listings": listing_problems(w),
            "depths": depth_problems(w), "funding": funding_problems(w), "windows": window_problems(w, bundle),
            "rates": rate_problems(w), "costs": cost_problems(w)}


# ---------------------------------------------------------------- the worlds
def spans(stores, listings, bundle) -> dict:
    """`stores` [(door, banner's account or distributor)], `listings` [(size, door, first day, first day off)]. UNFI serves Whole
    Foods' doors, and part of KeHE's were DPI's in 2023 (seed_orders)."""
    from seed_orders import dpi_doors
    serves = {s: {a} | ({"DIST-UNFI"} if a == "RET-WHOLEFOODS" else set()) for s, a in stores}
    early = {store for _sku, store, since, _gone in listings if since.year == YEARS[0]}
    for s in dpi_doors(sorted(s for s, a in stores if a == "DIST-KEHE"), early, bundle):
        serves[s].add("DIST-DPI")
    out = defaultdict(set)
    for sku, store, since, gone in listings:
        for a in serves[store]:
            out[a, sku].add((since, gone))
    return dict(out)


def offline(bundle) -> dict:
    """seed_shared's own calendar on this run seed, with no database."""
    import seed_config as c
    import seed_shared
    got, kept = {}, seed_shared.copy_rows
    seed_shared.copy_rows = lambda cur, table, cols, data: got.__setitem__(table, data)
    try:
        stores = seed_shared.seed_stores(None, c.init_rng(c.SHARED_STREAMS["stores"]))
        listings = seed_shared.seed_distribution_log(None, c.init_rng(c.SHARED_STREAMS["distribution_log"]), stores)
        seed_shared.seed_promo_tables(None, stores, listings)
    finally:
        seed_shared.copy_rows = kept
    return {"costs": None, "events": got["raw.promotions"], "windows": got["raw.distributor_mcb_windows"],
            "spans": spans([(s["store_id"], s["retailer_id"] or s["distributor_id"]) for s in stores], listings, bundle)}


def built(cur, bundle) -> dict:
    """The same, from a built world."""
    def query(sql):
        cur.execute(sql)
        return cur.fetchall()
    return {"costs": costs(cur, bundle), "events": query("SELECT promo_id, sku, retailer_id, start_week, end_week, discount_depth_pct, promo_type, promo_cost, "
                            "funding_mechanism FROM raw.promotions ORDER BY 1"),
            "windows": query("SELECT mcb_id, sku, distributor_id, start_date, end_date, mcb_rate_pct "
                             "FROM raw.distributor_mcb_windows ORDER BY 1"),
            "spans": spans(query("SELECT store_id, coalesce(retailer_id, distributor_id) FROM raw.stores ORDER BY 1"),
                           query("SELECT sku, store_id, authorized_date, deauthorized_date FROM raw.distribution_log"), bundle)}
