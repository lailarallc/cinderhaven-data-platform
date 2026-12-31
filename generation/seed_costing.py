"""Seed the additive cost side and balance sheet into the `costing` schema.

Reads from `raw` and `public_staging`; writes only to `costing`. seed_all.py
runs it (plan U2): its DDL step recreates `costing` empty with the rest, and it
runs this after every raw generator and the dbt staging build.

Every demand-dependent value is DERIVED from raw.scan_data at generation time:
inventory build-ahead, production run timing, the ingredient scale effect,
stockout placement and copack invoice timing. Re-running after a demand-curve
change (seasonality, growth reshape) is a re-run, not a rewrite.

Stable and hardcoded: freight rates by NMFC class, shelf life by product line,
supplier payment terms, lot-to-store allocation policy.

Usage: python generation/seed_all.py (it applies the costing DDL this reads).
"""
from __future__ import annotations

import functools
import itertools
import math
import os
import sys
from collections import defaultdict
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

import psycopg2
import psycopg2.extras

import seed_deductions
import seed_lot_errors
import seed_over_ship
import seed_plant_hold
import seed_plant_stockouts
import prod_guard
import realism_bundle  # the one import of the spec generators' outputs (plan U15)
from seed_config import A529_LEAD_WEEKS, A529_MIN_RUN_UNITS, ALL_PRODUCTS, DISCONTINUED, keyed_rng

# One stream a mechanism (principle 11, U10; was one, SEED = 800, for both). The run seed shifts each (plan U2).
USD_PER_M = 1e6            # the ledger prints $M
INVOICE_CAUSE_SEED = 800   # cause_rng: a co-packed run's surcharge and credit
LOT_STORE_SEED = 801       # store_rng: the store a shipment's size went to

WINDOW_START = date(2023, 1, 1)
WINDOW_END = date(2026, 1, 2)

# ── Stable constants ────────────────────────────────────────────────

# Shelf life by product line, months. Shelf-stable specialty food norms:
# high-acid hot-fill sauces and acidified spreads ~18mo; vinegar/honey/oil/
# syrup ~24mo; dried goods carrying fats ~12mo; fat-forward snack items ~9mo.
# NOTE: general food-industry ranges, not a cited category database. Validate
# before these appear in a demo as sourced figures.
SHELF_LIFE_MONTHS = {
    "Artisan Sauces": 18,
    "Pantry Staples": 24,
    "Specialty Condiments": 18,
    "Dried Goods": 12,
    "Snack Bites": 9,
}

# A5.39: NMFTA's Freight Classification Development Council density guidelines (2021 edition, in force to 2025-07-18;
# Docket 2025-1's scale of 2025-07-19 is noted, not modelled): (minimum average density, lb/cuft) -> class, all 18.
# Until 2026-12-16 the breaks from 13.5 down sat one class high and stopped at 6, with a flat 250 below (retired).
NMFC_BREAKS = [
    (50.0, 50), (35.0, 55), (30.0, 60), (22.5, 65), (15.0, 70), (13.5, 77.5),  # mirror-exempt: NMFTA's 13.5 lb a cubic foot (A5.39); A8.12's achievable 13.5% is a coincidence
    (12.0, 85), (10.5, 92.5), (9.0, 100), (8.0, 110), (7.0, 125), (6.0, 150),  # mirror-exempt: NMFTA's 10.5 lb a cubic foot (A5.39); A4.07's 10.5% is a coincidence
    (5.0, 175), (4.0, 200), (3.0, 250), (2.0, 300), (1.0, 400),
]
NMFC_UNDER_ONE_CLASS = 500    # A5.39's last row: less than 1 lb/cuft
NMFC_DEFAULT_CLASS = 175      # A5.39, Tier B story choice: a case with missing dimensions, the bad-data penalty
FREIGHT_BASE_RATE_PER_CWT = 18.00   # scaled to the anchor; shape only

# Supplier payment terms: the co-packers' are A9.11's, read through the bundle (U15). No row registers the
# packaging or the freight supplier's, so both stay typed here, owed (owner, 2026-11-15).
PACKAGING_TERMS = 45
FREIGHT_TERMS = 21

# U15's paid-date rule (plan(), below), ON since U9 rebuilt the copack invoices from the noted daily ledger's own
# co-pack purchases (owner, 2026-12-10): one invoice per co-packer per ledger day, so each paid date is the ledger's.
PAID_DATES_FROM_LEDGER = True

# A10.07's hold: a co-packed run due during it completes at the release plus A5.29's lead (slip_windows(), below). What the plant
# can't ship meanwhile is seed_plant_hold's, settled by seed_plant_calendar on this same walk, slip and runs.
SLIP_HELD_RUNS = True

# A5.30: two co-packers, both net 30. The larger runs 70% of co-packed volume (snack bites, both dried lines), the
# smaller the spice blend. Which sizes are co-packed is A5.22's mode in the catalogue; the line says which co-packer.
A530_COPACKER_OF_LINE = {"Snack Bites": "larger", "Dried Goods": "larger", "Pantry Staples": "smaller"}
COPACKER_ID = {"larger": "SUP-COPACK-01", "smaller": "SUP-COPACK-02"}
#: the in-house kitchen's runs are funded by group 9's "materials" purchases (A5.22's other 70%), at ingredient terms
MATERIALS_ID = "SUP-ING-01"
#: A5.22's mode by size, the catalogue's
MODE = {p["sku"]: p["mode"] for p in ALL_PRODUCTS}
FROM = {p["sku"]: p["available_from"] for p in ALL_PRODUCTS}   # a club pack or a launch is made and costed from its first month

# Inventory policy (owner, 2026-12-24: lead time reads A5.29). See StockPolicy.
SAFETY_DAYS = 18
# A9.21, the planned stock days (owner, 2026-12-27): days of finished goods the plant plans to hold, 2023 to 2025, and the Q4 build's share of them.
# Typed until the row is signed and vendored. A9.12 becomes what the plant holds, so the plan does not read it.
PLANNED_GOODS_DAYS = (38, 40, 42)
PLANNED_BUILD_SHARE = 0.40
YEAR_WEEKS = 52
WEEK_DAYS = seed_plant_stockouts.WEEK_DAYS
RUNS_AROUND_THE_MEAN = 2       # a run is drawn down to nothing, so half of one is held on average
BUILD_MONTHS = (8, 10)         # the Q4 build is made from August and drawn down from October (A9.12, group 9's ramp)

# Actual cost against the frozen standard: A3.01's cost at A9.16's index relative to 2025 and A9.17's tariff, by
# window year (owner, 2026-12-16; the linear DRIFT_START / DRIFT_END ramp it replaces was calibrated to a PPV no row
# registers). See cost_path().

# A3.01's two layers on the 12 oz's manufactured cost, $ a jar at the same 2025 prices: 2.10 + 0.15 + 0.36 = 2.61
FREIGHT_IN_A_JAR = 0.15
OVERHEAD_A_JAR = 0.36

# The harness passes the whole DSN, credential included; no password from a standing variable (owner, 2026-12-17).
DATABASE_URL = os.environ.get("DATABASE_URL", "host=localhost port=5432 dbname=cinderhaven user=postgres")


def month_start(d: date) -> date:
    return date(d.year, d.month, 1)


