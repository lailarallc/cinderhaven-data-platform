"""Shared configuration for all Cinderhaven seed generators.

Defines the product catalog, retailers, distributors, and date windows
that every pipeline generator imports. Single source of truth for IDs,
names, and relationships.
"""
from __future__ import annotations

import os
import random
from datetime import date, timedelta

import prod_guard

# ── FROZEN (cinderhaven-data-v2) ────────────────────────────────────
# Editing any value below re-baselines the entire portfolio.
# Additive regens MUST NOT touch this block.
# Verified against Postgres SSOT 2026-06-04. See CINDERHAVEN_CANONICAL.md.
SEED = 42
WINDOW_START = date(2023, 1, 1)
WINDOW_END = date(2026, 1, 2)

# ── RUN SEED (plan U2) ────────────────────────────────────────────
# Every stream on the generation path is built by init_rng, which shifts its
# constant by RUN_SEED * RUN_SEED_STRIDE. Run seed 0 is today's world, stream
# for stream. Any other run seed moves every stream, and a shift by one amount
# keeps distinct constants distinct. The stride sits far above every stream
# constant (all < 1000), so no two run seeds share a stream. U9 R1 step 3d gave
# every stream a constant of its own (tests/test_u9_streams.py holds it).
RUN_SEED_STRIDE = 1_000_000
_run_seed = os.environ.get("CINDERHAVEN_RUN_SEED", "0")
if not _run_seed.isdigit():
    raise ValueError(f"CINDERHAVEN_RUN_SEED must be a whole number >= 0, got {_run_seed!r}")
RUN_SEED = int(_run_seed)


def init_rng(seed: int = SEED) -> random.Random:
    """Create a seeded RNG for deterministic generation: the stream constant, shifted by the run seed."""
    return random.Random(seed + RUN_SEED * RUN_SEED_STRIDE)


def keyed_rng(seed: int, *key) -> random.Random:
    """One item's own stream inside a mechanism (principle 11): what the item draws depends on its key alone, never on
    which other items exist or in what order they draw. A string seed hashes the same on every platform."""
    return random.Random(":".join(map(str, (seed + RUN_SEED * RUN_SEED_STRIDE, *key))))

# The harness passes the whole DSN, credential included (tests/harness.py child_env). No password is read from a
# standing variable (owner, 2026-12-17); the default names no password.
DATABASE_URL = os.environ.get("DATABASE_URL", "host=localhost port=5432 dbname=cinderhaven user=postgres")
# Every importer is a seed script that writes to DATABASE_URL; refuse a fly tunnel to production.
prod_guard.check(DATABASE_URL)

# -- Retailers (5 contracted + 1 regional group) --

RETAILERS = [
    {"retailer_id": "RET-WALMART",    "name": "Walmart",      "dispute_portal_name": "RetailLink", "dispute_portal_url": "https://retaillink.walmart.com", "dispute_method": "portal", "banner_type": "national retailer"},
    {"retailer_id": "RET-COSTCO",     "name": "Costco",       "dispute_portal_name": "Costco Vendor Portal", "dispute_portal_url": "https://vendor.costco.com", "dispute_method": "portal", "banner_type": "club retailer"},
    {"retailer_id": "RET-WHOLEFOODS", "name": "Whole Foods",  "dispute_portal_name": "Whole Foods Vendor", "dispute_portal_url": "https://vendor.wholefoods.com", "dispute_method": "email", "banner_type": "natural retailer"},
    {"retailer_id": "RET-SPROUTS",    "name": "Sprouts",      "dispute_portal_name": None, "dispute_portal_url": None, "dispute_method": "email", "banner_type": "natural retailer"},
    {"retailer_id": "RET-KROGER",     "name": "Kroger",       "dispute_portal_name": "Kroger Vendor Net", "dispute_portal_url": "https://vendornet.kroger.com", "dispute_method": "portal", "banner_type": "national retailer"},
    {"retailer_id": "RET-REGIONAL",   "name": "Regional Group", "dispute_portal_name": None, "dispute_portal_url": None, "dispute_method": "email", "banner_type": "regional retailer"},
]

# -- Distributors --

# A9.11: every distributor's stated terms are net 30 (owner, 2026-12-16: DPI's old "Net 21" was a second value for a
# registered quantity and retires). Margins on sell price are A3.05's.
DISTRIBUTOR_TERMS_DAYS = 30
DISTRIBUTORS = [
    {"distributor_id": "DIST-UNFI",  "name": "UNFI",  "type": "national", "margin_pct": 0.22, "payment_terms_days": DISTRIBUTOR_TERMS_DAYS, "banner_type": "distributor"},
    {"distributor_id": "DIST-KEHE",  "name": "KeHE",  "type": "national", "margin_pct": 0.20, "payment_terms_days": DISTRIBUTOR_TERMS_DAYS, "banner_type": "distributor"},
    {"distributor_id": "DIST-DPI",   "name": "DPI Northwest", "type": "regional", "margin_pct": 0.18, "payment_terms_days": DISTRIBUTOR_TERMS_DAYS, "banner_type": "distributor"},
]

# -- Product catalogue (U9, origin-R1): A2.01's 39 sizes and Costco's accepted club packs --
# Read from the spec bundle (generation/realism_bundle.py, Bundle.catalogue()): group 10's 20 recipes, their
# sizes (A2.03), packs (A2.05), list prices (A3.30) and weights (A2.20). Names and codes (platform DECISIONS
# 2026-12-05, "R1's names and codes"): each recipe takes one 50-SKU-era product's name; that old code is the
# base product id; a size is the base plus -S or -L, a club pack the base plus -C.
# msrp and cogs_per_unit are set with the price waterfall below (R2; the costing loose ends).

_RECIPE_BASE = [  # group 10 recipe index -> (base code, name)
    ("CHP-AS-001", "Smoky Chipotle BBQ Sauce"),
    ("CHP-AS-002", "Roasted Garlic Marinara"),
    ("CHP-AS-003", "Spicy Habanero Hot Sauce"),
    ("CHP-AS-004", "Sweet Thai Chili Sauce"),
    ("CHP-AS-005", "Classic Tomato Basil"),
    ("CHP-AS-006", "Balsamic Fig Glaze"),
    ("CHP-SC-001", "Bourbon Bacon Jam"),
    ("CHP-SC-002", "Caramelized Onion Spread"),
    ("CHP-SC-005", "Roasted Red Pepper Hummus"),
    ("CHP-SC-006", "Artichoke Spinach Dip"),
    ("CHP-PS-004", "Extra Virgin Olive Oil"),
    ("CHP-PS-002", "Wildflower Honey"),
    ("CHP-PS-009", "Maple Syrup Grade A"),
    ("CHP-PS-007", "Smoked Paprika"),
    ("CHP-DG-001", "Wild Rice Blend"),
    ("CHP-DG-002", "Quinoa Medley"),
    ("CHP-DG-004", "Organic Lentils"),
    ("CHP-SB-001", "Dark Chocolate Sea Salt Bites"),
    ("CHP-SB-002", "Almond Butter Protein Bites"),
    ("CHP-SB-003", "Coconut Cashew Clusters"),
]
_SIZE_SUFFIX = ("-S", "-L")
CLUB_FROM = date(2025, 4, 1)   # A7.26: Costco takes its accepted club packs from Q2 y3 (window y1 = 2023)


def _build_catalogue():
    import realism_bundle  # deferred: generation/ is on sys.path for every seeder and test that reads this
    cat = realism_bundle.load().catalogue()
    sellable, club = [], []
    for c in cat:
        base, name = _RECIPE_BASE[c["recipe"]]
        size = f"{c['size']} {c['uom']}"
        row = {
            "sku": base + (_SIZE_SUFFIX[c["size_index"]] if c["club"] is None else "-C"),
            "base_product_id": base,
            "product_name": f"{name} {size}" + (" Club Pack" if c["club"] is not None else ""),
            "product_line": c["line"],
            "kind": c["kind"],
            "size_index": c["size_index"],        # A2.03's size within the recipe; None for a club pack
            "mode": c["mode"],                    # A5.22: group 10's in-house ("in") or co-packed ("co") recipe
            "net_content_value": c["size"],
            "net_content_uom": c["uom"],
            "list_price": c["list_price"],
            "unit_weights": c["weight"],          # (net, packaging, filled) lb, A2.20 (club sizes: A220_CLUB)
            "equivalized_oz": float(c["size"]),   # label ounces, fl oz as oz; A2.03's club sizes are already multiplied out
            "case_dims": c["case_dims"],          # (L, W, H) in, A2.21
            "case_weight_lbs": round(c["case_product_lb"] + c["carton_lb"], 2),   # A2.21 product + A2.23 carton
            "pallet": c["pallet"],                # {channel: (Ti, Hi)}, A2.07 at A2.22's and A2.23's central
            "msrp": None,                         # the natural shelf (R2, below)
            "case_pack_qty": c["case_pack"],
            "cogs_per_unit": None,                # A3.29's rolled standard for the size (below)
            "pack_format": "club" if c["club"] is not None else "each",
            "available_from": CLUB_FROM if c["club"] is not None else WINDOW_START,
        }
        (club if c["club"] is not None else sellable).append(row)
    return sellable, club


ALL_SKUS, CLUB_SKUS = _build_catalogue()   # 39 sellable at window start; club packs exist from Q2 y3 (not sold yet)

# -- The window's launches (R4; ruled 2026-12-20, owner queue 20261220-0110 item 1) --
# The pinned trial says when each of its nine launches starts and whether it is made in-house or co-packed, and gives
# it no recipe. Each is a new flavour on an existing line, in the line's small size, at that size's registered price,
# cost, case and weight. The line is drawn on its own stream among the 20 recipes made the launch's way, each recipe
# with equal weight. Names and codes are taken in the order written: first the 50-SKU era's retired products of that
# kind, then new codes. This seed, these weights and these lists were committed before the draw was read.
LAUNCH_LINE_SEED = 395
_LAUNCH_NAMES = {
    ("sauce", "jar"): [("CHP-AS-007", "Lemon Herb Chimichurri"), ("CHP-AS-010", "Carolina Gold BBQ"),
                       ("CHP-AS-009", "Truffle Mushroom Sauce"), ("CHP-AS-008", "Mango Jalapeno Salsa"),
                       ("CHP-AS-011", "Charred Scallion Sauce")],
    ("condiment", "jar"): [("CHP-SC-004", "Sun-Dried Tomato Tapenade"), ("CHP-SC-003", "Pickled Jalapeno Relish"),
                           ("CHP-SC-009", "Raspberry Chipotle Glaze"), ("CHP-SC-010", "Lemon Curd"),
                           ("CHP-SC-011", "Apple Mustard Chutney")],
    ("condiment", "tub"): [("CHP-SC-007", "Everything Bagel Spread"), ("CHP-SC-012", "Beet and Dill Dip"),
                           ("CHP-SC-013", "White Bean Rosemary Dip"), ("CHP-SC-014", "Lemon Tahini Dip"),
                           ("CHP-SC-015", "Smoked Carrot Dip")],
    ("oil", "jar"): [("CHP-PS-011", "Lemon Olive Oil"), ("CHP-PS-012", "Garlic Olive Oil"),
                     ("CHP-PS-013", "Basil Olive Oil"), ("CHP-PS-014", "Chili Olive Oil"), ("CHP-PS-015", "Rosemary Olive Oil")],
    ("honey", "jar"): [("CHP-PS-016", "Hot Chili Honey"), ("CHP-PS-017", "Orange Blossom Honey"),
                       ("CHP-PS-018", "Buckwheat Honey"), ("CHP-PS-019", "Lavender Honey"), ("CHP-PS-020", "Clover Honey")],
    ("maple", "jar"): [("CHP-PS-021", "Dark Robust Maple Syrup"), ("CHP-PS-022", "Cinnamon Maple Syrup"),
                       ("CHP-PS-023", "Vanilla Maple Syrup"), ("CHP-PS-024", "Smoked Maple Syrup"),
                       ("CHP-PS-025", "Ginger Maple Syrup")],
    ("spice", "jar"): [("CHP-PS-008", "Italian Seasoning Blend"), ("CHP-PS-005", "Sea Salt Blend"),
                       ("CHP-PS-006", "Cracked Black Pepper"), ("CHP-PS-026", "Garlic Herb Blend")],
    ("dried", "jar"): [("CHP-DG-006", "Roasted Chickpeas"), ("CHP-DG-003", "Steel Cut Oats"),
                       ("CHP-DG-008", "Dried Mango Slices"), ("CHP-DG-009", "Coconut Flakes Unsweetened")],
    ("snack", "jar"): [("CHP-SB-010", "Tahini Date Energy Bites"), ("CHP-SB-006", "Honey Walnut Bites"),
                       ("CHP-SB-008", "Maple Pecan Clusters"), ("CHP-SB-011", "Espresso Cacao Bites")],
}


QUARTERS_PER_YEAR = 4
MONTHS_PER_QUARTER = 3