def add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    return date(d.year + m // 12, m % 12 + 1, 1)


def freight_class_for(density):
    if density is None:
        return NMFC_DEFAULT_CLASS, False
    return next((cls for lo, cls in NMFC_BREAKS if density >= lo), NMFC_UNDER_ONE_CLASS), True


# ── Load ────────────────────────────────────────────────────────────

def slug_sizes(cur) -> list[str]:
    """The DIO cause: SKUs hit hardest by the 2024 deauthorization wave. These carry the over-production slug that never
    cleared."""
    cur.execute("""
        SELECT sku, COUNT(*) AS deauths
        FROM raw.distribution_log
        WHERE deauthorized_date BETWEEN '2024-01-01' AND '2024-12-31'
        GROUP BY sku ORDER BY deauths DESC, sku LIMIT 8
    """)
    return [r["sku"] for r in cur.fetchall()]


def load_inputs(cur):
    cur.execute("""
        SELECT p.sku, p.product_line, p.case_pack_qty, p.case_weight_lbs,
               p.case_length_in, p.case_width_in, p.case_height_in,
               c.cogs_per_unit, c.landed_cost_per_unit
        FROM raw.product_master p JOIN raw.sku_costs c USING (sku)
        ORDER BY p.sku
    """)
    products = {r["sku"]: dict(r) for r in cur.fetchall()}

    # Weekly demand SHAPE from scan_data — the derivation backbone.
    cur.execute("""
        SELECT sku, week_ending, SUM(units_sold)::bigint AS units
        FROM raw.scan_data GROUP BY 1,2 ORDER BY 1,2
    """)
    demand = defaultdict(dict)
    for r in cur.fetchall():
        demand[r["sku"]][r["week_ending"]] = int(r["units"])

    # Units sold, line by line: the one read that production, the lots and COGS all use. A retailer or distributor
    # order is sold on its PO date and a web order on the day it was placed. The first shipment of a retailer order
    # carries the shipment id; the other channels have none to carry.
    cur.execute("""
        SELECT ol.sku, o.po_date AS sold_on, 'retailer' AS channel, o.order_id, ol.units_current AS units,
               s.shipment_id, s.ship_date, o.retailer_id
        FROM public_staging.stg_retailer_order_lines ol
        JOIN public_staging.stg_retailer_orders o USING (order_id)
        LEFT JOIN (SELECT DISTINCT ON (order_id) order_id, shipment_id, ship_date FROM raw.retailer_shipments
                   ORDER BY order_id, ship_date, shipment_id) s USING (order_id)
        UNION ALL
        SELECT ol.sku, o.po_date, 'distributor', o.order_id, ol.units_current, NULL, s.ship_date, NULL
        FROM public_staging.stg_distributor_order_lines ol
        JOIN public_staging.stg_distributor_orders o USING (order_id)
        LEFT JOIN (SELECT order_id, min(ship_date) AS ship_date FROM raw.distributor_shipments
                   GROUP BY 1) s USING (order_id)
        UNION ALL
        SELECT ol.sku, o.created_at::date, 'dtc', o.order_id, ol.quantity, NULL, NULL, NULL
        FROM public_staging.stg_shopify_order_lines ol
        JOIN public_staging.stg_shopify_orders o USING (order_id)
        UNION ALL
        SELECT ol.sku, ol.po_date, 'small_account', ol.order_id, ol.units_current, NULL, s.ship_date, NULL
        FROM public_staging.stg_small_account_orders ol
        LEFT JOIN raw.small_account_shipments s USING (order_id)
        UNION ALL
        SELECT sku, order_date, 'amazon', order_id, quantity, NULL, NULL, NULL
        FROM public_staging.stg_amazon_orders
        ORDER BY 1, 2, 3, 4
    """)
    sales = defaultdict(list)
    shipped, units_by_month = defaultdict(int), defaultdict(lambda: defaultdict(int))
    for r in cur.fetchall():
        if r["units"] <= 0:
            continue
        if not WINDOW_START <= r["sold_on"] <= WINDOW_END:
            raise RuntimeError(f"{r['channel']} order {r['order_id']} sold on {r['sold_on']}, outside the window")
        sales[r["sku"]].append(dict(r))
        shipped[r["sku"]] += int(r["units"])
        units_by_month[r["sku"]][month_start(r["sold_on"])] += int(r["units"])

    # The plant's stockout weeks (U10, A5.21): seed_plant_stockouts' one calendar, as the wholesale writers read it. A
    # wholesale line out at the plant in its PO date's week shipped none of it, so none of it is made.
    seed_plant_stockouts.check(sales)
    weeks = week_ends({w for d in demand.values() for w in d}, max(x["sold_on"] for v in sales.values() for x in v))
    for sku in list(sales):
        kept = []
        for x in sales[sku]:
            if x["channel"] in seed_plant_stockouts.WHOLESALE and seed_plant_stockouts.out(sku, x["sold_on"], x["order_id"]):
                shipped[sku] -= int(x["units"])
                units_by_month[sku][month_start(x["sold_on"])] -= int(x["units"])
            else:
                kept.append(x)
        sales[sku] = kept
        # U11: what an over-shipped load left short was not sold, and a case the partner keeps left with its order
        less = seed_over_ship.sold_less(sku)
        for x in kept:
            n = less.get(x["order_id"], 0)
            shipped[sku] -= n
            units_by_month[sku][month_start(x["sold_on"])] -= n
    stockout_weeks = {sku: {w for w in weeks if seed_plant_stockouts.out(sku, w)} for sku in products}

    slug_skus = slug_sizes(cur)

    cur.execute("SELECT store_id, retailer_id FROM raw.stores ORDER BY store_id")
    stores = [(r["store_id"], r["retailer_id"]) for r in cur.fetchall()]

    return products, demand, shipped, units_by_month, stockout_weeks, slug_skus, stores, sales


# ── Suppliers ───────────────────────────────────────────────────────

def build_suppliers(products, bundle):
    """A5.30's two co-packers (U9; were one per product line), the materials supplier the in-house runs buy from,
    packaging and freight. A co-packer's product_line names the lines it runs, A5.30's order."""
    terms = bundle.supplier_terms("co-packers")
    rows = []
    for role, name in (("larger", "Northfield Co-Pack Partners"), ("smaller", "Ridgeway Spice Co-Packing")):
        lines = ", ".join(k for k, v in A530_COPACKER_OF_LINE.items() if v == role)
        rows.append((COPACKER_ID[role], name, "copacker", lines, terms, f"Net {terms}", 0, None, date(2022, 10, 1)))
    rows.append((MATERIALS_ID, "Cascade Valley Ingredients", "ingredient", None, bundle.supplier_terms("ingredients"),
                 f"Net {bundle.supplier_terms('ingredients')}", 0, None, date(2022, 10, 1)))
    rows.append(("SUP-PKG-01", "Cascade Packaging Group", "packaging", None,
                 PACKAGING_TERMS, "2/10 Net 45", 0.02, 10, date(2022, 11, 1)))
    rows.append(("SUP-FRT-01", "Meridian Freight Systems", "freight", None,
                 FREIGHT_TERMS, "Net 21", 0, None, date(2022, 11, 15)))
    return rows


# ── Product costs ───────────────────────────────────────────────────

def window_months():
    months = []
    m = month_start(WINDOW_START)
    while m < WINDOW_END:
        months.append(m)
        m = add_months(m, 1)
    return months


def opens_on(sku, sold):
    """The day a SKU's stock is first needed: its catalogue date, or its first order when a chain orders ahead of the set."""
    return max(WINDOW_START, min([FROM.get(sku, WINDOW_START), *sold]))


def months_of(sku, sold=()):
    """The window's months a SKU is made or sold in, from its first day to its last month on sale; `sold`: its order dates."""
    last = max([DISCONTINUED.get(sku, WINDOW_END + timedelta(days=1)) - timedelta(days=1), *sold])
    return [m for m in window_months() if month_start(opens_on(sku, sold)) <= m <= last]


def cost_path(bundle):
    """[actual / standard] by window year: A9.16's cost level relative to 2025, as A3.01 prints it, times
    (1 + A9.17's day-weighted tariff) (owner, 2026-12-16). A3.01's figure is at 2025 prices; a SKU's `cogs_per_unit` is
    A3.29's standard, already rolled to 2023, so the level is taken off 2023's."""
    level = bundle.printed("group10_floors", "A3.01", "A9.16 cost level relative to 2025, as A3.01 prints it")
    tariff = bundle.constant("group9_ledger", "TARIFF")
    return [level[t] / level[0] * (1 + tariff[t]) for t in range(3)]


def bill_prices(products, shipped, path):
    """{(sku, month): manufactured cost a unit the co-packer bills for a run completed that month}, to the fourth
    decimal: the standard at cost_path()'s year, times the SKU's scale effect. A run completed past the window is
    billed at the last month's price."""
    import math
    months = window_months()
    # Ingredient scale effect: higher-volume SKUs get better pricing. Derived from actual volumes.
    vols = {s: shipped.get(s, 1) for s in products}
    median_vol = sorted(vols.values())[len(vols) // 2] or 1
    out = {}
    for s, p in products.items():
        scale = max(-0.03, min(0.03, -0.012 * math.log((vols[s] or 1) / median_vol)))
        for mo in months:
            t = min(max(mo.year - WINDOW_START.year, 0), 2)
            out[s, mo] = round(float(p["cogs_per_unit"]) * path[t] * (1.0 + scale), 4)
    return out


def price_at(prices, sku, day):
    return prices[sku, min(month_start(day), window_months()[-1])]


def goods_billed(prices, run):
    """A run's goods, to the cent. run: (run_id, sku, supplier_id, scheduled, completed, units, reason)."""
    return round(run[5] * price_at(prices, run[1], run[4]), 2)


def cogs_by_month(issues, lots, runs, prices, opened=None):
    """{(sku, month): manufactured cost a unit of that month's units sold}: each unit at the bill of the lot it left
    from (owner, 2026-12-02). A month with no sale carries the last cost. `opened` {sku: the day its stock was first needed}, where the
    orders of that day were cut by the hold and are no sale."""
    goods = {r[0]: Decimal(str(goods_billed(prices, r))) / r[5] for r in runs}
    cost = {lc: goods[rid] for lc, _, rid, *_ in lots}
    dollars, units, sold = defaultdict(Decimal), defaultdict(int), defaultdict(set)
    for lc, sku, sale, n in issues:
        k = (sku, month_start(sale["sold_on"]))
        sold[sku].add(k[1])
        dollars[k] += cost[lc] * n
        units[k] += n
    first = {}
    for lc, sku, *_ in lots:
        first.setdefault(sku, cost[lc])
    out = {}
    for sku in first:
        last = first[sku]
        for mo in months_of(sku, {*sold[sku], *([opened[sku]] if sku in (opened or {}) else ())}):
            if units[sku, mo]:
                last = dollars[sku, mo] / units[sku, mo]
            out[sku, mo] = last.quantize(Decimal("0.0001"), ROUND_HALF_UP)
    return out


def build_product_costs(products, shipped, units_by_month, path, layers, cogs):
    """sku x month. Manufactured cost is `cogs`, what the lots that left were billed at. `layers` is A3.01's freight-in
    and overhead as shares of manufactured cost: each pool is that share of the standard cost of the units sold, spread
    by weight and class and by volume, and moves on `path` with the year, as A3.01's landed cost does."""
    months = window_months()

    # Units per sku-month = actual shipments. COGS follows goods sold, not
    # sell-through; the scan curve drives inventory timing instead.
    units = units_by_month

    # Freight shape: weight-derived, per unit.
    raw_freight = {}
    for sku, p in products.items():
        cpq = p["case_pack_qty"] or 12
        wt = float(p["case_weight_lbs"]) if p["case_weight_lbs"] is not None else None
        dims = all(p[k] is not None for k in ("case_length_in", "case_width_in", "case_height_in"))
        density = None
        if dims and wt:
            cuft = (float(p["case_length_in"]) * float(p["case_width_in"])
                    * float(p["case_height_in"])) / 1728.0
            density = wt / cuft if cuft > 0 else None
        cls, complete = freight_class_for(density)
        eff_wt = wt if wt else 22.0          # median case weight fallback
        # Class differentiation is superlinear: low-density freight is penalised
        # more than proportionally, which is how NMFC pricing actually behaves.
        per_unit = (eff_wt / cpq) * (FREIGHT_BASE_RATE_PER_CWT * (cls / 100.0) ** 1.6) / 100.0
        raw_freight[sku] = {
            "per_unit": per_unit, "class": cls, "density": density,
            "dims_complete": complete and wt is not None,
        }

    # Anchor: total weight-derived freight is A3.01's share of the standard cost sold. Per-SKU divergence is
    # correct and expected -- weight is not cost.
    standard_sold = sum(float(products[s]["cogs_per_unit"]) * shipped.get(s, 0) for s in products)
    anchor_total = standard_sold * layers[0]
    modelled_total = sum(raw_freight[s]["per_unit"] * shipped.get(s, 0) for s in products)
    fscale = anchor_total / modelled_total if modelled_total else 1.0
    for s in raw_freight:
        raw_freight[s]["per_unit"] *= fscale

    # Freight penalty attributable to missing case dimensions: what the default
    # class costs above the portfolio median class. This is the dollar cost of a
    # master-data defect.
    complete_classes = sorted(v["class"] for v in raw_freight.values() if v["dims_complete"])
    median_cls = complete_classes[len(complete_classes) // 2] if complete_classes else 100
    for s, v in raw_freight.items():
        if not v["dims_complete"]:
            ratio = (v["class"] - median_cls) / v["class"] if v["class"] else 0
            v["penalty"] = max(0.0, v["per_unit"] * ratio)
        else:
            v["penalty"] = 0.0

    # Overhead is A3.01's share of each size's own standard cost, whatever the size sells. Spread inversely to volume it
    # gave every size about the same dollars, and once orders followed sales a slow size's landed cost passed its price.
    overhead_by_sku = {s: float(products[s]["cogs_per_unit"]) * layers[1] for s in products}

    rows = []
    for sku, p in sorted(products.items()):
        std = float(p["cogs_per_unit"])
        f = raw_freight[sku]
        for mo in sorted(m for s, m in cogs if s == sku):
            actual = float(cogs[sku, mo])
            # Split manufactured into its three parts. Packaging is the
            # cost-proportional component (which is what the legacy landed
            # uplift actually behaved like); conversion is co-pack labour.
            ingredient = round(actual * 0.55, 4)
            packaging = round(actual * 0.25, 4)
            conversion = round(actual - ingredient - packaging, 4)
            level = path[min(max(mo.year - WINDOW_START.year, 0), 2)]
            rows.append((
                sku, mo, units[sku].get(mo, 0),
                round(std, 4), ingredient, packaging, conversion,
                round(f["per_unit"] * level, 4), round(overhead_by_sku[sku] * level, 4),
                int(f["class"]) if float(f["class"]).is_integer() else int(f["class"]),
                round(f["density"], 4) if f["density"] is not None else None,
                f["dims_complete"], round(f["penalty"] * level, 4),
            ))
    return rows, months, units, raw_freight


# ── Inventory simulation ────────────────────────────────────────────

def week_ends(scan_weeks, last_sale):
    """The scan weeks, carried on a week at a time until the last sale is inside one."""
    weeks = sorted(scan_weeks)
    while weeks[-1] < last_sale:
        weeks.append(weeks[-1] + timedelta(days=7))
    if any(b - a != timedelta(days=7) for a, b in zip(weeks, weeks[1:])):
        raise RuntimeError("the scan weeks are not seven days apart")
    return weeks


def week_opens(first, k):
    """The first day of week `k`, counted from the one ending `first`."""
    return first + timedelta(days=seed_plant_stockouts.WEEK_DAYS * (k - 1) + 1)


def week_after(first, day):
    """The week `day` falls in, counted from the one ending `first`; it may be past the last one walked."""
    return (seed_plant_stockouts.week_ending(day) - first).days // seed_plant_stockouts.WEEK_DAYS


class StockPolicy:
    """What the plant means to hold, in days of a year's cost of goods: A9.21, the plan. What it does hold is A9.12's.

    Finished goods by year are `goods`. A shelf refilled a run at a
    time holds its safety stock and half a run on average, so a run covers twice what the goods are over the safety days.
    The Q4 build adds A9.21's share of the goods over August and September and is drawn down to nothing by 31 December, the
    daily ledger's own ramp (group 9). No row says which sizes carry it, so every size does, in proportion."""

    def __init__(self, bundle):
        self.goods = list(PLANNED_GOODS_DAYS)
        self.build_share = PLANNED_BUILD_SHARE
        self.cover = [RUNS_AROUND_THE_MEAN * (d - SAFETY_DAYS) for d in self.goods]

    def _year(self, day):
        """The window year a day is planned on; a run due past the last one is planned on the last."""
        return min(max(day.year - WINDOW_START.year, 0), len(self.goods) - 1)

    def safety(self, day):
        """Days of stock a run arriving by `day` should find: the safety days and what the build holds by then."""
        aug, octo = (date(day.year, m, 1) for m in BUILD_MONTHS)
        if day < aug:
            ramp = 0.0
        elif day < octo:
            ramp = ((day - aug).days + 1) / (octo - aug).days
        else:
            ramp = 1 - ((day - octo).days + 1) / (date(day.year + 1, 1, 1) - octo).days
        return SAFETY_DAYS + self.build_share * self.goods[self._year(day)] * ramp

    def run_cover(self, day):
        return self.cover[self._year(day)]


@functools.lru_cache(maxsize=1)
def stock_policy():
    return StockPolicy(realism_bundle.load())


def lead_weeks_of(sku):
    """A5.29's weeks from the decision to stock on the shelf, by where the size is made."""
    return A529_LEAD_WEEKS[MODE.get(sku, "in")]


def slip_windows(bundle, products):
    """{sku: (hold, until)} for each co-packed size: a run at its co-packer completing on or after the co-packer's
    A10.07 hold and before its release plus A5.29's co-pack lead completes at that day (U16's slipped runs)."""
    out = {}
    hold = bundle.copack_purchases()["hold"]
    for sku, p in products.items():
        if MODE.get(sku) != "co":
            continue
        on, off = hold[A530_COPACKER_OF_LINE[p["product_line"]]]
        if on and off:
            out[sku] = (on, off + timedelta(weeks=A529_LEAD_WEEKS["co"]))
    return out


def simulate(products, demand, sales, stockout_weeks, slug_skus, min_run, slip=None, weeks=None, replay=None, over=None):
    """Walk weekly inventory per SKU by stock_policy(). A run is ordered when the stock and the runs on the way fall under
    what sells by the time a run ordered next week would be in, plus the safety stock, and is sized to bring them up to the
    lead time's sales, the safety stock and one run's cover. The sales are read off the demand ahead, so build-ahead emerges from
    whatever the sales say. Every unit sold is made and leaves the oldest lot (owner, 2026-12-02): where a held-back reorder would leave a sale with no stock, the run is the shortfall, raised to the
    size's minimum run, so stock still runs low around the stockout weeks the scans show. A run completes at a week's end and is received
    for the next week: at that week's end it is in transit.

    `min_run` is {sku: units}, A5.29's minimum economic run for the size's mode: no run is smaller, launch builds
    included (owner, 2026-12-21). It is per run; A5.29's run floor, two of them a year on a recipe, is the catalogue's.

    `slip` is slip_windows()'s: a run at a held co-packer completes at the release plus A5.29's lead, and is
    received the week after. `replay` is seed_plant_hold's: every run ordered before the hold is the one the plant ordered with no hold in
    sight.

    A lot sells through the last week that ends on or before its expiry (A2.12), then what is left of it is off the shelf: written
    off, and in no later balance. A run is planned net of what will date out before the weeks it is for (`dated_out`).

    `weeks` are the week ends to walk, the scans' carried to the last sale by default: seed_plant_calendar walks one size
    at a time over every size's weeks.

    `over` is a seed_over_ship.Walk of the loads that ship over (U11), and takes down what each took and what went short. A
    load leaves at its week's end, off the oldest lots, and is received again for the week after it is back, under the same
    lots; until then it is in transit, so the plan counts it. A case the partner keeps goes to its order's lot. An online order
    the load left nothing for waits, and leaves from the first stock received after: its sale then carries a `ship_date`, the first
    day of the week it left in, and is still sold, and costed, on its order date. One still waiting after the last week leaves from
    the next stock due. What the loads took starts no run before a stockout week that would not have been made without them, unless it is a
    minimum run or more (`lost`; owner, 2026-12-26, ruling 20261227-1600).

    Returns runs, lots, balances, snaps and issues: (lot, sku, sale, units), one a sale and lot."""
    slip, replay = slip or {}, replay or {}
    if not any(sales.values()):
        raise RuntimeError("no units sold: raw and staging are not built")
    weeks = weeks or week_ends({w for d in demand.values() for w in d},
                               max(x["sold_on"] for v in sales.values() for x in v))
    widx = {w: i for i, w in enumerate(weeks)}
    policy = stock_policy()
    runs, lots, balances, snaps, issues = [], [], [], [], []

    for sku, p in sorted(products.items()):
        sold = sorted(sales.get(sku, ()), key=lambda x: (x["sold_on"], x["channel"], x["order_id"]))
        if not sold:
            continue
        by_week = [[] for _ in weeks]
        for x in sold:
            by_week[max(0, (x["sold_on"] - weeks[0]).days + 6) // 7].append(x)
        need = [sum(int(x["units"]) for x in v) for v in by_week]
        shelf_days = SHELF_LIFE_MONTHS[p["product_line"]] * 30
        # with a hold, the day it opened and the runs ordered before the hold are the no-hold plant's (seed_plant_hold.replayed)
        on, opens, build, ordered = replay.get(sku, (date.min, None, None, {}))
        opens = opens or opens_on(sku, (x["sold_on"] for x in sold))
        start = next(i for i, w in enumerate(weeks) if w >= opens)
        ends = DISCONTINUED.get(sku)
        stop = next((i for i, w in enumerate(weeks) if ends and w >= ends), len(weeks))   # no run once the size has gone
        avg_daily = (sum(need) / (stop - start)) / 7.0
        lead_weeks = lead_weeks_of(sku)
        lead = timedelta(weeks=lead_weeks)
        # Demand does not stop where the window does: a size still made is planned on the same week a year before.
        plan = list(need)
        horizon = len(weeks) + YEAR_WEEKS + 1
        while len(plan) < horizon:
            back = len(plan) - YEAR_WEEKS
            plan.append(0 if ends else plan[back] if back >= start else round(avg_daily * WEEK_DAYS))

        def ahead(wi, days, safety=0.0):
            """Units planned to sell in the `days` after week `wi`'s end, and `safety` days more at the average of the year
            ahead: a size sold in rare large orders needs its safety stock in the weeks between them too. For a size that
            leaves the catalogue, never more than it still sells."""
            whole, part = divmod(days, WEEK_DAYS)
            whole = wi + 1 + int(whole)
            units = sum(plan[wi + 1:whole]) + plan[whole] * part / WEEK_DAYS
            left = max(1, min(YEAR_WEEKS, stop - wi - 1)) if ends else YEAR_WEEKS
            units += safety * sum(plan[wi + 1:wi + 1 + left]) / (WEEK_DAYS * left)
            return math.ceil(min(units, sum(plan[wi + 1:])) if ends else units)

        # The plant's stockout weeks while the size is made (U10, A5.21): the shelf is empty at each one's end. A run
        # stocked on or before one is cut to what is sold up to its end, and never leaves less than a minimum run
        # still to make before it: what would be left is made in this run. The run that serves the week after is
        # ordered a lead time before it, and is made even when nothing is sold before the next one: the plant
        # restocks. A stretch between two stockout weeks that sells less than a minimum run cannot end empty: its
        # run would be raised to the minimum (A5.29) and leave stock, so seed_plant_calendar refuses that week.
        dark = sorted(widx[w] for w in stockout_weeks.get(sku, ()) if w in widx and start <= widx[w] < stop)

        planned = [0, *itertools.accumulate(plan)]
        last_week = lambda expiry: (expiry - weeks[0]).days // WEEK_DAYS  # noqa: E731  -- the last week a lot sells in

        def dated_out(wi, to, held):
            """Units on the shelf at week `wi`'s end, or in `held`, that date out unsold at a week's end before `to`'s: oldest lot first,
            against the sales planned after `wi`."""
            out = sold_by = 0
            coming = [x for k, u, rid in held for x in ([(u, k + shelf_days // WEEK_DAYS)] if isinstance(rid, str) else
                                                        [(n, last_week(expires[lc])) for lc, n in rid])]      # goods coming back keep their lots' dates
            for units, final in sorted([*((u, last_week(expires[lc])) for lc, u in shelf), *coming], key=lambda x: x[1]):
                if final >= to:
                    break
                used = min(units, max(0, planned[final + 1] - planned[wi + 1] - sold_by))
                sold_by += used
                out += units - used
            return out

        def cap(wi, stocked, on_hand, held):
            """The most a run ordered at week `wi` and stocked at week `stocked` may be: what empties the shelf at the
            end of the first stockout week on or after it, or None when none follows. `held`: the pipeline."""
            s = next((d for d in dark if d >= stocked), None)
            if s is None:
                return None
            held = [x for x in held if x[0] < s]
            return sum(need[wi + 1:s + 1]) - on_hand - sum(u for _, u, _ in held) + dated_out(wi, s + 1, held)

        ordered_in = []        # (week index, arrival week index) of each run the loop ordered
        taken, cut = [], []    # (week index, units, arrival week index or None) a load took; (week index, units) of wholesale lines that went short

        def lost(s):
            """What loads leave the shelf short of at stockout week `s`: the units they took since the last run that lands before it was ordered, but
            for goods back by then, less what orders have gone short. Units an online order waits for are off `free` already."""
            since = max((k for k, arrive in ordered_in if arrive < s), default=-1)
            return (sum(n for k, n, back in taken if k > since and (back is None or back >= s)) - sum(n for k, n in cut if k > since))

        def sized(wi, stocked, on_hand, held, size, restock=False):
            c = cap(wi, stocked, on_hand, held)
            if c is not None and not restock and 0 < c < min_run[sku]:
                s = next(d for d in dark if d >= stocked)
                if c <= lost(s) and s + 1 < stop:       # with nothing lost no run would be owed: the week's restock serves what waits
                    return 0
            if c is not None and c - size < min_run[sku]:
                size = c                     # the rest up to the stockout week, so no run under the minimum is owed
            return max(size, min_run[sku]) if size > 0 or restock else 0

        def late_for(sku, done):
            """(week index, day) a run due `done` at a held co-packer completes at instead, a week's end on or after the release plus the
            lead, as every run completes; None when it is not held."""
            if not (sku in slip and slip[sku][0] <= done < slip[sku][1]):
                return None
            k = next((k for k, x in enumerate(weeks) if x >= slip[sku][1]), len(weeks))
            return k, weeks[k] if k < len(weeks) else slip[sku][1]

        shelf = []             # [lot_code, units left], oldest first
        expires = {}           # {lot_code: its expiry}
        pipeline = []          # (arrival week index, units, run_id; for goods coming back, their [lot_code, units])

        kept_out = False       # a partner kept a case and no run has been received since

        def receive(k):
            """Stock due at the end of week `k` goes on the shelf."""
            nonlocal shelf, kept_out, pipeline
            for _, u, rid in [x for x in pipeline if x[0] == k]:
                if isinstance(rid, str):
                    stock(rid, weeks[k] if k < len(weeks) else next(r[4] for r in runs if r[0] == rid), u)
                    kept_out = False
                else:                    # goods back from a partner: each lot takes its own units again, oldest first
                    lots_here = dict(shelf)
                    for lc, n in rid:
                        if last_week(expires[lc]) > k:      # dated out on its way back: written off, as on the shelf
                            lots_here[lc] = lots_here.get(lc, 0) + n
                    shelf = [list(x) for x in sorted(lots_here.items())]
            pipeline = [x for x in pipeline if x[0] != k]

        def issue(filled):
            """Each sale leaves the oldest lots. fct_lot_shipments holds one row a lot and order, so what an online order waited
            for joins what it had from the same lot, at the later day."""
            for x in filled:
                waited = x["channel"] not in seed_plant_stockouts.WHOLESALE and x.get("ship_date")
                left = int(x["units"])
                while left:
                    if not shelf:
                        raise RuntimeError(f"{sku} sold {left} units on {x['sold_on']} that no lot holds")
                    n = min(left, shelf[0][1])
                    at = next((i for i, (lc, _, y, _) in enumerate(issues) if lc == shelf[0][0] and x["order_id"]
                               and (y["channel"], y["order_id"]) == (x["channel"], x["order_id"])), None) if waited else None
                    if at is None:
                        issues.append((shelf[0][0], sku, x, n))
                    else:
                        issues[at] = (shelf[0][0], sku, x, issues[at][3] + n)
                    shelf[0][1] -= n
                    left -= n
                    if not shelf[0][1]:
                        shelf.pop(0)

        def make(day, done, units, reason, receive):
            rid = f"RUN-{len(runs) + 1:05d}"
            runs.append((rid, sku, None, day, done, units, reason))
            if receive:
                stock(rid, done, units)
            return rid

        def stock(rid, day, units):
            lc = f"LOT-{len(lots) + 1:05d}"
            expires[lc] = day + timedelta(days=shelf_days)
            lots.append((lc, sku, rid, day, expires[lc], units))
            shelf.append([lc, units])

        # Launch build: the stocking run before the window opens, or before a later size's first order.
        # It lasts until the first run ordered from the loop is on the shelf, with the safety days over.
        launch = sized(start - 1, start, 0, [], max(min_run[sku], ahead(start - 1, WEEK_DAYS * (lead_weeks + 1), policy.safety(weeks[start])))
                       ) or min_run[sku]
        asked, launch = launch, build or launch
        late = late_for(sku, opens)
        rid = make(opens - lead, late[1] if late else opens, launch, "launch_build", not late)
        if late:
            pipeline.append((late[0], launch, rid))
        # a stockout week too early for the run after it to be ordered in the loop: that run is ordered now, net of what
        # the shelf will hold at that week's end (a launch build or an earlier run raised to the minimum leaves stock)
        for day in sorted(d for d in ordered if d < weeks[start]):        # the no-hold plant's own, as it ordered them
            arrive, done = late_for(sku, day + lead) or (widx[day + lead], day + lead)
            pipeline.append((arrive, ordered[day], make(day, done, ordered[day], "reorder_point", False)))
        # the hold falls between the launch build's order and the opening: a stockout week it refuses may have cut that build short, so the
        # rest is ordered as the hold begins, not when the size opens a lead time too late
        owed = asked - launch - sum(u for _, u, _ in pipeline[1 if late else 0:])
        day = next((w for w in weeks if w >= on), weeks[start])
        if build and day < weeks[start] and owed > 0:
            arrive, done = late_for(sku, day + lead) or (widx[day + lead], day + lead)
            owed = max(owed, min_run[sku])
            pipeline.append((arrive, owed, make(day, done, owed, "reorder_point", False)))
        for s in [d for d in dark if d - lead_weeks < start and d + 1 < stop and weeks[d] - lead >= on]:
            left = max(0, launch + sum(u for k, u, _ in pipeline if k < s) - sum(need[start:s + 1]))
            size = sized(s, s + 1, left, [x for x in pipeline if x[0] >= s],
                         ahead(s, policy.run_cover(weeks[s]), policy.safety(weeks[s])), restock=True)
            if size:
                pipeline.append((s, size, make(weeks[s] - lead, weeks[s], size, "reorder_point", False)))

        for wi, w in list(enumerate(weeks))[start:]:
            receive(wi - 1)
            filled = by_week[wi]
            if over is not None:
                asked_for = need[wi] + over.owed(sku)
                filled = over.fill(sku, filled, sum(u for _, u in shelf), week_opens(weeks[0], wi))
                if missed := asked_for - over.owed(sku) - sum(int(x["units"]) for x in filled):
                    cut.append((wi, missed))
            issue(filled)

            for load in over.leaving(sku, w, stockout_weeks.get(sku, ())) if over is not None else ():
                gone, left = [], min(load.wanted, sum(u for _, u in shelf))
                while left:
                    n = min(left, shelf[0][1])
                    gone.append((shelf[0][0], n))
                    shelf[0][1] -= n
                    left -= n
                    if not shelf[0][1]:
                        shelf.pop(0)
                if not gone:                 # it met an empty shelf: nothing extra left the dock
                    continue
                over.left(load, sum(n for _, n in gone))
                back = week_after(weeks[0], load.back) if load.back else None
                taken.append((wi, sum(n for _, n in gone), back))
                if load.back:
                    pipeline.append((back, sum(n for _, n in gone), gone))
                    continue
                kept_out = True
                sale = next(x for x in sold if x["order_id"] == load.order)
                for lc, n in gone:
                    at = next((i for i, x in enumerate(issues) if x[0] == lc and x[2] is sale), None)
                    if at is None:
                        issues.append((lc, sku, sale, n))
                    else:
                        issues[at] = (lc, sku, sale, issues[at][3] + n)

            shelf[:] = [x for x in shelf if last_week(expires[x[0]]) > wi]      # written off: no later week can sell it
            on_hand = sum(u for _, u in shelf)
            if not on_hand and (kept_out or any(not isinstance(rid, str) for _, _, rid in pipeline)):
                over.emptied.add((sku, w))
            free = on_hand - (over.owed(sku) if over is not None else 0)      # what online orders wait for is spoken for
            incoming = sum(x[1] for x in pipeline)
            due = w + lead
            # the reorder point: what sells until a run ordered next week would be in, and the safety stock
            point = ahead(wi, WEEK_DAYS * (lead_weeks + 1), policy.safety(due))
            covered = wi + 1 + lead_weeks + math.ceil(policy.run_cover(due) / WEEK_DAYS)
            fill = (ahead(wi, WEEK_DAYS * lead_weeks + policy.run_cover(due), policy.safety(due)) - free - incoming
                    + dated_out(wi, covered, pipeline))
            # what has to be here by the week a run ordered now first serves: at nothing over, that week would end empty
            # goods coming back later than that cannot serve it, whether or not they date out
            back_late = [x for x in pipeline if x[0] > wi + lead_weeks and not isinstance(x[2], str)]
            late = sum(u for _, u, _ in back_late)
            going = dated_out(wi, wi + 1 + lead_weeks + 1, [x for x in pipeline if x not in back_late])
            short = sum(need[wi + 1:wi + lead_weeks + 2]) - free - incoming + late + going
            size = 0
            release = wi + lead_weeks in dark and wi + lead_weeks + 1 < stop   # it serves the week after a stockout week
            if wi >= stop:
                pass
            elif release or free + incoming - going < point or short >= 0:
                size = max(fill, short)
                if sku in slug_skus and date(2024, 1, 1) <= w <= date(2024, 6, 30):
                    size = int(size * 2.4)      # over-production ahead of a retailer launch that underperformed
                d = wi + lead_weeks          # the shelf ends that stockout week empty, unless a raised run left stock
                before = [x for x in pipeline if x[0] < d]
                empty = sum(need[wi + 1:d + 1]) >= free + sum(u for _, u, _ in before) - dated_out(wi, d + 1, before)
                size = sized(wi, d + 1, free, pipeline, size, restock=release and empty)
            if w < on:
                size = ordered.get(w, 0)
            if size:
                arrive, done = late_for(sku, due) or (wi + lead_weeks, due)
                rid = make(w, done, size,
                           "build_ahead" if policy.safety(due) > SAFETY_DAYS and due.month < BUILD_MONTHS[1] else "reorder_point", False)
                pipeline.append((arrive, size, rid))
                ordered_in.append((wi, arrive))
                incoming += size

            for lc, u in shelf:
                balances.append((w, lc, sku, u))
            snaps.append((w, sku, on_hand, incoming, avg_daily))

        k = len(weeks) - 1                       # an online order still waiting leaves from the next stock due
        while over is not None and over.owed(sku) and any(x[0] >= k for x in pipeline):
            receive(k)
            k += 1
            issue(over.fill(sku, [], sum(u for _, u in shelf), week_opens(weeks[0], k)))

    return runs, lots, balances, snaps, issues


def plan(bundle, invoices):
    """Due and paid dates from the bundle (plan U15): `invoices` with both filled in.

    `invoices` are fct_supplier_invoices rows with due_date and paid_date None: (invoice_id, supplier_id, run_id,
    invoice_date, None, None, invoice_type, goods, surcharge, moq_fee, credit). Nothing is drawn:
    - the due date is the invoice date plus A9.11's terms for its class (co-packers, ingredients);
    - each invoice belongs to the AP run group 9's own rule gives it, the run nearest its DPO day (A9.11);
    - at each run of the noted ledger's schedule, the invoices due by then are paid oldest first, up to the share of
      the platform's queue the ledger itself paid at that run, (due - held) / due, measured in goods, the ledger's
      own dollars (a fee is not in the ledger and rides with its invoice); an invoice that does not fit
      waits whole, with every newer one, for the next run (U18: a part-held run pays oldest first), and the room it
      left unspent goes with it: the ledger part-pays an invoice, so its queue is shorter by exactly that. The
      ledger's dated release is the run that pays them;
    - an invoice whose run falls after the schedule's last, outside the window, is paid at its run.
    - an invoice raised on a day the ledger orders from its class cash-in-advance (A10.07's release terms) is
      paid the day it is raised, outside the queue.
    Co-pack and materials invoices share the queue, as the ledger's purchases do; each is due on its class's terms.
    """
    runs = bundle.ap_schedule()
    role = {v: "co-pack " + k for k, v in COPACKER_ID.items()} | {MATERIALS_ID: "materials"}
    advance = {(d["day"], c) for d in bundle.copack_purchases()["days"] for c in d["cia"]}
    advance |= {(d["day"], "materials") for d in bundle.materials_purchases()["days"] if d["cia"]}
    last = runs[-1]["day"]
    run_of = {r[0]: bundle.ap_run(r[3]) for r in invoices}
    terms = {sid: timedelta(days=bundle.supplier_terms("ingredients" if sid == MATERIALS_ID else "co-packers"))
             for sid in role}
    amount = {r[0]: float(r[7]) for r in invoices}  # goods: seed-drawn fees in the room moved the cut (seed 12)
    queue = sorted(invoices, key=lambda r: (r[3], r[0]))
    paid = {r[0]: r[3] for r in invoices if (r[3], role.get(r[1], "")) in advance}
    queue = [r for r in queue if r[0] not in paid]
    unspent = 0.0
    for run in runs:
        due = [r[0] for r in queue if r[0] not in paid and run_of[r[0]] <= run["day"]]
        if not due:
            continue
        share = (run["due"] - run["held"]) / run["due"] if run["due"] > 0 else 1.0
        room = share * (sum(amount[i] for i in due) - unspent) + unspent
        spent = 0.0
        for i in due:
            # a run the ledger pays in full pays every invoice due; otherwise half a cent of room per invoice due, the
            # most the ledger's dollars rounded to the cent can drift from its own sums
            if run["held"] > 0 and spent + amount[i] > room + 0.005 * len(due):
                break
            paid[i] = run["day"]
            spent += amount[i]
        unspent = room - spent if run["held"] > 0 else 0.0
    for r in queue:
        if r[0] not in paid:
            if run_of[r[0]] <= last:
                raise RuntimeError(f"{r[0]} is left unpaid at the daily ledger's last AP run, {last}")
            paid[r[0]] = run_of[r[0]]
    return [r[:4] + (r[3] + terms[r[1]], paid[r[0]]) + r[6:] for r in invoices]


def bill_shares(bundle, runs, prices):
    """{(co-packer role or "materials", window year): what its bills are, times the ledger's purchases that year} (owner,
    2026-12-24, option A). A co-packer bills what this world's own lots completed that year cost. The materials supplier
    bills the rest of the year's spend, so the year's total stays the ledger's."""
    role = {v: k for k, v in COPACKER_ID.items()}
    lots, spend = defaultdict(float), defaultdict(float)
    for run in runs:
        if run[2] in role:
            lots[role[run[2]], run[4].year] += goods_billed(prices, run)
    for d in bundle.copack_purchases()["days"]:
        for r in role.values():
            spend[r, d["day"].year] += d[r] * USD_PER_M
    for d in bundle.materials_purchases()["days"]:
        spend["materials", d["day"].year] += d["materials"] * USD_PER_M
    out = {}
    for y in sorted({y for _, y in spend}):
        for r in role.values():
            out[r, y] = lots[r, y] / spend[r, y]
        moved = sum(lots[r, y] - spend[r, y] for r in role.values())
        out["materials", y] = 1 - moved / spend["materials", y]
        if out["materials", y] < 0:
            raise RuntimeError(f"{y}: the co-packed lots cost more than the ledger's whole supplier spend")
    return out


def materials_invoices(bundle, runs, first, share):
    """The materials invoices (U9, owner 2026-12-10): one per day of the noted daily ledger, its goods the ledger's
    materials purchase that day (ingredients and glass) times the year's `share` (bill_shares), to the cent, from the
    ingredient supplier. Each carries the latest in-house run completed by then. A materials bill is not an in-house lot's
    cost: the kitchen's conversion (labour, overhead) is never invoiced. Numbered on from `first`."""
    terms = timedelta(days=bundle.supplier_terms("ingredients"))
    done = sorted((r[4], r[0]) for r in runs if r[2] == MATERIALS_ID)
    inv, n = [], first
    for d in bundle.materials_purchases()["days"]:
        goods = Decimal(str(d["materials"] * USD_PER_M * share["materials", d["day"].year])).quantize(Decimal("0.01"), ROUND_HALF_UP)
        if goods <= 0:
            continue
        prior = [rid for comp, rid in done if comp <= d["day"]]
        n += 1
        inv.append((f"SINV-{n:06d}", MATERIALS_ID, prior[-1] if prior else None, d["day"], d["day"] + terms, None,
                    "materials", float(goods), 0.0, 0.0, 0.0))
    return inv


def cause_rng(sku, sched):
    """One run's invoice causes, on a stream of their own keyed by the size and the day the run was ordered (principle 11):
    a run added, dropped or resized moves no other run's causes, and no lot shipment's store."""
    return keyed_rng(INVOICE_CAUSE_SEED, sku, sched)


def store_rng(order, sku):
    """The store one order's size went to, keyed by the order's name (seed_deductions.order_names) and the size (principle 11): the
    lots a run makes decide which lot it came from, never where it went, and another account's orders decide neither. A line split across two lots goes to one store."""
    return keyed_rng(LOT_STORE_SEED, order, sku)


def copack_invoices(bundle, runs, prices, share):
    """The copack invoices (U9, owner 2026-12-10): one per co-packer per day of the noted daily ledger, its goods the
    ledger's co-pack purchase that day times the year's `share` (bill_shares), to the cent, so a year's bills are its own
    lots' cost and a bill's date is a ledger purchase day, not the day a run finished (owner, 2026-12-24). Each carries the co-packer's latest run completed by then, and
    the run-level causes (a freight surcharge, a short-ship credit) of its runs completed since its
    previous invoice; a run completing after the ledger's last day bills outside the window, and is not written.
    Each run's causes are cause_rng's own. No run is under A5.29's minimum, so no small-run fee is billed: `moq_fee`
    stays, at zero (owner, 2026-12-21)."""
    terms = timedelta(days=bundle.supplier_terms("co-packers"))
    fees = {}                                      # run id -> billed
    done = defaultdict(list)                       # co-packer -> [(completed, run id, surcharge, credit)]
    for rid, sku, sid, sched, comp, u, reason in runs:
        if sid not in COPACKER_ID.values():
            continue
        goods = goods_billed(prices, (rid, sku, sid, sched, comp, u, reason))
        rng = cause_rng(sku, sched)
        # modelled +/-2% causes
        surcharge = round(goods * rng.uniform(0.004, 0.018), 2) if rng.random() < 0.35 else 0
        credit = round(goods * rng.uniform(0.003, 0.02), 2) if rng.random() < 0.18 else 0
        done[sid].append((comp, rid, surcharge, credit))
    for sid in done:
        done[sid].sort()
    inv, n = [], 0
    for d in bundle.copack_purchases()["days"]:
        for role in ("larger", "smaller"):
            goods = Decimal(str(d[role] * USD_PER_M * share[role, d["day"].year])).quantize(Decimal("0.01"), ROUND_HALF_UP)
            if goods <= 0:
                continue
            sid = COPACKER_ID[role]
            prior = [x for x in done.get(sid, ()) if x[0] <= d["day"]]
            billed = [x for x in prior if x[1] not in fees]
            fees.update((x[1], True) for x in billed)
            s, c = (sum(col) for col in zip(*[x[2:] for x in billed])) if billed else (0, 0)
            n += 1
            inv.append((f"SINV-{n:06d}", sid, prior[-1][1] if prior else None, d["day"], d["day"] + terms, None,
                        "copack", float(goods), round(s, 2), 0, round(c, 2)))
    return inv


def main():
    prod_guard.check(DATABASE_URL)  # refuses a fly tunnel to production
    bundle = realism_bundle.load()   # verified and memo-keyed; never solves
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = False
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    print("Loading inputs from raw + staging ...")
    products, demand, shipped, ubm, outs, slug, stores, sales = load_inputs(cur)

    # sql/costing_schema.sql is applied by seed_all.py's DDL step (plan U2), so
    # schema creation happens in one place; costing is empty here.
    print("Building suppliers ...")
    sup = build_suppliers(products, bundle)
    psycopg2.extras.execute_values(cur, """
        INSERT INTO costing.dim_suppliers (supplier_id, supplier_name, supplier_type,
            product_line, payment_terms_days, terms_code, discount_pct, discount_days, onboarded_date)
        VALUES %s""", sup)
    unmapped = sorted(s for s in products if MODE.get(s) == "co" and products[s]["product_line"] not in
                      A530_COPACKER_OF_LINE)
    if unmapped or any(s not in MODE for s in products):
        raise RuntimeError(f"sizes with no A5.22 mode or A5.30 co-packer: {unmapped or sorted(set(products) - set(MODE))}")

    def supplier_of(sku):
        if MODE[sku] == "co":
            return COPACKER_ID[A530_COPACKER_OF_LINE[products[sku]["product_line"]]]
        return MATERIALS_ID

    hold = seed_plant_hold.settled()
    if bool(hold) != SLIP_HELD_RUNS:
        raise RuntimeError("the hold is not settled as costing walks it: seed_all.py runs seed_plant_calendar first")
    print("Simulating inventory ...")
    over = seed_over_ship.walk()
    runs, lots, balances, snaps, issues = simulate(products, demand, sales, outs, slug,
                                          {s: A529_MIN_RUN_UNITS[MODE[s]] for s in products},
                                          slip_windows(bundle, products) if SLIP_HELD_RUNS else None, over=over,
                                          replay=hold.replay if hold else None)
    seed_over_ship.check(over)
    seed_lot_errors.check(runs, lots, issues)
    if hold:
        seed_plant_hold.check_waited(runs, lead_weeks_of)
    runs = [(r[0], r[1], supplier_of(r[1]), r[3], r[4], r[5], r[6]) for r in runs]

    print("Building product costs ...")
    path = cost_path(bundle)
    made = bundle.constant("group9_ledger", "COST_MANUFACTURED")
    prices = bill_prices(products, shipped, path)
    cogs = cogs_by_month(issues, lots, runs, prices, {s: r[1] for s, r in hold.replay.items()} if hold else None)
    unsold = sorted(set(products) - {sku for sku, _ in cogs})
    cogs.update({(s, mo): Decimal(str(prices[s, mo])) for s in unsold for mo in months_of(s)})
    pc, months, units, freight = build_product_costs(products, shipped, ubm, path,
                                                     (FREIGHT_IN_A_JAR / made, OVERHEAD_A_JAR / made), cogs)
    psycopg2.extras.execute_values(cur, """
        INSERT INTO costing.fct_product_costs (sku, cost_period, units_basis,
            standard_cost_per_unit, ingredient_cost_per_unit, packaging_cost_per_unit,
            conversion_cost_per_unit, freight_in_cost_per_unit, overhead_per_unit,
            freight_class, density_lb_per_cuft, dims_complete, freight_penalty_per_unit)
        VALUES %s""", pc, page_size=1000)
    psycopg2.extras.execute_values(cur, """
        INSERT INTO costing.fct_production_runs (run_id, sku, supplier_id,
            scheduled_date, completed_date, units_produced, run_reason, lot_cost) VALUES %s""",
        [r + (goods_billed(prices, r),) for r in runs], page_size=1000)
    psycopg2.extras.execute_values(cur, """
        INSERT INTO costing.dim_inventory_lots (lot_code, sku, run_id, produced_date,
            expiry_date, units_produced) VALUES %s""", lots, page_size=1000)

    # A snapshot's stock is valued at what its own lots were billed, plus the month's freight and overhead.
    billed = {r[0]: goods_billed(prices, r) / r[5] for r in runs}
    lot_cost = {lc: billed[rid] for lc, _, rid, *_ in lots}
    held = defaultdict(list)
    for w, lc, sku, u in balances:
        held[w, sku].append((u, lot_cost[lc]))
    month_row = {(r[0], r[1]): r for r in pc}
    last_cost = {r[0]: r[1] for r in pc}                  # stock left when a size goes is held at its last month's cost
    snap_rows = []
    for w, sku, oh, it, dr in snaps:
        r = month_row[sku, min(month_start(w), last_cost[sku])]
        mfg = sum(u * c for u, c in held[w, sku]) / oh if oh else r[4] + r[5] + r[6]
        snap_rows.append((w, sku, oh, it, r[3], round(mfg + r[7] + r[8], 4), round(dr, 4)))
    psycopg2.extras.execute_values(cur, """
        INSERT INTO costing.fct_inventory_snapshot (snapshot_date, sku, units_on_hand,
            units_in_transit, standard_cost_at_snapshot, actual_cost_at_snapshot,
            demand_rate_units_per_day) VALUES %s""", snap_rows, page_size=5000)
    psycopg2.extras.execute_values(cur, """
        INSERT INTO costing.fct_lot_balances (snapshot_date, lot_code, sku, units_remaining)
        VALUES %s ON CONFLICT DO NOTHING""", balances, page_size=5000)

    print("Building supplier invoices ...")
    share = bill_shares(bundle, runs, prices)
    inv = copack_invoices(bundle, runs, prices, share)
    inv += materials_invoices(bundle, runs, len(inv), share)
    if PAID_DATES_FROM_LEDGER:
        inv = plan(bundle, inv)
    psycopg2.extras.execute_values(cur, """
        INSERT INTO costing.fct_supplier_invoices (invoice_id, supplier_id, run_id,
            invoice_date, due_date, paid_date, invoice_type, goods_amount,
            freight_surcharge, moq_fee, short_ship_credit) VALUES %s""", inv, page_size=1000)

    print("Writing each unit sold to its lot ...")
    stores_by_ret = defaultdict(list)
    for sid_, rid_ in stores:
        stores_by_ret[rid_].append(sid_)
    cur.execute("SELECT order_id, retailer_id, po_date FROM raw.retailer_orders ORDER BY order_id")
    names = seed_deductions.order_names((r["order_id"], r["retailer_id"], r["po_date"]) for r in cur.fetchall())
    ls = []
    for lc, sku, x, u in issues:
        st = stores_by_ret.get(x["retailer_id"]) if x["shipment_id"] else None
        ls.append((lc, x["channel"], x["order_id"], x["shipment_id"], store_rng(names[x["order_id"]], sku).choice(st) if st else None, sku, u,
                   x["sold_on"], x["ship_date"]))
    psycopg2.extras.execute_values(cur, """
        INSERT INTO costing.fct_lot_shipments (lot_code, channel, order_id, shipment_id, store_id, sku, units,
            sold_on, ship_date) VALUES %s""", ls, page_size=5000)

    conn.commit()
    for t in ("dim_suppliers", "fct_product_costs", "fct_production_runs",
              "dim_inventory_lots", "fct_lot_balances", "fct_inventory_snapshot",
              "fct_lot_shipments", "fct_supplier_invoices"):
        cur.execute(f"SELECT count(*) AS n FROM costing.{t}")
        print(f"  costing.{t:28s} {cur.fetchone()['n']:>10,}")
    cur.close(); conn.close()
    print("Done.")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    sys.path.insert(0, os.path.dirname(__file__))
    main()