def quarter_start(q: int) -> date:
    """The first day of window quarter q; 2022's are below 0. A launch lists on it; a size that leaves in q is gone on it."""
    year, i = divmod(q, QUARTERS_PER_YEAR)
    return date(WINDOW_START.year + year, MONTHS_PER_QUARTER * i + 1, 1)


def _build_launches():
    """(the nine launches in the trial's order, {trial id: code})."""
    import realism_bundle  # deferred, as in _build_catalogue
    trial = realism_bundle.load().trial()
    small = [p for p in ALL_SKUS if p["size_index"] == 0]
    names = {k: iter(v) for k, v in _LAUNCH_NAMES.items()}
    rng = init_rng(LAUNCH_LINE_SEED)
    out, code_of = [], {}
    for x in trial["launches"]:
        like = rng.choice([p for p in small if p["mode"] == x["mode"]])
        kind, *form = like["kind"].split()
        base, name = next(names[kind, form[0] if form else "jar"])
        row = dict(like, sku=f"{base}-S", base_product_id=base, available_from=quarter_start(x["quarter"]),
                   product_name=f"{name} {like['net_content_value']} {like['net_content_uom']}", like=like["sku"])
        out.append(row)
        code_of[x["id"]] = row["sku"]
    return out, code_of


LAUNCH_SKUS, LAUNCH_CODE = _build_launches()
FIRST_LAUNCH_ID = 1000     # group 11's ids: a 2022 launch is 1000 and up, a window launch 2000 and up


def _discontinued():
    """{size: the first day it is out of the catalogue}, the trial's eleven exits (spec DECISIONS#u10-launch-record): a pruned
    size goes on its quarter's first day, at the annual cycle; a launch that exits goes as the next quarter opens."""
    import realism_bundle  # deferred, as in _build_catalogue
    trial = realism_bundle.load().trial()
    name = LAUNCH_CODE | {i: ALL_SKUS[k]["sku"] for i, _r, _m, k in trial["window_start"]["skus"]}
    return {name[x["id"]]: quarter_start(x["quarter"] + (x["id"] >= FIRST_LAUNCH_ID)) for x in trial["exits"]}


DISCONTINUED = _discontinued()
ALL_PRODUCTS = ALL_SKUS + CLUB_SKUS + LAUNCH_SKUS   # every product the window ever sells; the launches last


#: A7.09: the year before the window, when the 39's histories start; 2022's launches start on their own quarter
PRE_PERIOD = date(WINDOW_START.year - 1, 1, 1)


def _in_catalogue_from():
    """{size: the first day of its history}."""
    import realism_bundle  # deferred, as in _build_catalogue
    trial = realism_bundle.load().trial()
    name = {i: ALL_SKUS[k]["sku"] for i, _r, _m, k in trial["window_start"]["skus"]}
    late = {name[x["id"]]: quarter_start(q0) for x in trial["listings"] if x["id"] in name for _a, q0, *_ in x["listings"]}
    return ({p["sku"]: late.get(p["sku"], PRE_PERIOD) for p in ALL_SKUS}
            | {p["sku"]: p["available_from"] for p in CLUB_SKUS + LAUNCH_SKUS})


IN_CATALOGUE_FROM = _in_catalogue_from()


def on_sale(p: dict, day: date) -> bool:
    """Whether the product is in the catalogue on `day`."""
    return p["available_from"] <= day < DISCONTINUED.get(p["sku"], date.max)


def catalogue_on(day: date) -> list[dict]:
    """The single sizes on sale on `day`: 39 on the window's first (A2.01), the club packs beside them."""
    return [p for p in ALL_SKUS + LAUNCH_SKUS if on_sale(p, day)]

# -- U9 origin-R2: the price waterfall --
# Wholesale is A3.04's list by account: A3.30's list for the size (the natural list, Whole Foods'), times the account's
# A3.04 price over Whole Foods' (A3.05: a distributor's is list less its margin on the sell price), back-cast to y1 and
# y2 through A3.22's increases (Walmart on its realized increase after A4.13's give-back): group 9's _price_index. The
# club packs take A3.30's club price on Costco's index. The shelf is A3.08's: A3.30's y3 shelf by banner for each size
# (group 10's price_list, club_list); in y1 and y2 a banner whose 12 oz steps in group 10's shelf_series (Kroger) sits
# one banner ending lower on every size, and holds where the 12 oz holds. A distributor-served door prices as Whole
# Foods does (SHELF_OF). MSRP and DTC's everyday price are the natural shelf (A3.08, A3.18). Prices change each
# 1 January. Costco buys its club packs and nothing else.
PRICE_ACCOUNT = {"RET-WALMART": "Walmart", "RET-KROGER": "Kroger", "RET-WHOLEFOODS": "WF", "RET-SPROUTS": "Sprouts",
                 "RET-REGIONAL": "Regional", "RET-COSTCO": "Costco", "DIST-UNFI": "UNFI", "DIST-KEHE": "KeHE",
                 "DIST-DPI": "DPI"}


def _cents(x) -> float:
    """An exact price to the cent, half up."""
    from fractions import Fraction
    return float(Fraction(int(Fraction(x) * 100 + Fraction(1, 2)), 100))


def _price_tables():
    from fractions import Fraction
    import realism_bundle  # deferred, as in _build_catalogue
    b = realism_bundle.load()
    g9 = lambda n: b.constant("group9_ledger", n)      # noqa: E731
    g10 = lambda n: b.constant("group10_floors", n)    # noqa: E731
    q = lambda x: Fraction(str(x))                     # noqa: E731
    index = g9("_price_index")([q(a) for a in g9("ASK")], q(g9("GIVEBACK")))
    price = g9("PRICE")
    series = g10("shelf_series")()
    low = q(g10("A330_LOW"))
    rows = {(r["kind"], r["j"]): r for r in g10("price_list")()}
    clubs = {c["kind"]: c for c in g10("club_list")()}
    whole, shelf = {}, {}
    for p in ALL_PRODUCTS:
        sku = p["sku"]
        if p["pack_format"] == "club":
            for t in range(3):
                whole[(sku, "Costco", t)] = _cents(q(g10("A330_CLUB")[p["kind"]]) * index["Costco"][t])
                shelf[(sku, "Costco", t)] = _cents(clubs[p["kind"]]["shelf"])
            continue
        r = rows[(p["kind"], p["size_index"])]
        for acct in price:
            if acct != "small":
                for t in range(3):
                    whole[(sku, acct, t)] = _cents(r["list"] * q(price[acct]) / q(price["WF"]) * index[acct][t])
        for bn, (top, _margin) in r["shelf"].items():
            ladder = [Fraction(i * 10 + 9, 100) for i in range(600)] if r["list"] < low else g10("_ladder")(bn)
            lower = max(x for x in ladder if x < top)
            for t in range(3):
                stepped = series[bn]["shelf"][t] < series[bn]["shelf"][2]
                shelf[(sku, bn, t)] = _cents(lower if stepped else top)
    return whole, shelf


def _standard_costs() -> dict:
    """A3.29's rolled standard by size (U9 costing loose ends, A11.32): the 12 oz's printed standard, A3.01's
    manufactured cost rolled once at the 2023 cost level, carried to each size and club pack by A3.30's cost for it
    over the 12 oz's (group 10's price_list and club_list), to the cent. The mart costs a unit here; the P&L at
    landed, so A11.32's gap is the mart's."""
    from fractions import Fraction
    import realism_bundle  # deferred, as in _build_catalogue
    b = realism_bundle.load()
    g10 = lambda n: b.constant("group10_floors", n)    # noqa: E731
    std = Fraction(str(b.printed("group9_ledger", "A3.29", "A3.29's rolled standard, the mart's cost a jar")[0]))
    cost12 = Fraction(str(b.constant("group9_ledger", "COST_12")))
    rows = {(r["kind"], r["j"]): Fraction(r["cost"]) for r in g10("price_list")()}
    clubs = {c["kind"]: Fraction(c["cost"]) for c in g10("club_list")()}
    return {p["sku"]: _cents(std * (clubs[p["kind"]] if p["pack_format"] == "club"
                                    else rows[(p["kind"], p["size_index"])]) / cost12)
            for p in ALL_PRODUCTS}


WHOLESALE_BY_YEAR, SHELF_BY_YEAR = _price_tables()
_STANDARD = _standard_costs()
for _p in ALL_PRODUCTS:   # MSRP is the natural shelf in the list's base year (A3.08), y3
    _p["msrp"] = SHELF_BY_YEAR[(_p["sku"], "Costco" if _p["pack_format"] == "club" else "WF", 2)]
    _p["cogs_per_unit"] = _STANDARD[_p["sku"]]


_LISTS_FROM = {p["sku"]: p["available_from"] for p in CLUB_SKUS + LAUNCH_SKUS}


def window_year(day) -> int:
    return min(2, max(0, day.year - WINDOW_START.year))


def wholesale_price(account_id: str, sku: str, day) -> float:
    """A3.04's list for this account and size in effect on `day`. An order ahead of a launch is on the launch's first list, and a
    last order after a size leaves the catalogue is on the last list it had."""
    day = max(day, _LISTS_FROM.get(sku, day))
    if sku in DISCONTINUED:
        day = min(day, DISCONTINUED[sku] - timedelta(days=1))
    return WHOLESALE_BY_YEAR[(sku, PRICE_ACCOUNT[account_id], window_year(day))]


def takes(account_id: str, p: dict) -> bool:
    """Whether the account has a price for the product: Costco for its club packs, everyone else for the 39 sizes."""
    return (account_id == "RET-COSTCO") == (p["pack_format"] == "club")


def shelf_price(banner: str, sku: str, t: int) -> float:
    """A3.08's everyday shelf at a banner in window year t; the independents price as Whole Foods (SHELF_OF)."""
    return SHELF_BY_YEAR[(sku, "WF" if banner == "independents" else banner, t)]
PRODUCT_LINES = {}
for _p in ALL_SKUS:
    PRODUCT_LINES.setdefault(_p["product_line"], []).append(
        (_p["sku"], _p["product_name"], _p["msrp"], _p["case_pack_qty"], _p["cogs_per_unit"]))

# Step 1 re-key (interim until R1 step 3): every list keyed on a 50-SKU-era code moves to the base product's sizes.
# A per-SKU attribute (archetype, season, packaging) goes to every size of its base; a one-SKU membership (risk,
# borderline, void, copack row, history profile) goes to the base's -S size. Retired codes drop out.
SIZES_OF_BASE = {}
for _p in ALL_SKUS:
    SIZES_OF_BASE.setdefault(_p["base_product_id"], []).append(_p["sku"])


def _rekey_one(code):
    sizes = SIZES_OF_BASE.get(code)
    return sizes[0] if sizes else None


def _rekey_list(codes):
    return [n for n in (_rekey_one(c) for c in codes) if n]


def _rekey_attr(d):
    return {s: v for c, v in d.items() for s in SIZES_OF_BASE.get(c, [])}


# -- SKU sets the other paths key on (plan U2: one catalog) --
# Moved here verbatim from seed_scan_data.py and seed_void_patterns.py; no
# value changed (origin-R1 re-keys them in U9). Each path keeps its own
# iteration order: these are read in the order written.

# The void seeder's cluster and scatter are drawn on the door plan, inside A7.26's assortments (U9 R5 part 2,
# seed_void_patterns.never_stocked); no SKU list is fixed here.


# seed_product_master_history.py draws per SKU in code order (AS, DG, PS,
# SB, SC); ALL_SKUS runs in catalog order (AS, PS, SC, DG, SB). Derived
# from the catalog, in that path's order.
PRODUCT_MASTER_HISTORY_SKUS = sorted(p["sku"] for p in ALL_SKUS)

# -- copack (plan U2; ported from production-demand-forecast's db/seed_copack.py) --
# Production config and the schedule derive from the catalog (U9 R1 step 3c); stock derives from the generated
# orders in seed_copack. The line by product-line code is the copack schema's contract; Specialty Condiments
# 001-005 share Line A with the sauces, 006-010 run on Line B.
_COPACK_LINE_RULES = {
    "AS": "LINE-A",
    "SC-A": "LINE-A",
    "SC-B": "LINE-B",
    "DG": "LINE-B",
    "PS": "LINE-B",
    "SB": "LINE-B",
}
_COPACK_NOTES = {
    "CHP-AS-001": "Top-selling sauce. February 2025 OOS event. Hero demo SKU.",
    "CHP-SC-001": "Shares Line A with Artisan Sauces. Conflict demo SKU.",
}
# The two story SKUs' notes go to the base's -S size, the size the schedule's checks name
_COPACK_NOTES = {_rekey_one(k): v for k, v in _COPACK_NOTES.items() if _rekey_one(k)}


# U9 R1 step 3c: lead time and minimum run are A5.29's, by the size's A5.22 mode (group 10's in-house or co-packed
# recipe): in-house 2-3 weeks and 2,000 units, co-pack 6-8 weeks and 5,000 units. The longer lead is the one a planner
# books against; the run is in whole cases of the size's pack. The line stays the copack schema's contract.
A529_LEAD_WEEKS = {"in": 3, "co": 8}
A529_MIN_RUN_UNITS = {"in": 2000, "co": 5000}


def _copack_rule(p: dict) -> tuple:
    sku = p["sku"]
    code = sku[4:6]
    if code == "SC":
        code = "SC-A" if int(sku[7:10]) <= 5 else "SC-B"   # the base's number; sizes carry -S/-L/-C
    line = _COPACK_LINE_RULES[code]
    return line, A529_LEAD_WEEKS[p["mode"]], -(-A529_MIN_RUN_UNITS[p["mode"]] // p["case_pack_qty"])


# (sku, line_id, lead_time_weeks, min_run_cases, notes), catalog order; the club packs last (U9 R1 step 3b: every
# product_master SKU has a production config, and a club pack runs on its recipe's line)
COPACK_SKU_PRODUCTION_CONFIG = [(p["sku"], *_copack_rule(p), _COPACK_NOTES.get(p["sku"]))
                                for p in ALL_PRODUCTS]
_MIN_RUN_CASES = {sku: cases for sku, _l, _w, cases, _n in COPACK_SKU_PRODUCTION_CONFIG}

# Booked runs as of 2025-11-01; the 2026-02-07 cluster lands after those SKUs stock out.
# (run_id, sku, line_id, scheduled_week, status); the weeks are A5.43's, the quantities each size's minimum run
COPACK_PRODUCTION_SCHEDULE = [
    ('RUN-001', 'CHP-AS-002', 'LINE-A', '2025-11-15', 'booked'),
    ('RUN-002', 'CHP-AS-008', 'LINE-A', '2025-11-22', 'booked'),
    ('RUN-003', 'CHP-DG-001', 'LINE-B', '2025-11-29', 'booked'),
    ('RUN-004', 'CHP-DG-005', 'LINE-B', '2025-12-06', 'booked'),
    ('RUN-005', 'CHP-DG-008', 'LINE-B', '2025-12-13', 'booked'),
    ('RUN-006', 'CHP-PS-001', 'LINE-B', '2025-12-20', 'booked'),
    ('RUN-007', 'CHP-PS-005', 'LINE-B', '2025-12-27', 'booked'),
    ('RUN-008', 'CHP-PS-007', 'LINE-B', '2026-01-03', 'booked'),
    ('RUN-009', 'CHP-PS-010', 'LINE-B', '2025-11-15', 'booked'),
    ('RUN-010', 'CHP-SC-003', 'LINE-A', '2025-11-22', 'booked'),
    ('RUN-011', 'CHP-SC-006', 'LINE-B', '2025-11-29', 'booked'),
    ('RUN-012', 'CHP-SC-009', 'LINE-B', '2025-12-06', 'booked'),
    # Late runs — next co-packer slot lands after these SKUs stock out:
    ('RUN-013', 'CHP-AS-001', 'LINE-A', '2026-02-07', 'booked'),
    ('RUN-014', 'CHP-SC-001', 'LINE-A', '2026-02-07', 'booked'),
    ('RUN-015', 'CHP-PS-004', 'LINE-B', '2026-02-07', 'booked'),
    ('RUN-016', 'CHP-DG-007', 'LINE-B', '2026-02-07', 'booked'),
]
# U9 R1 step 3c: a booked run makes every live size of its recipe (A5.29's run floor counts a recipe's sizes
# together), one row a size at that size's minimum run; the runs of retired recipes go. The weeks, lines and the late
# cluster are the schedule's own story (the hero's run lands after it stocks out, Line A's conflict week).
COPACK_PRODUCTION_SCHEDULE = [
    (f"RUN-{n:03d}", sku, line, week, _MIN_RUN_CASES[sku], status)
    for n, (sku, line, week, status) in enumerate(
        ((sku, line, week, status) for _r, base, line, week, status in COPACK_PRODUCTION_SCHEDULE
         for sku in SIZES_OF_BASE.get(base, []) if week < str(DISCONTINUED.get(sku, date.max))), start=1)]

# U9 R1 step 3c: on-hand stock is weeks of cover times the size's own demand, so every live size has a row.
# seed_copack derives the cases at generation time from the generated orders (the 13 weeks to the as-of date), as
# seed_costing does for anything demand-dependent. Each recipe keeps its pre-U9 cover (the forecast's story of which
# products stock out, and when), shared by its sizes, which run together; None is a healthy SKU, which holds
# HEALTHY_COVER_WEEKS, past the forecast's 13-week horizon and A5.29's longest lead.
COPACK_STOCK_AS_OF = date(2025, 11, 1)
HEALTHY_COVER_WEEKS = 16
_COVER_WEEKS_BY_BASE = {
    "CHP-AS-001": 5,
    "CHP-AS-002": None,
    "CHP-AS-003": 11,
    "CHP-AS-004": 7,
    "CHP-AS-005": 12,
    "CHP-AS-006": 10,
    "CHP-SC-001": 8,
    "CHP-SC-002": 10,
    "CHP-SC-005": 9,
    "CHP-SC-006": None,
    "CHP-DG-001": None,
    "CHP-DG-002": 10,
    "CHP-DG-004": 12,
    "CHP-PS-002": 10,
    "CHP-PS-004": 6,
    "CHP-PS-007": None,
    "CHP-PS-009": 8,
    "CHP-SB-001": None,
    "CHP-SB-002": 9,
    "CHP-SB-003": 10,
}
COPACK_COVER_WEEKS = {p["sku"]: (_COVER_WEEKS_BY_BASE.get(p["base_product_id"]) or HEALTHY_COVER_WEEKS)
                      for p in catalogue_on(COPACK_STOCK_AS_OF)}

# -- Store universe (U9 origin-R5): A7.04's door plan, A7.01's ACV, A7.22's geography --
# The doors are group 10's (A704_DOORS, read through the bundle in seed_shared); a store's entry year is the first
# year its banner's plan reaches it. Banner -> (retailer_id, chain_name, retail_format, footprint). Footprint "east"
# is a banner whose registered regions all sit east of the Mississippi (A7.22: Kroger's Midwest and Southeast
# divisions, Whole Foods' Northeast, Mid-Atlantic and Southeast, Regional's Northeast and Mid-Atlantic); "split" is
# Sprouts' Southwest and Southeast, half each; "national" banners take the east share A7.22 leaves them.
STORE_BANNERS = {
    "Walmart": ("RET-WALMART", "Walmart", "supercenter", "national"),
    "Kroger": ("RET-KROGER", "Kroger", "conventional", "east"),
    "WF": ("RET-WHOLEFOODS", "Whole Foods", "natural", "east"),
    "Regional": ("RET-REGIONAL", "Regional Group", "conventional", "east"),
    "Sprouts": ("RET-SPROUTS", "Sprouts", "natural", "split"),
    "Costco": ("RET-COSTCO", "Costco", "club", "national"),
    "independents": (None, "Independent", "independent", "national"),
}
# A7.01's store ACV, $M a year, the banner MEAN (10-K revenue over stores); Walmart's doors are Supercenters, their
# grocery ACV and Sprouts' box read from group 10 in seed_shared. Regional and the independents are A7.31's (owner,
# 2026-12-02).
STORE_ACV_MUSD = {"Kroger": 54.0, "WF": 40.0, "Costco": 300.0}
STORE_ACV_A731 = {"Regional": 25.0, "independents": 8.0}
STORE_ACV_LOG_SD = 0.35      # A7.01: within-banner log-normal spread
# A7.22: doors east of the Mississippi 60% y1 -> 48% y3; y2 the midpoint, as A7.14's y2 is.
EAST_SHARE_ENDS = (0.60, 0.48)
EAST_SHARE = (EAST_SHARE_ENDS[0], sum(EAST_SHARE_ENDS) / 2, EAST_SHARE_ENDS[1])
# A5.38 ended DPI's line after y1 and moved it to KeHE: a DPI-served door's distributor at window end is KeHE.
DOOR_DISTRIBUTOR = {"UNFI": "DIST-UNFI", "KeHE": "DIST-KEHE", "DPI": "DIST-KEHE"}

VOLUME_TIERS = ["high", "medium", "low"]
REGIONS = ["Northeast", "Southeast", "Midwest", "West", "Southwest"]
# MD and DE join the Northeast as Mid-Atlantic states (A7.22 places Regional and Whole Foods there).
STATES_BY_REGION = {
    "Northeast": ["NY", "NJ", "PA", "CT", "MA", "NH", "VT", "ME", "RI", "MD", "DE"],
    "Southeast": ["FL", "GA", "NC", "SC", "VA", "TN", "AL", "MS", "LA"],
    "Midwest": ["IL", "OH", "MI", "IN", "WI", "MN", "IA", "MO", "KS"],
    "West": ["CA", "WA", "OR", "CO", "AZ", "NV", "UT", "HI"],
    "Southwest": ["TX", "NM", "OK", "AR"],
}
WEST_OF_MISSISSIPPI = {"MN", "IA", "MO", "KS"} | set(STATES_BY_REGION["West"]) | set(STATES_BY_REGION["Southwest"])

CARRIERS = ["FedEx", "UPS", "USPS", "LTL Freight", "R+L Carriers"]

DEDUCTION_TYPES = [
    "short_ship", "late_otif", "damaged_unsaleables", "spoilage_shortdated", "receiving_miscount",
    "label_pallet_asn", "pricing_error", "post_audit", "overage", "other",   # A4.05's ten
    "promo_billback", "slotting",                                          # trade, outside its pool
]

DISPUTE_OUTCOMES = ["won", "lost", "partial", "pending"]
EVIDENCE_TYPES = ["BOL", "POD", "invoice", "ASN", "pack_photo", "label_scan", "price_confirmation"]

# ── FROZEN (cinderhaven-data-v2) ────────────────────────────────────
# These economic constants drive cited portfolio figures.
# Editing re-baselines the entire portfolio.
# Additive regens MUST NOT touch this block.

# WHOLESALE_MULT (wholesale as a fraction of MSRP) retired in U9 R2: the price waterfall above reads A3.04's list.

# A11.29's rate card (owner, 2026-12-16: the old per-account table retired; it put trade near 8% of gross where A4.14
# signs 14%). Each account's rate is on its own wholesale dollars by window year, read from group 9: Kroger's
# A11.29 rate, every other account the residual A4.14's total leaves. No rate-card trade on DTC or the marketplace.
_TRADE_CARD_KEY = {"walmart": "Walmart", "kroger": "Kroger", "whole_foods": "WF", "sprouts": "Sprouts",
                   "regional": "Regional", "costco": "Costco", "unfi": "UNFI", "kehe": "KeHE", "dpi": "DPI"}


def trade_rate(key: str, t: int) -> float:
    """An account's rate-card trade as a share of its own wholesale dollars in window year t (0-2, clamped). An account
    off A5.38's mix that year (a line the window still invoices) carries the residual rate, which every account but
    Kroger carries; DTC carries none."""
    if key == "dtc":
        return 0.0
    card = _trade_card(min(max(t, 0), 2))
    return float(card.get(_TRADE_CARD_KEY[key], card["Walmart"]))


_TRADE_CARDS: dict = {}


def _trade_card(t: int) -> dict:
    if t not in _TRADE_CARDS:
        import realism_bundle  # deferred, as in _build_catalogue
        _TRADE_CARDS[t] = realism_bundle.load().constant("group9_ledger", "trade_rate_card")(t)
    return _TRADE_CARDS[t]

# ── Causal fulfillment model (frozen 2026-06-12) ──────────────────
# Per CAUSAL_FULFILLMENT_DESIGN.md (Shawn-approved). Consumed by the
# Phase 3 seeder groups B-E; isolated RNG streams so they cannot
# disturb the SEED=42 / DEFECT_SEED=300 generation paths.

FULFILLMENT_SEED = 400   # the plant's reason for a short line
EVIDENCE_SEED = 500      # evidence assembly, outcome conditioning
PROOF_SEED = 1108        # the one proof of delivery a load has, by its order's name (seed_disputes)
# Rule 11 (owner, 2026-12-25): one stream a mechanism, keyed by the order's name (seed_deductions.order_names) or the account's month
CARRIER_SEED = 1060      # who carries a load
PAYMENT_SEED = 1061      # a payment's format and how clear its remittance is
BILLBACK_SEED = 1062     # the promo billbacks an order carries

# The typed fill targets and Q4 dip are retired (U10): fill fails only where a size is out at the plant
# (generation/seed_plant_stockouts.py, A5.21), and A5.12's fill_failure and A5.11's internal fill are what follows.

# A5.10: a plant stockout's reason at every account, its two codes for a plant that has too little to ship. No row splits
# them by account, and what nothing left the dock for is never a carrier's or a data defect's.
SHORTFALL_REASONS = {"allocation": 30, "production": 20}

# OTIF timing: retailer on-time window (days past the due date). Walmart takes none and Kroger two (A5.15); the other four are an estimate
# with no source (A5.45)
MABD_LATE_DAYS = 0
A515_LATE_WINDOW_DAYS = {"kroger": 2}
A545_LATE_WINDOW_DAYS = {"costco": 2, "whole_foods": 1, "sprouts": 1, "regional": 2}
RETAILER_OTIF_WINDOW_DAYS = {"walmart": MABD_LATE_DAYS} | A515_LATE_WINDOW_DAYS | A545_LATE_WINDOW_DAYS

# Design §2.4 — evidence tier -> dispute outcome distributions
EVIDENCE_OUTCOME_WEIGHTS = {
    "strong":   {"won": 0.45, "partial": 0.35, "lost": 0.10, "pending": 0.10},
    "moderate": {"won": 0.15, "partial": 0.25, "lost": 0.40, "pending": 0.20},
    "weak":     {"won": 0.05, "partial": 0.15, "lost": 0.55, "pending": 0.25},
}
# Partial outcomes recover a uniform fraction of the deduction: A6.20's 40-60%,
# every tier (spec ruling 5(a), owner 2026-11-17; U9)
PARTIAL_RECOVERY_RANGE = {
    "strong":   (0.40, 0.60),
    "moderate": (0.40, 0.60),
    "weak":     (0.40, 0.60),
}
# Design §2.5 — evidence factor thresholds (weakest link sets the tier)
EVIDENCE_DQ_STRONG_MIN = 75       # data quality score at/above -> strong factor
EVIDENCE_DQ_WEAK_MAX = 50         # below -> weak factor
EVIDENCE_FILING_STRONG_DAYS = 30  # filed within -> strong factor
EVIDENCE_FILING_MODERATE_DAYS = 60

# Design §3.3 + decision #3 — intentional unclassified remittance residual.
# The canonical figure states the ACHIEVED classification rate, not this target.
REMITTANCE_RESIDUAL_TARGET = 0.02
REMITTANCE_SEED = 600   # Group E: isolated stream for residual fraction draws

# A6.22: P(deduction | trigger event) before the solve, by trigger, and how far a solved one may sit from it (plan U11).
# generation/deduction_solve.py reads both. No vendored constant carries them, so they are typed here, once. The assessment
# constants around them retire when U11's assessment reads the solve.
A622_START = {"short_line": 0.65, "late_shipment": 0.95, "asn_error": 0.50, "label_fault": 0.40, "price_mismatch": 0.90,
              "unsaleable_at_receipt": 0.80, "miscount": 0.70}
A622_BOUND = -0.15                      # the lowest move, and as far up: the row prints "+/-0.15", read by the gate as signed

# Group 6's rows for the injection frame (plan U11): what becomes of an error once it is planted. generation/
# seed_error_injection.py reads them; no vendored constant carries any of them.
A607_NEVER_DETECTED = (30, 20)           # % of errors nobody ever finds: by count, by dollars
A609_RESOLUTION = {"corrected": 25, "corrected_after_consequence": 45, "undetected": 30}    # % of errors
A610_LAG_DAYS = {"uom_keying": 3, "short_ship": 10, "pricing": 30, "asn_label": 45, "duplicate_deduction": 90,
                 "item_setup": 120, "post_audit": 365}      # median days from an error to the day it is found
# A6.10 says log-normal and registers no spread. A6.01's is the one registered spread of how long an error lasts: a median
# of 90 days with 20% past a year.
A601_PERSISTENCE = (90, 20)              # median days; % still uncorrected after 12 months
A612_CAUGHT = {"pricing_at_order": 0.05, "pricing_at_invoice": 0.30, "asn_pre_ship": 0.02, "item_setup_pre_launch": 0.10,
               "short_ship_at_allocation": 0.40, "uom_at_acknowledgment": 0.02, "duplicate_deduction": 0.15}
A617_RECURS_WITHIN_DAYS = 90             # and DEFECT_RECURRENCE_RATE is its share
A619_KEYED_QUANTITY = {"digit": 55, "double": 25, "adjacent": 20}       # x10, x2, +/-1
A619_FACTOR = {"digit": 10, "double": 2}
A619_KEYED_PRICE = {"decimal_shift": 30, "tier_confusion": 70}
A630_DETECTED_BY = {"self": 35, "retailer": 45, "distributor": 8, "consumer": 5, "auditor_or_broker": 5, "carrier": 2}
INJECTION_SEED = 1100                    # every error's own stream: this seed, its stream's name and its own key
A601_LAUNCH_DEFECTS = 25                 # A6.01: % of new SKU x partner setups that go live with a wrong or missing attribute
A622_LIFT = 1.4                          # A6.22: on every starting value, at the retailers that deduct by machine
A622_LIFTED = ("RET-WALMART", "RET-KROGER")
ASSESSMENT_SEED = 1105                   # each event's own stream: this seed, what it is, the shipment and, for a line, the size
SETUP_CHARGE_SEED = 1103                 # each shipped line's own stream: this seed, the shipment and the size
A214_MIX = {"dimensions": 12, "case_pack": 5, "net_content": 4, "hierarchy_level": 8, "check_digit": 2}   # A2.14: %, overlapping
ITEM_SETUP_SEED = 1101                   # each setup's own stream: this seed, the account, the size and its first day
A625_SEAM_LOSS = {"copacker_lot_data": 2}    # % of the records crossing a seam that arrive damaged; seed_corruption_pass reads it
CORRUPTION_SEED = 1102                   # each record's own stream: this seed, the seam and the record's key

# Design §2.5 / §3.2 (Group D) — causal evidence assembly, dispute
# selection, and tier-conditioned outcomes, both wholesale channels.
# generation/seed_disputes.py (plan U13). Evidence tier = weakest link across the factors: POD, ASN, pack
# verification, product data quality (the order's largest line) and filing timeliness for a retailer; POD, data
# quality and timeliness for a distributor, which carries no ASN or pack record. Who is disputed is the clerk's
# capacity filed largest-dollar-first, never a propensity.
RET_POD_STATE_P = {            # (clean, partial, missing) by carrier class
    "parcel": (0.92, 0.05, 0.03),
    "ltl": (0.80, 0.12, 0.08),  # LTL paperwork is messier
}
PACK_VERIFICATION_TIER = {     # §2.5 row 3; weight_check reads as
    "scan_verified": "strong",  # instrument-verified (flagged in the
    "weight_check": "strong",   # Group D verification doc §1)
    "manual_count": "moderate",
}
LABOR_HOURS_BY_TIER = {        # shape only: each year's mean is A4.12's hours a dispute
    "strong": (0.25, 2.5),
    "moderate": (0.5, 3.5),
    "weak": (1.0, 5.0),
}
DISPUTE_METHOD_PHONE_P = 0.08  # else the retailer's dispute_method
DISPUTE_CLOSE_DAYS = (55, 70)  # A4.12: days to resolve one, read as a log-normal's p10-p90
# Days from a deduction to its evidence being ready to file: shares of three 30-day buckets (A4.10)
FILING_DELAY_P = (0.78, 0.16, 0.06)
FILING_DELAY_BUCKET_DAYS = 30
# A4.10: days from the deduction date an account takes a dispute. No row registers Costco's or DPI's.
DISPUTE_WINDOW_DAYS = {"RET-KROGER": 180, "DIST-KEHE": 180, "DIST-UNFI": 365, "RET-WALMART": 60,
                       "RET-WHOLEFOODS": 60, "RET-SPROUTS": 90, "RET-REGIONAL": 120}
Q4_FILING_MONTHS = (11, 12)    # A4.11: the months the clerk's filing is cut, at Q4_FILING_BACKLOG_MULT
FILING_BACKLOG_CLEARS = 3      # A4.11: the backlog clears by the end of March

# -- The character (plan U13, spec origin-R9): constants only. What capacity, recovery and the lifecycle produce --
# -- is never set here (A4.06, A4.09, A1.10). --
ANNUAL_GROWTH_RATE = (0.30, 0.25, 0.15)   # A1.02, by window year
Q4_FILING_BACKLOG_MULT = 0.3              # A4.11: November-December filing, of the other months' rate
DEFECT_RECURRENCE_RATE = 0.45             # A6.17: detected defects not fixed at source that recur within 90 days
ERROR_RATE_GROWTH_VS_REVENUE = 1.0        # A1.11's floor, to exceed; the value is what U11's ceiling search records
NEW_RETAILERS_PER_YEAR = 1                # A1.10


def _late_filing_share(window_days: int) -> float:
    """The share of filings ready only after `window_days`, off the filing delay alone (A4.10: derived, per account)."""
    late = 0.0
    for i, p in enumerate(FILING_DELAY_P):
        first, last = i * FILING_DELAY_BUCKET_DAYS + 1, (i + 1) * FILING_DELAY_BUCKET_DAYS
        late += p * max(0, last - max(window_days, first - 1)) / FILING_DELAY_BUCKET_DAYS
    return late


DISPUTE_LATE_FILING_SHARE = {a: _late_filing_share(d) for a, d in DISPUTE_WINDOW_DAYS.items()}
# ── END FROZEN BLOCK ───────────────────────────────────────────────

# ── SCENARIO SUPPORT ──────────────────────────────────────────────
# "baseline" = canonical v2, read by all portfolio pieces.
# "distressed" = v1-style operational mess, consumed ONLY by
# trade-spend-diagnostic. Controlled by env var; default is baseline.
SCENARIO = os.environ.get("CINDERHAVEN_SCENARIO", "baseline")

DISTRESSED_DEDUCTION_TYPES = DEDUCTION_TYPES + ["vague"]

VAGUE_TEMPLATES = [
    "Code {code}: {label}",
    "Promo allowance",
    "Marketing chargeback",
    "Audit adjustment",
    "Misc deduction — see invoice",
    "Cash discount take-down",
    "Slotting reconciliation",
    "Trade spend true-up",
    "Allowance reconciliation",
    "Compliance fee",
]
# ── END SCENARIO SUPPORT ─────────────────────────────────────────

# ── QUADRANT ARCHETYPE ASSIGNMENTS ──────────────────────────────
# Drives distribution breadth (ACV%) and velocity (SPPD) variance
# for the Spin Rate quadrant chart. NOT frozen — can be adjusted
# without re-baselining portfolio financials.

# U9 R1 step 3c: A2.09's shares on the sellable catalogue, integers by its largest-remainder rule (group 10's one
# definition). The at-risk and fading SKUs are the pinned trial's decliners, the sizes group 11 draws and declines;
# the other five archetypes are drawn among the rest on their own stream. Group 11 names hidden gems "gem".
ARCHETYPE_SEED = 360
_ARCHETYPE_NAME = {"star": "star", "gem": "hidden_gem", "moderate": "moderate", "question": "question",
                   "at_risk": "at_risk", "fading": "fading", "wide_dead": "wide_dead"}


def _trial_sizes():
    """The sizes whose place the pinned trial fixes (ruled 2026-12-20): those A11.26 prunes, and 2022's launches with
    the accounts that carry each at window start."""
    import realism_bundle  # deferred, as in _build_catalogue
    trial = realism_bundle.load().trial()
    start = trial["window_start"]
    name = {i: ALL_SKUS[k]["sku"] for i, _r, _m, k in start["skus"]}      # ALL_SKUS is in slot order
    pruned = {name[x["id"]] for x in trial["exits"] if x["source"] == "A11.26 pruning" and x["id"] in name}
    mature = {i for i, _r, _m, _k in start["skus"] if i < FIRST_LAUNCH_ID}
    launched = {name[i]: [a for a, ids in start["carried"].items() if i in ids] for i in name if i not in mature}
    return pruned, launched


PRUNED_SIZES, LAUNCHED_2022 = _trial_sizes()


def _trial_pace():
    """({size: its pace over the live median at window start, before any decline}, {size: the share it loses a year}) for the
    nine sizes whose pace the pinned trial fixes: those A11.26 prunes and 2022's launches (ruled 2026-12-20). The trial's first
    reading already holds a quarter of A2.09's decline, taken out here."""
    import realism_bundle  # deferred, as in _build_catalogue
    b = realism_bundle.load()
    trial = b.trial()
    rates = b.constant("group11_compliance", "DECLINE")
    decliners = {i: rates[kind] for i, kind in trial["decliners"]}
    name = {i: ALL_SKUS[k]["sku"] for i, _r, _m, k in trial["window_start"]["skus"]}
    pace, lost = {}, {}
    for i, readings in trial["pace"]:
        if i not in name:
            continue                    # a window launch: not on sale at window start
        quarter, ratio = readings[0]
        assert quarter == 0, f"{name[i]}: its first reading is quarter {quarter}'s"
        lost[name[i]] = decliners.get(i, 0.0)
        pace[name[i]] = ratio / (1 - lost[name[i]]) ** (1 / QUARTERS_PER_YEAR)
    assert set(pace) == PRUNED_SIZES | set(LAUNCHED_2022), "the trial's pace covers other sizes than it places"
    return pace, lost


TRIAL_PACE, TRIAL_DECLINE = _trial_pace()


def _archetypes():
    import realism_bundle  # deferred, as in _build_catalogue
    b = realism_bundle.load()
    counts = b.largest_remainder(b.constant("group11_compliance", "A209"), len(ALL_SKUS))
    trial = b.trial()
    slot = {i: k for i, _r, _m, k in trial["window_start"]["skus"]}
    out = {ALL_SKUS[slot[i]]["sku"]: kind for i, kind in trial["decliners"]}   # ALL_SKUS is in slot order
    for kind in ("at_risk", "fading"):
        if sum(1 for v in out.values() if v == kind) != counts[kind]:
            raise ValueError(f"the pinned trial's {kind} decliners do not match A2.09's count {counts[kind]}")
    rest = [p["sku"] for p in ALL_SKUS if p["sku"] not in out]
    init_rng(ARCHETYPE_SEED).shuffle(rest)
    # A pruned size sold too little to keep and no launch account carried it: narrow and slow. A 2022 launch still on sale
    # is neither slow nor hidden, so it takes a star or a moderate place.
    first = {"question": PRUNED_SIZES, "moderate": LAUNCHED_2022}
    barred = {"star": PRUNED_SIZES, "gem": PRUNED_SIZES | set(LAUNCHED_2022), "moderate": PRUNED_SIZES}
    for kind in ("star", "gem", "moderate", "question", "wide_dead"):
        order = sorted((s for s in rest if s not in barred.get(kind, ())), key=lambda s: s not in first.get(kind, ()))
        for sku in order[:counts[kind]]:
            out[sku] = kind
            if kind == "star":
                stars = order[:counts[kind]]
        rest = [s for s in rest if s not in out]
    # A 2022 launch that outsells the median is a star and one below it moderate (ruled 2026-12-20): each trades labels with
    # the last-drawn star, so no other size's label moves.
    for sku in sorted(LAUNCHED_2022):
        if TRIAL_PACE[sku] > 1 and out[sku] != "star":
            last = next(s for s in reversed(stars) if s not in LAUNCHED_2022 and out[s] == "star")
            out[sku], out[last] = "star", out[sku]
    return {sku: _ARCHETYPE_NAME[kind] for sku, kind in out.items()}


SKU_ARCHETYPES = _archetypes()

# Each archetype's carry share: the midpoint door-share weight that picks sizes for every banner's assortment and each
# independent's (owner, 2026-12-16: breadth and velocity are separate facts about a size, so breadth has its own
# figure; the ranges it was the midpoint of were never read). A7.35, Tier B, estimated, no source.
ARCHETYPE_DISTRIBUTION = {
    "star":       0.575,
    "hidden_gem": 0.10,
    "wide_dead":  0.475,
    "question":   0.12,
    "at_risk":    0.325,
    "fading":     0.325,
    "moderate":   0.275,
}

# The archetypes slowest to fastest: the order A10.16's catalogue draws are handed out in (seed_scan_data). Only the
# order is read; A10.16's sigma sets the spread (owner, 2026-12-16: the old velocity ranges retired for this list).
ARCHETYPE_VELOCITY_ORDER = ["wide_dead", "question", "moderate", "at_risk", "fading", "star", "hidden_gem"]
# ── END QUADRANT ARCHETYPES ─────────────────────────────────────

# U9 origin-R5: A7.26's authorizations are chain-level counts (A7.26; A5.33's slotting reads them so), so each banner
# carries ONE assortment: a nested set, y1 inside y2 inside y3, of A7.26's per-door counts, drawn once on its own
# stream from the sellable sizes, weighted by the archetype's authorization midpoint (ARCHETYPE_DISTRIBUTION). Costco's
# is its accepted club packs. The distributor-served independents draw per door, in seed_shared, from the same
# weights. Counts are read from group 10 (AUTH_ALL); assortment order is the order sizes were drawn.
# The pinned trial holds the draw where it places or ends a size (ruled 2026-12-20): no launch account (A10.18) carries a
# size A11.26 prunes, and a 2022 launch is first on the lists the trial has it on and on no other chain's.
ASSORTMENT_SEED = 380


def _banner_assortments():
    import realism_bundle  # deferred, as in _build_catalogue
    auth = realism_bundle.load().constant("group10_floors", "AUTH_ALL")
    launch_accounts = realism_bundle.load().constant("group10_floors", "LAUNCH_ACCOUNTS")
    rng = init_rng(ASSORTMENT_SEED)
    weight = {p["sku"]: ARCHETYPE_DISTRIBUTION[SKU_ARCHETYPES[p["sku"]]] for p in ALL_SKUS}
    out = {}
    for b, (rid, _c, _f, _fp) in STORE_BANNERS.items():
        if rid is None:
            continue
        k = max(auth[b])
        if b == "Costco":
            out[b] = [p["sku"] for p in CLUB_SKUS][:k]
            continue
        drawn = sorted(s for s, at in LAUNCHED_2022.items() if b in at)
        pool = sorted(set(weight) - set(LAUNCHED_2022) - (PRUNED_SIZES if b in launch_accounts else set()))
        for _ in range(k - len(drawn)):
            pick = rng.choices(pool, weights=[weight[s] for s in pool])[0]
            pool.remove(pick)
            drawn.append(pick)
        out[b] = drawn
    return auth, out


ASSORTMENT_COUNTS, BANNER_ASSORTMENT = _banner_assortments()
RETAILER_BANNER = {rid: b for b, (rid, _c, _f, _fp) in STORE_BANNERS.items() if rid}

# U9 R1 step 3c, restated in R5: delist-risk and borderline at A2.09's per-retailer counts (3-4 and 1-2 a retailer,
# "as today"), drawn on their own stream from the retailer's own assortment (a SKU a retailer does not carry cannot
# be at risk there); a retailer's two lists are disjoint, and the voids avoid them (VOID_CURATED_SKUS). COSTCO
# carries A7.26's 2 club packs, so it cannot hold A2.09's count: one each, on its two packs (session call 2026-12-09, a
# finding for review: A2.09's per-retailer count against A7.26's club assortment).
RISK_SEED = 370
DELIST_RISK_COUNT = {"RET-WALMART": 4, "RET-COSTCO": 1, "RET-WHOLEFOODS": 4, "RET-SPROUTS": 3, "RET-KROGER": 4,
                     "RET-REGIONAL": 3}
BORDERLINE_COUNT = {r: (1 if r == "RET-COSTCO" else 2) for r in DELIST_RISK_COUNT}


def _risk_lists():
    rng = init_rng(RISK_SEED)
    delist, border = {}, {}
    for r, n in DELIST_RISK_COUNT.items():
        # the nine sizes on the trial's own pace carry no other story (ruled 2026-12-20)
        pool = sorted(s for s in BANNER_ASSORTMENT[RETAILER_BANNER[r]] if s not in TRIAL_PACE)
        picked = rng.sample(pool, n + BORDERLINE_COUNT[r])
        delist[r], border[r] = picked[:n], picked[n:]
    return delist, border


DELIST_RISK_SKUS, BORDERLINE_SKUS = _risk_lists()

# SKUs whose velocity other tools curate, by retailer; the void seeder never voids or darkens them there.
VOID_CURATED_SKUS = {r: set(DELIST_RISK_SKUS[r]) | set(BORDERLINE_SKUS[r]) for r in DELIST_RISK_SKUS}

# ── DTC COST LAYERS (isolated RNG stream, seed=700) ──────────────
# Shipping/fulfillment, packaging-aware returns, platform fees.
# Isolated from SEED=42 order generation so existing order data is
# unchanged. Only DTC cost columns are affected.
#: Businesses that buy from the own site: invented names, each the customer's reserved domain, `<shop>.example`. The only
#: shop names an own-site address may carry (tests/name_scan.py).
DTC_SHOPS = ("lantern-lane-gifts", "copper-finch-pantry", "birchwater-general", "two-bells-mercantile", "old-ferry-larder",
             "marigold-porch", "stonebridge-baskets", "juniper-row-provisions")

# SKU packaging type — drives return/damage rates in seed_dtc.py
SKU_PACKAGING = {
    # Artisan Sauces: all glass bottles/jars
    "CHP-AS-001": "glass", "CHP-AS-002": "glass", "CHP-AS-003": "glass",
    "CHP-AS-004": "glass", "CHP-AS-005": "glass", "CHP-AS-006": "glass",
    "CHP-AS-007": "glass", "CHP-AS-008": "glass", "CHP-AS-009": "glass",
    "CHP-AS-010": "glass",
    # Pantry Staples: glass for liquids/jars, non-glass for dry spices
    "CHP-PS-001": "glass",      # Stone Ground Mustard (jar)
    "CHP-PS-002": "glass",      # Wildflower Honey (jar)
    "CHP-PS-003": "glass",      # Apple Cider Vinegar (bottle)
    "CHP-PS-004": "glass",      # Extra Virgin Olive Oil (bottle)
    "CHP-PS-005": "non_glass",  # Sea Salt Blend (canister)
    "CHP-PS-006": "non_glass",  # Cracked Black Pepper (grinder)
    "CHP-PS-007": "non_glass",  # Smoked Paprika (tin)
    "CHP-PS-008": "non_glass",  # Italian Seasoning Blend (pouch)
    "CHP-PS-009": "glass",      # Maple Syrup Grade A (bottle)
    "CHP-PS-010": "glass",      # Raw Agave Nectar (bottle)
    # Specialty Condiments: mostly glass jars, a few plastic tubs
    "CHP-SC-001": "glass",      # Bourbon Bacon Jam (jar)
    "CHP-SC-002": "glass",      # Caramelized Onion Spread (jar)
    "CHP-SC-003": "glass",      # Pickled Jalapeño Relish (jar)
    "CHP-SC-004": "glass",      # Sun-Dried Tomato Tapenade (jar)
    "CHP-SC-005": "non_glass",  # Roasted Red Pepper Hummus (tub)
    "CHP-SC-006": "non_glass",  # Artichoke Spinach Dip (tub)
    "CHP-SC-007": "glass",      # Everything Bagel Spread (jar)
    "CHP-SC-008": "non_glass",  # Herb Compound Butter (tub)
    "CHP-SC-009": "glass",      # Raspberry Chipotle Glaze (bottle)
    "CHP-SC-010": "glass",      # Lemon Curd (jar)
    # Dried Goods: all pouches/bags
    "CHP-DG-001": "non_glass", "CHP-DG-002": "non_glass",
    "CHP-DG-003": "non_glass", "CHP-DG-004": "non_glass",
    "CHP-DG-005": "non_glass", "CHP-DG-006": "non_glass",
    "CHP-DG-007": "non_glass", "CHP-DG-008": "non_glass",
    "CHP-DG-009": "non_glass", "CHP-DG-010": "non_glass",
    # Snack Bites: all bags/pouches
    "CHP-SB-001": "non_glass", "CHP-SB-002": "non_glass",
    "CHP-SB-003": "non_glass", "CHP-SB-004": "non_glass",
    "CHP-SB-005": "non_glass", "CHP-SB-006": "non_glass",
    "CHP-SB-007": "non_glass", "CHP-SB-008": "non_glass",
    "CHP-SB-009": "non_glass", "CHP-SB-010": "non_glass",
}
# A recipe's attribute: every size of the base carries it (R1 step 3c: the re-key is the derivation)
SKU_PACKAGING = _rekey_attr(SKU_PACKAGING)
SKU_PACKAGING |= {p["sku"]: SKU_PACKAGING[p["like"]] for p in LAUNCH_SKUS}   # a launch comes in its line's own pack

# ── END DTC COST LAYERS ──────────────────────────────────────────




# ── DEFECT PROFILE (isolated RNG stream, seed=300) ────────────────
# Changes here CANNOT cascade into trade/deduction/chargeback-count
# generation because the defect_rng is a separate stream.
DEFECT_SEED = 300
SCAN_SEED = 940        # U9 R1 step 3d: scan data's own stream (was 400, FULFILLMENT_SEED's)
OUTAGE_SEED = 941      # U10: A7.14's outage episodes, keyed by door-SKU (principle 11; was SCAN_SEED's, so a shelf-list change re-dealt them)
# U9 R1 step 3d: seed_shared's mechanisms, one stream each (was one rng, SEED, for all of them)
SHARED_STREAMS = {"product_master": SEED, "sku_costs": 901, "stores": 903,
                  "retailer_rules": 904, "retailer_requirements": 905, "deduction_codes": 906, "edi_requirements": 907,
                  "distribution_log": 908, "price_history": 909}
CHECK_DIGIT_SEED = 350    # U9 R1 step 3: the check-digit plant's own stream, so the count moves nothing else

# U11 slice 6a: Cinderhaven's own product file (A2.14), wrong in the fifth of sizes the owner ruled on 2026-12-23. Wrong case
# pack and net content are owed: no row says how wrong they are (A214_OWED, DECISIONS 2026-12-23).
OWN_FILE_SEED = 351       # which sizes are wrong and in which classes: drawn without a look at setups, sales or age
WORST_KEPT_SEED = 352     # each size's place among equal scores: drawn, so a tie favors no size and no outcome
A616_CARRY = (20, 60)     # A6.16: the worst-kept 20% of sizes carry 60% of the item-setup errors
#: The classes the file carries, by the fields each leaves empty. A wrong check digit empties none: gtin14 is there and fails.
OWN_FILE_FIELDS = {"dimensions": ("case_length_in", "case_width_in", "case_height_in"), "hierarchy_level": ("gtin14",),
                   "check_digit": ()}
A214_OWED = ("case_pack", "net_content")
POINTS = 100


def _gtin14_check_digit(digits_13: str) -> str:
    """Compute GS1 check digit for a 13-digit GTIN-14 prefix."""
    total = 0
    for i, d in enumerate(digits_13):
        weight = 3 if i % 2 == 0 else 1
        total += int(d) * weight
    return str((10 - total % 10) % 10)


def own_file_defects(rng, skus: list[str]) -> dict[str, tuple[str, ...]]:
    """{size: the classes it is wrong in}, for the sizes wrong in Cinderhaven's own file. Exact counts, not chances: A6.16's
    20% of sizes, which is A2.14's low end, and each planted class at its own A2.14 share. Every deal in which each of those
    sizes carries at least one class is equally likely. A size with no GTIN has no check digit to be wrong."""
    everyone = len(skus)
    wrong = sorted(rng.sample(skus, round(A616_CARRY[0] * everyone / POINTS)))
    counts = {k: round(A214_MIX[k] * everyone / POINTS) for k in OWN_FILE_FIELDS}
    while True:
        dealt = {k: set(rng.sample(wrong, n)) for k, n in counts.items()}
        if set().union(*dealt.values()) == set(wrong) and not dealt["hierarchy_level"] & dealt["check_digit"]:
            return {s: tuple(k for k in counts if s in dealt[k]) for s in wrong}


def compute_defect_profile(seed: int = DEFECT_SEED) -> dict:
    """Deterministic defect profile for every catalogue SKU: product_master, its history and truth.defect_ledger are all
    written from it, and disputes and setup errors read its score.

    Returns {sku: {gtin14, upc, gtin_valid, classes, missing_fields, quality_score}}; `classes` are A2.14's.
    Same seed → same result everywhere.
    """
    rng, digits = init_rng(seed), init_rng(CHECK_DIGIT_SEED)
    wrong = own_file_defects(init_rng(OWN_FILE_SEED), [p["sku"] for p in ALL_PRODUCTS])
    profile = {}
    for i, p in enumerate(ALL_PRODUCTS):
        sku = p["sku"]
        classes = wrong.get(sku, ())

        # Valid GTIN-14: indicator "0" + GS1 demonstration company prefix "0614141"
        # (owner, 2026-12-05) + 5-digit item ref + check
        prefix_13 = f"00614141{i:05d}"
        check, penalty = _gtin14_check_digit(prefix_13), 0
        if "check_digit" in classes:
            check, penalty = str((int(check) + digits.randint(1, 9)) % 10), digits.randint(20, 35)
        gtin14 = prefix_13 + check
        missing = {f for k in classes for f in OWN_FILE_FIELDS[k]}
        # 82, less one draw of 6 to 12 for each class that leaves a field empty, less a wrong check digit's own penalty
        score = 82 - penalty - sum(bool(OWN_FILE_FIELDS[k]) for k in classes) * rng.randint(6, 12) + rng.randint(-3, 5)
        profile[sku] = {
            "gtin14": None if "gtin14" in missing else gtin14,
            "upc": gtin14[1:],                          # UPC-13 = GTIN-14 without indicator digit
            "gtin_valid": "check_digit" not in classes,
            "classes": classes,
            "missing_fields": {f: f in missing for fields in OWN_FILE_FIELDS.values() for f in fields},
            "quality_score": max(40, min(95, score)),
        }
    return profile


def worst_kept() -> frozenset[str]:
    """A6.16's 20% of sizes: the ones the product file's own score ranks last (owner, 2026-12-23). Equal scores are placed by a
    draw of each size's own, never by name, line, age or sales. A clean file's score can fall as low as a lightly wrong one's,
    so these are the lowest scores, not always the wrong files."""
    score = {s: d["quality_score"] for s, d in compute_defect_profile().items()}
    place = {s: keyed_rng(WORST_KEPT_SEED, s).random() for s in score}
    return frozenset(sorted(score, key=lambda s: (score[s], place[s]))[:round(A616_CARRY[0] * len(score) / POINTS)])
# ── END DEFECT PROFILE ────────────────────────────────────────────


# ── COVERAGE KEYS (plan U5) ───────────────────────────────────────
# Every module-level constant in generation/seed_*.py whose typed value holds a
# number (the spec gate's typed-constant reading, DECISIONS#option-c) is listed
# here in exactly one form, and scripts/check_anchor_coverage.py holds the table
# to the vendored registry before seed_all.py drops anything:
#   {"key": "<row>"}                 its row prints every typed value (keyed; the
#                                    seeder-prints arm checks it)
#   {"exempt": "<reason>"}           not a figure: a random seed, a chunk size
#   {"owed": "<unit>", "why": "..."} a value no row prints yet, or one no row
#                                    governs, that the named unit replaces or
#                                    retires; with "row", the row that governs it,
#                                    and the entry fails once that row prints it
#                                    (paid: remove the note)
# A keyed entry may carry "periods": [(ISO start, value), ...] for a row dated
# inside the window, and "start": the start value its row registers; the seeder
# reads it through value_in_effect(). None does today.
# The gate reads this table from source; nothing here reads a file.
COVERAGE_KEYS = {
    # ---- not figures ----
    "seed_all.GUARD_TRIP_EXIT": {"exempt": "a process exit code"},
    "seed_config.SEED": {"exempt": "a random seed"},
    "seed_config.FULFILLMENT_SEED": {"exempt": "a random seed"},
    "seed_config.EVIDENCE_SEED": {"exempt": "a random seed"},
    "seed_config.PROOF_SEED": {"exempt": "a random seed"},
    "seed_config.CARRIER_SEED": {"exempt": "a random seed"},
    "seed_config.PAYMENT_SEED": {"exempt": "a random seed"},
    "seed_config.BILLBACK_SEED": {"exempt": "a random seed"},
    "seed_config.REMITTANCE_SEED": {"exempt": "a random seed"},
    "seed_config.DEFECT_SEED": {"exempt": "a random seed"},
    "seed_config.CHECK_DIGIT_SEED": {"exempt": "a random seed"},
    "seed_config.SCAN_SEED": {"exempt": "a random seed"},
    "seed_config.OUTAGE_SEED": {"exempt": "a random seed"},
    "seed_config.FIRST_LAUNCH_ID": {"exempt": "group 11's id scheme: where launch ids start, no quantity"},
    "seed_config.SHARED_STREAMS": {"exempt": "random seeds, one per seed_shared mechanism"},
    "seed_config.RUN_SEED_STRIDE": {"exempt": "the run seed's stream offset (plan U2)"},
    "seed_costing.INVOICE_CAUSE_SEED": {"exempt": "a random seed"},
    "seed_costing.LOT_STORE_SEED": {"exempt": "a random seed"},
    "seed_costing.USD_PER_M": {"exempt": "a unit: dollars in the ledger's $M"},
    "seed_void_patterns.VOID_SEED": {"exempt": "a random seed"},
    "seed_void_patterns.ADDRESS_SEED": {"exempt": "a random seed"},
    "seed_void_patterns.NEVER_SCATTER_SEED": {"exempt": "a random seed"},
    "seed_distributor.COPY_CHUNK_SIZE": {"exempt": "a COPY chunk size"},
    "seed_retailer.COPY_CHUNK_SIZE": {"exempt": "a COPY chunk size"},
    "seed_marketplace.AMAZON_SEED": {"exempt": "a random seed"},
    "seed_disputes.CENT_PLACES": {"exempt": "decimal places in a dollar"},
    "seed_disputes.P90": {"key": "A10.17"},
    "seed_marketplace.REACH": {"exempt": "a search depth: orders one closing step may move"},
    "seed_orders.ORDER_SEED": {"exempt": "a random seed, one stream an account"},
    "seed_deductions.DEDUCTION_SEED": {"exempt": "a random seed"},
    "seed_deductions.DISTRIBUTOR_SEED": {"exempt": "a random seed"},
    "seed_deductions.CODE_SEED": {"exempt": "a random seed"},
    "seed_deductions.WAIT_BYTES": {"exempt": "how long a hash is"},
    "seed_deduction_types.TYPE_CHANGE_SEED": {"exempt": "a random seed"},
    "seed_deduction_types.A422_BACKUP": {"key": "A4.22"},
    "seed_deduction_types.A1111_LAG_DAYS": {"key": "A11.11"},
    "seed_deduction_types.A1111_FLOOR": {"key": "A11.11"},
    "seed_deductions.SHORTAGE": {"key": "A4.24"},
    "seed_deductions.COMPLIANCE": {"key": "A4.24"},
    "seed_deductions.POST_AUDIT": {"key": "A4.24"},
    "seed_deductions.SPIKE_MONTHS": {"exempt": "the calendar months A7.19 names"},
    "seed_po_revisions.TIMING_SEED": {"exempt": "a random seed"},
    "seed_po_revisions.REVISION_SEED": {"exempt": "a random seed"},
    "seed_po_revisions.LATE_SEED": {"exempt": "a random seed"},
    "seed_po_revisions.REASON_SEED": {"exempt": "a random seed"},
    "seed_po_revisions.QUARTER_MONTHS": {"exempt": "the calendar's months a quarter"},
    "seed_po_revisions.YEAR_QUARTERS": {"exempt": "the calendar's quarters a year"},
    "seed_po_revisions.REDRAWS": {"exempt": "a guard: it stops a run, it shapes nothing"},
    "seed_consequences.REVIEW_SEED": {"exempt": "a random seed"},
    "seed_consequences.REVIEWS_A_YEAR": {"key": "A7.10"},
    "seed_consequences.ROTATION_WEEKS": {"key": "A10.05"},
    "seed_consequences.REVIEW_WEEK": {"key": "A10.05"},
    "seed_consequences.CLUB_BAND_LOW": {"key": "A10.05"},
    "seed_consequences.SPANS": {"exempt": "A10.02's own words for how long, read as periods running; its lines are read from the row"},
    "seed_consequences.YEAR_DAYS": {"exempt": "the calendar's days a year"},
    "seed_consequences.WEEK_DAYS": {"exempt": "the calendar's days a week"},
    "seed_consequences.QUARTER_MONTHS": {"exempt": "the calendar's months a quarter"},
    "seed_consequences.PAST_A_QUARTER": {"exempt": "days that carry a quarter's first day into the next quarter: it finds a date, it shapes nothing"},
    "seed_consequences.FAR": {"exempt": "days ahead no change is ever made: always or never, not a level"},
    "seed_po_revisions.CINDERHAVEN_CUT": {"key": "A5.04"},
    "seed_po_revisions.PUSH_OUT": {"key": "A5.09"},
    "seed_po_revisions.PULL_IN": {"key": "A5.09"},
    "seed_po_revisions.PUSH_SHARE": {"key": "A5.09"},
    "seed_po_revisions.AT_ACKNOWLEDGMENT": {"key": "A5.19"},
    "seed_po_revisions.RETAILER_REASONS": {"key": "A5.10"},
    "seed_po_revisions.CINDERHAVEN_REASONS": {"key": "A5.10"},
    "seed_po_revisions.WHOLE_SHARE": {"key": "A5.08"},
    "seed_orders.TWO_THREE": {"key": "A5.06"},
    "seed_orders.LEAD": {"key": "A5.06"},
    "seed_orders.TRANSIT": {"key": "A5.06"},
    "seed_orders.LINES_LOG_SD": {"key": "A5.37"},
    "seed_orders.CARRY_WEEKS": {"exempt": "a forecast's window past the last scan (ruling 20261220-0030): the weeks the "
                                          "last orders' sales carry on from"},
    "seed_orders.HORIZON_WEEKS": {"exempt": "how far those sales run on, past any order's cover"},
    "seed_orders.SATURDAY": {"exempt": "a weekday's number"},
    "seed_orders.SEARCH_STEPS": {"exempt": "a search depth: halvings to the year's dollars"},
    "seed_small_accounts.SMALL_SEED": {"exempt": "a random seed"},
    "seed_small_accounts.SIZE_SPREAD": {"exempt": "a draw's shape about the registered mean order; the year's dollars "
                                                  "close whatever it draws"},
    "seed_ladder.CENTS": {"exempt": "cents in a dollar"},
    "seed_ladder.PERCENT": {"exempt": "a share's points, as group 9 holds them"},
    "seed_ladder.MILLION": {"exempt": "dollars in group 9's unit"},
    "seed_ladder.NUDGE": {"exempt": "a search bound: how far a closing line may move to land the cent"},

    # ---- keyed ----
    "seed_config.EVIDENCE_OUTCOME_WEIGHTS": {"key": "A4.07"},
    "seed_own_site.OWN_SITE_SEED": {"exempt": "a random seed"},
    "seed_own_site.CODE_SEED": {"exempt": "a random seed"},
    "seed_price_inversion.INVERSION_SEED": {"exempt": "a random seed"},
    "seed_price_inversion.FRIDAY": {"exempt": "a day of the week"},
    "seed_price_inversion.SCRIPT": {"exempt": "scripted for disaster 2, not measured (owner, 2026-12-24; A3.18's rationale)"},
    "seed_case_pack.CASE_PACK_SEED": {"exempt": "a random seed"},
    "seed_lot_errors.LOT_ERROR_SEED": {"exempt": "a random seed"},
    "seed_lot_errors.A604_MISPRINT": {"key": "A6.04"},
    "seed_case_pack.SCRIPT": {"exempt": "scripted for disaster 1, not measured (owner, 2026-12-24, and ruling 20261224-2330)"},
    "seed_case_pack.TRIES": {"exempt": "a search bound: how often a center's order is planned again before the build stops"},
    "seed_case_pack.PACK": {"key": "A3.14"},
    "seed_case_pack.ACCOUNT": {"exempt": "a column's place in a row"},
    "seed_case_pack.ORDER": {"exempt": "a column's place in a row"},
    "seed_case_pack.TYPE": {"exempt": "a column's place in a row"},
    "seed_case_pack.AMOUNT": {"exempt": "a column's place in a row"},
    "seed_case_pack.DAY": {"exempt": "a column's place in a row"},
    "seed_case_pack.DEPTH_PLACES": {"exempt": "rounding places"},
    "seed_case_pack.KROGERS": {"exempt": "places in STEPS"},
    "seed_case_pack.SPROUTS_": {"exempt": "places in STEPS"},
    "seed_own_site.GIFT_AOV": {"key": "A8.02"},
    "seed_own_site.FREE_SHIPPING": {"key": "A3.18"},
    "seed_own_site.WELCOME": {"key": "A8.16"},
    "seed_own_site.WIN_BACK": {"key": "A8.16"},
    "seed_own_site.WIN_BACK_USE": {"key": "A8.16"},
    "seed_own_site.SUBSCRIBE_OFF": {"key": "A8.16"},
    "seed_own_site.CHURN": {"key": "A8.06"},
    "seed_own_site.HALO": {"key": "A8.20"},
    "seed_season.OVERLAY": {"key": "A7.19"},
    "seed_season.OVERLAY_MONTHS": {"exempt": "the calendar months A7.19 names"},
    "seed_season.PEAK": {"exempt": "the calendar months A7.19 names"},
    "seed_season.PERCENT": {"exempt": "points in a whole"},
    "seed_own_site.LIFT": {"key": "A8.17"},
    "seed_own_site.STATE_SEED": {"exempt": "a random seed"},
    "seed_dtc.PAYOUT_SEED": {"exempt": "a random seed"},
    "seed_own_site_after.CARD_SEED": {"exempt": "a random seed"},
    "seed_own_site_after.SURCHARGE_SEED": {"exempt": "a random seed"},
    "seed_own_site_after.DISPUTE_SEED": {"exempt": "a random seed"},
    "seed_own_site_after.REFUND_SEED": {"exempt": "a random seed"},
    "seed_own_site_after.DISPUTE_REASONS": {"key": "A8.04"},
    "seed_own_site_after.CANCEL_SHARE": {"key": "A8.04"},
    "seed_own_site_after.REFUNDED": {"key": "A8.14"},
    "seed_own_site_after.BREAKAGE": {"key": "A8.14"},
    "seed_own_site_after.REFUND_REASONS": {"key": "A8.14"},
    "seed_own_site_after.WON": {"key": "A8.04"},
    "seed_own_site_after.OTHER_CARDS": {"exempt": "a card label only: A8.21 gives Amex and Discover 15 points together, and no figure reads them apart"},
    "seed_own_site_after.REFUND_WAIT": {"key": "A8.14"},
    "seed_own_site_after.WHOLE_ORDER": {"key": "A8.14"},
    "seed_own_site_after.PART_OF_ORDER": {"key": "A8.14"},
    "seed_own_site.BASKET_SPREAD": {"exempt": "how far one basket sits from the next; the year's registered orders, units and dollars close it"},
    "seed_own_site.BOXES": {"exempt": "a subscriber's box size; the year's registered orders, units and dollars close it"},
    "seed_own_site.CHUNKS": {"exempt": "how many of one size go into a basket together; the year's registered orders, units and dollars close it"},
    "seed_own_site.HELD": {"exempt": "units of its own size in a subscriber's box; the year's registered orders, units and dollars close it"},
    "seed_own_site.INTERVAL_DAYS": {"exempt": "a month in days: A8.06's churn is by monthly cycle"},
    "seed_own_site.OLDEST_CYCLE": {"exempt": "how far back a box already running can have started; how many are running is A8.06's"},
    "seed_own_site.FIRST_NUMBER": {"exempt": "an order number"},
    "seed_own_site.LAST_DAY": {"exempt": "a calendar day every month has"},
    "seed_own_site.OPEN_FROM": {"exempt": "an hour of the day"},
    "seed_own_site.OPEN_TO": {"exempt": "an hour of the day"},
    "seed_own_site.LAST_MINUTE": {"exempt": "a minute of the hour"},
    "seed_own_site.ROUNDS_LOW": {"exempt": "rounding arithmetic: which line quantities round a cent low at 15% off"},
    "seed_own_site.ROUNDS_HIGH": {"exempt": "rounding arithmetic: which line quantities round a cent high at 15% off"},
    "seed_price_inversion.SHOPS": {"key": "A11.04"},
    "seed_price_inversion.FIRST_CASES": {"key": "A3.17"},
    "seed_price_inversion.OFF": {"key": "A3.18"},
    "seed_price_inversion.FLOOR": {"key": "A3.17"},
    "seed_map_policy.INTENT": {"key": "A3.12"},
    "seed_map_policy.ENDING": {"key": "A3.12"},
    "seed_listings.LISTING_SEED": {"exempt": "a random seed"},
    "seed_listings.STANDING_SEED": {"exempt": "a random seed"},
    "seed_listings.MOVED_SEED": {"exempt": "a random seed"},
    "seed_listings.HELD": {"key": "A11.02"},
    "seed_listings.LASTS": {"owed": "U11", "why": "A11.33, the owner's estimate of 2026-12-24: on the spec's u11 branch, unsigned, not vendored yet"},
    "seed_listings.UNDER": {"owed": "U11", "why": "A11.34, the owner's estimate of 2026-12-24: on the spec's u11 branch, unsigned, not vendored yet"},
    "seed_listings.OFFERS": {"owed": "U11", "why": "A11.35, a working paper's average: on the spec's u11 branch, unsigned, not vendored yet"},
    "seed_listings.CURE_DAYS": {"key": "A3.13"},
    "seed_listings.HALVES": {"exempt": "halves in a whole"},
    "seed_listings.SHARE_PLACES": {"exempt": "rounding places"},
    "seed_marketplace.PEAK_FROM": {"key": "A11.31"},
    "seed_marketplace.PEAK_TO": {"key": "A11.31"},
    "seed_marketplace.REFERRAL_LOW_TOP": {"key": "A11.22"},
    "seed_roster.ROSTER_SEED": {"exempt": "a random seed"},
    "seed_roster.YEAR_DAYS": {"exempt": "days in a year"},
    "seed_roster.PRODUCTION_HEADS": {"key": "A9.04"},
    "seed_roster.TURNOVER": {"key": "A9.07"},
    "seed_roster.LEADERSHIP_TENURE": {"key": "A9.07"},
    "seed_roster.CLERK_TENURE": {"key": "A9.07"},
    "seed_roster.SALES_TENURE": {"key": "A9.07"},
    "seed_roster.PRODUCTION_TENURE": {"key": "A9.07"},
    "seed_small_accounts.TIERS": {"key": "A3.17"},
    "seed_small_accounts.HANDLING": {"key": "A3.17"},
    "seed_small_accounts.NATURAL_LIST": {"key": "A3.04"},
    "seed_small_accounts.PARCEL_PER_CASE": {"key": "A3.26"},
    "seed_small_accounts.FREIGHT_FREE_AT": {"key": "A2.15"},
    "seed_small_accounts.MOQ_CASES": {"key": "A2.15"},
    "seed_small_accounts.LEAD_DAYS": {"key": "A5.06"},
    "seed_small_accounts.TRANSIT_DAYS": {"key": "A5.06"},
    "seed_small_accounts.LINES": {"key": "A5.37"},
    "seed_small_accounts.ORDERS_A_YEAR": {"key": "A11.04"},
    "seed_small_accounts.ORDERS_A_YEAR_BAND": {"key": "A11.04"},
    "seed_small_accounts.DORMANT_SHARE": {"key": "A11.04"},
    "seed_config.PARTIAL_RECOVERY_RANGE": {"key": "A6.20"},
    "seed_config.A622_START": {"key": "A6.22"},
    "seed_config.A622_BOUND": {"key": "A6.22"},
    "seed_config.A622_LIFT": {"key": "A6.22"},
    "seed_config.SETUP_CHARGE_SEED": {"exempt": "a random seed"},
    "seed_config.ASSESSMENT_SEED": {"exempt": "a random seed"},
    "seed_assessment.OWN_RETAILER_SEED": {"exempt": "a random seed"},
    "seed_assessment.OWN_DISTRIBUTOR_SEED": {"exempt": "a random seed"},
    "seed_assessment.A604_MISCOUNT": {"key": "A6.04"},
    "seed_assessment.A604_CARRIER_LATE": {"key": "A6.04"},
    "seed_assessment.A604_DAMAGE": {"key": "A6.04"},
    "seed_assessment.A212_LIFE_LEFT": {"key": "A2.12"},
    "seed_assessment.SHORT_DATED_CHANCE": {"owed": "U11", "why": "the owner's 0.80, 2026-12-24: A6.22 names no chance for a short-dated order, and no row prints one yet"},
    "seed_assessment.A602_KEYSTROKE": {"key": "A6.02"},
    "seed_assessment.A321_STALE_FILE": {"key": "A3.21"},
    "seed_config.OWN_FILE_SEED": {"exempt": "a random seed"},
    "seed_config.WORST_KEPT_SEED": {"exempt": "a random seed"},
    "seed_config.A616_CARRY": {"key": "A6.16"},
    "seed_config.POINTS": {"exempt": "points in a whole"},
    "seed_config.A607_NEVER_DETECTED": {"key": "A6.07"},
    "seed_config.A609_RESOLUTION": {"key": "A6.09"},
    "seed_config.A610_LAG_DAYS": {"key": "A6.10"},
    "seed_config.A601_PERSISTENCE": {"key": "A6.01"},
    "seed_config.A612_CAUGHT": {"key": "A6.12"},
    "seed_config.A617_RECURS_WITHIN_DAYS": {"key": "A6.17"},
    "seed_config.A619_KEYED_QUANTITY": {"key": "A6.19"},
    "seed_config.A619_FACTOR": {"key": "A6.19"},
    "seed_config.A619_KEYED_PRICE": {"key": "A6.19"},
    "seed_config.A630_DETECTED_BY": {"key": "A6.30"},
    "seed_config.INJECTION_SEED": {"exempt": "a random seed"},
    "seed_promo_response.EXECUTION_SEED": {"exempt": "a random seed"},
    "seed_promo_response.MERCHANDISING_SEED": {"exempt": "a random seed"},
    "seed_promo_response.A418_EXECUTION": {"key": "A4.18"},
    "seed_promo_response.A716_SHOWN": {"key": "A7.16"},
    "seed_promo_response.A717_ELASTICITY": {"key": "A7.17"},
    "seed_promo_response.A717_TIMES": {"key": "A7.17"},
    "seed_promo_response.A717_DIP": {"key": "A7.17"},
    "seed_promo_response.A717_DIP_WEEKS": {"key": "A7.17"},
    "seed_promo_response.A717_OWN": {"key": "A7.17"},
    "seed_promo_response.NOT_RUN": {"exempt": "a code for a store that did not run it"},
    "seed_trade_claims.CLAIM_SEED": {"exempt": "a random seed"},
    "seed_trade_claims.WRONG_RATE_SEED": {"exempt": "a random seed"},
    "seed_trade_claims.A413_OFF_INVOICE": {"key": "A4.13"},
    "seed_trade_claims.A413_SCAN_DOWN": {"key": "A4.13"},
    "seed_trade_claims.A430_LAG_DAYS": {"key": "A4.30"},
    "seed_trade_claims.A413_EVERYDAY": {"key": "A4.13"},
    "seed_trade_claims.A413_COOP": {"key": "A4.13"},
    "seed_trade_claims.A430_SWELL": {"key": "A4.30"},
    "seed_over_settlement.OVERSETTLE_SEED": {"exempt": "a random seed"},
    "seed_over_settlement.A415_EXCESS": {"key": "A4.15"},
    "seed_remittance_residual.RESIDUAL_SEED": {"exempt": "a random seed"},
    "seed_remittance_residual.A419_ROOM": {"key": "A4.19"},
    "seed_promo_calendar.PROMO_SEED": {"exempt": "a random seed"},
    "seed_promo_calendar.MARK_SEED": {"exempt": "a random seed"},
    "seed_promo_calendar.EVENTS": {"key": "A7.18"},
    "seed_promo_calendar.MCB_WINDOWS": {"key": "A7.18"},
    "seed_promo_calendar.WEEKS": {"key": "A7.18"},
    "seed_promo_calendar.PROMOTED_WEEKS": {"key": "A7.18"},
    "seed_promo_calendar.AD_CYCLE": {"key": "A7.18"},
    "seed_promo_calendar.DEPTHS": {"key": "A3.10"},
    "seed_promo_calendar.FUNDING": {"key": "A3.24"},
    "seed_promo_calendar.TRIES": {"exempt": "a stop on a search that cannot end; no draw reads it"},
    "seed_promo_calendar.BASIS": {"exempt": "hundredths of a percent in one"},
    "seed_promo_calendar.MONTHS": {"exempt": "months in a year"},
    "seed_config.ITEM_SETUP_SEED": {"exempt": "a random seed"},
    "seed_config.A625_SEAM_LOSS": {"key": "A6.25"},
    "seed_config.CORRUPTION_SEED": {"exempt": "a random seed"},
    "seed_config.A601_LAUNCH_DEFECTS": {"key": "A6.01"},
    "seed_config.A214_MIX": {"key": "A2.14"},
    "seed_error_injection.NOTHING_SAVED": {"exempt": "a ratio of one: no control, so nothing is saved"},
    "seed_error_injection.HALF": {"exempt": "one half: rounding, and a bisection midpoint"},
    "seed_error_injection.SEARCH_STEPS": {"exempt": "bisection steps"},
    "seed_error_injection.STEEPEST": {"exempt": "where the bisection gives up"},

    # ---- owed: U9, catalogue, velocity driver, price waterfall (origin-R1, R5, R2) ----
    "seed_config.DISTRIBUTORS": {"key": "A3.05"},
    "seed_config.DISTRIBUTOR_TERMS_DAYS": {"key": "A9.11"},
    "seed_config.STORE_ACV_MUSD": {"key": "A7.01"},
    "seed_config.ASSORTMENT_SEED": {"exempt": "a random seed"},
    "seed_config.LAUNCH_LINE_SEED": {"exempt": "a random seed"},
    "seed_config.QUARTERS_PER_YEAR": {"exempt": "quarters in a year"},
    "seed_config.MONTHS_PER_QUARTER": {"exempt": "months in a quarter"},
    "seed_own_site.REDRAW_SEED": {"exempt": "a random seed"},
    "seed_own_site.ROOM_SEED": {"exempt": "a random seed"},
    "seed_own_site.CANCEL_SEED": {"exempt": "a random seed"},
    "seed_own_site.PAYMENT_FAILED": {"key": "A8.07"},
    "seed_submissions.REVIEWS_PER_YEAR": {"exempt": "A7.10's twice a year, which the row says as 2x/yr"},
    "seed_config.STORE_ACV_A731": {"key": "A7.31"},
    "seed_config.STORE_ACV_LOG_SD": {"key": "A7.01"},
    "seed_config.EAST_SHARE_ENDS": {"key": "A7.22"},
    "seed_scan_data.A224_DELIST_RISK_PATH": {"key": "A2.24"},    # an estimate with no source, signed 2026-12-24
    "seed_scan_data.A224_BORDERLINE_PATH": {"key": "A2.24"},     # the same
    "seed_scan_data.A702_EXPONENT": {"key": "A7.02"},
    "seed_scan_data.A708_RAMP_FLOOR": {"key": "A7.08"},
    "seed_scan_data.A708_RAMP_WEEKS": {"key": "A7.08"},
    "seed_scan_data.A714_MEDIAN_DAYS": {"key": "A7.14"},
    "seed_scan_data.CHUNK_SIZE": {"exempt": "a COPY chunk size"},
    "seed_retailer.STALE_PRICE_SEED": {"exempt": "a random seed"},
    "seed_retailer.ASN_SEED": {"exempt": "a random seed"},
    "seed_retailer.PACK_SEED": {"exempt": "a random seed"},
    "seed_over_ship.OVER_SHIP_SEED": {"exempt": "a random seed"},
    "seed_over_ship.A513_LINES": {"key": "A5.13"},
    "seed_over_ship.A513_MIX": {"key": "A5.13"},
    "seed_over_ship.CWT": {"exempt": "pounds in a hundredweight"},
    "seed_plant_stockouts.PLANT_STOCKOUT_SEED": {"exempt": "a random seed"},
    "seed_plant_stockouts.STOCKOUT_RATE": {"key": "A5.21"},
    "seed_plant_stockouts.WEEK_ENDS_ON": {"exempt": "a calendar convention: the scans' Saturday week end"},
    "seed_plant_stockouts.WEEK_DAYS": {"exempt": "days in a week"},
    "seed_retailer.A604_PRICE_FILE_DRIFT": {"key": "A6.04"},
    "seed_config.ARCHETYPE_DISTRIBUTION": {"key": "A7.35"},
    "seed_void_patterns.A714_VOID_RATE": {"key": "A7.14"},
    "seed_void_patterns.A715_MIX": {"key": "A7.15"},
    "seed_void_patterns.WENT_DARK_MIN_WEEKS": {"key": "A7.34"},
    "seed_void_patterns.WENT_DARK_MAX_WEEKS": {"key": "A7.34"},
    "seed_void_patterns.MAX_RETAILER_REVENUE_DELETION": {"exempt": "a guard: it stops a run, it shapes nothing "
                                                              "(owner, 2026-12-16)"},
    "seed_void_patterns.WENT_DARK_REVENUE_BUDGET": {"exempt": "a guard's softer budget for the went-dark pick "
                                                         "(owner, 2026-12-16)"},
    "seed_costing.SHELF_LIFE_MONTHS": {"key": "A2.12"},   # U9 close-out, 2026-12-15
    "seed_costing.NMFC_BREAKS": {"key": "A5.39"},
    "seed_costing.NMFC_DEFAULT_CLASS": {"key": "A5.39"},
    "seed_costing.NMFC_UNDER_ONE_CLASS": {"key": "A5.39"},
    "seed_costing.FREIGHT_BASE_RATE_PER_CWT": {"exempt": "freight's shape only: rescaled to the landed anchor, it cancels "
                                                         "(owner, 2026-12-16; tests/test_costing_freight.py)"},

    # ---- owed: U10, dispersion, lifecycle, PO lifecycle (origin-R3, R4, R6) ----
    "seed_config.SHORTFALL_REASONS": {"key": "A5.10"},
    "seed_config.REMITTANCE_RESIDUAL_TARGET": {"key": "A4.19"},
    "seed_config.MABD_LATE_DAYS": {"exempt": "no days: A5.15 closes Walmart's window on the due date"},
    "seed_config.A515_LATE_WINDOW_DAYS": {"key": "A5.15"},
    "seed_config.A545_LATE_WINDOW_DAYS": {"key": "A5.45"},       # an estimate with no source, signed 2026-12-24
    "seed_costing.YEAR_WEEKS": {"exempt": "weeks in a year"},
    "seed_costing.RUNS_AROUND_THE_MEAN": {"exempt": "arithmetic: stock drawn evenly from a run to nothing averages half of it"},
    "seed_costing.BUILD_MONTHS": {"exempt": "A9.12's August-September build, which the row prints as month names"},
    "seed_costing.PLANNED_GOODS_DAYS": {"owed": "U10", "why": "A9.21, the planned stock days: the owner's yes of 2026-12-27, signed at the close; the gate takes no row that is not vendored, so it is named here only"},
    "seed_costing.PLANNED_BUILD_SHARE": {"owed": "U10", "why": "A9.21's 40% Q4 build: the owner's yes of 2026-12-27, signed at the close; the gate takes no row that is not vendored, so it is named here only"},
    "seed_costing.SAFETY_DAYS": {"key": "A5.42"},       # an estimate with no source, signed 2026-12-24

    # ---- owed: U11, promo migration, error injection (origin-R8, R7) ----

    # ---- owed: U13, the company-character block ----
    "seed_config.RET_POD_STATE_P": {"key": "A4.34"},
    "seed_config.LABOR_HOURS_BY_TIER": {"exempt": "a draw's shape by tier: each year's mean is A4.12's hours"},
    "seed_config.DISPUTE_METHOD_PHONE_P": {"key": "A4.34"},
    "seed_config.DISPUTE_CLOSE_DAYS": {"key": "A4.12"},
    "seed_config.DISPUTE_WINDOW_DAYS": {"exempt": "A4.10's windows: the row says UNFI's in words, 12 months; "
                                                     "tests/test_seed_disputes.py reads the rest off it"},
    "seed_config.FILING_DELAY_P": {"key": "A4.34"},
    "seed_config.FILING_DELAY_BUCKET_DAYS": {"key": "A4.34"},
    "seed_config.Q4_FILING_MONTHS": {"exempt": "A4.11's Nov-Dec, which the row says in words"},
    "seed_config.FILING_BACKLOG_CLEARS": {"exempt": "A4.11's Feb-Mar, which the row says in words"},
    "seed_config.Q4_FILING_BACKLOG_MULT": {"key": "A4.11"},
    "seed_config.ANNUAL_GROWTH_RATE": {"key": "A1.02"},
    "seed_config.DEFECT_RECURRENCE_RATE": {"key": "A6.17"},
    "seed_config.ERROR_RATE_GROWTH_VS_REVENUE": {"key": "A1.11"},
    "seed_config.NEW_RETAILERS_PER_YEAR": {"exempt": "A1.10's one new national account a year, said in words"},
    "seed_config.EVIDENCE_DQ_STRONG_MIN": {"key": "A4.34"},
    "seed_config.EVIDENCE_DQ_WEAK_MAX": {"key": "A4.34"},
    "seed_config.EVIDENCE_FILING_STRONG_DAYS": {"key": "A4.34"},
    "seed_config.EVIDENCE_FILING_MODERATE_DAYS": {"key": "A4.34"},
    "seed_costing.FREIGHT_IN_A_JAR": {"key": "A3.01"},
    "seed_costing.OVERHEAD_A_JAR": {"key": "A3.01"},

    # ---- owed, re-routed from U15 (owner, 2026-11-15; platform DECISIONS, U15) ----
    "seed_costing.FREIGHT_TERMS": {"key": "A9.20"},     # signed 2026-12-03 (U9 close-out)
    "seed_costing.PACKAGING_TERMS": {"key": "A9.20"},   # signed 2026-12-03 (U9 close-out)
    # U9 R1 step 3c: copack's config and stock derive from A5.22's modes and A5.29's runs; what is left typed is the
    # schedule's story (its weeks) and the stock's cover: A5.43, written for the demo
    "seed_config.A529_LEAD_WEEKS": {"key": "A5.29"},
    "seed_config.A529_MIN_RUN_UNITS": {"key": "A5.29"},
    "seed_config._COVER_WEEKS_BY_BASE": {"key": "A5.43"},
    "seed_config.HEALTHY_COVER_WEEKS": {"key": "A5.43"},
    "seed_copack.DEMAND_WEEKS": {"exempt": "a calendar quarter in weeks, the trailing window demand is read over"},
    "seed_config.DELIST_RISK_COUNT": {"key": "A2.09"},
    "seed_config.ARCHETYPE_SEED": {"exempt": "a random seed"},
    "seed_config.RISK_SEED": {"exempt": "a random seed"},
}


class PreWindowUnruled(LookupError):
    """A trended row with no registered start value, read before the window: the owner rules it at first read."""


def value_in_effect(periods, on: date, *, row: str, reader: str, start=None):
    """A keyed constant's value on `on`, from its dated periods [(ISO start, value), ...] (plan U5).

    Inside the window: the latest period starting on or before `on`. Before it,
    the owner's three cases (2026-11-15, U18 partition row 1481):
      1. the row registers a start value (A1.01's $25M, A9.13's opening draw):
         `start` governs;
      2. the row is constant across y1-y3: that constant;
      3. the row trends and registers no start: refused, naming the row and the
         reader, and the owner rules it at that first read. Never y1 by default."""
    ordered = sorted((date.fromisoformat(s), value) for s, value in periods)
    if not ordered:
        raise ValueError(f"{row}: no periods")
    if on >= ordered[0][0]:
        return [value for s, value in ordered if s <= on][-1]
    if start is not None:
        return start
    if len({repr(value) for _, value in ordered}) == 1:
        return ordered[0][1]
    raise PreWindowUnruled(f"{row} trends across the window and registers no start value; {reader} reads it on "
                           f"{on}, before the window: the owner rules this read (plan U5, three cases)")
