"""Seed generator for shared/cross-channel tables.

Tables generated:
  - product_master (the catalogue's SKUs)
  - truth.defect_ledger (product_master's planted defects, one row each)
  - sku_costs (30 rows, per-channel pricing)
  - retailers (6 retailers)
  - distributors (3 distributors)
  - stores (A7.04's doors, 6,827 at y3)
  - distribution_log (SKU-store authorizations)
  - price_history (wholesale price changes)
  - promotions (promotional events)

Usage:
    python generation/seed_shared.py
"""
from __future__ import annotations

import io
import psycopg2

import seed_submissions
import shelf_plan
import truth_writer
from datetime import date, timedelta

from seed_ladder import account_targets
from seed_config import (
    ALL_PRODUCTS, ALL_SKUS, CLUB_FROM, DATABASE_URL, DISCONTINUED, DISTRIBUTORS, IN_CATALOGUE_FROM, LAUNCH_SKUS, PRODUCT_LINES,
    RETAILERS, STATES_BY_REGION, WEST_OF_MISSISSIPPI, STORE_BANNERS, STORE_ACV_MUSD, STORE_ACV_A731,
    STORE_ACV_LOG_SD, EAST_SHARE, DOOR_DISTRIBUTOR, ASSORTMENT_COUNTS,
    on_sale, trade_rate, WHOLESALE_BY_YEAR, PRICE_ACCOUNT, RETAILER_BANNER, SHELF_BY_YEAR, takes,
    WINDOW_START, WINDOW_END, DEDUCTION_TYPES,
    SKU_ARCHETYPES, ARCHETYPE_DISTRIBUTION,
    init_rng, compute_defect_profile, SHARED_STREAMS,
)


def copy_rows(cur, table: str, columns: list[str], rows: list[tuple]):
    buf = io.StringIO()
    for row in rows:
        line = "\t".join("\\N" if v is None else str(v) for v in row)
        buf.write(line + "\n")
    buf.seek(0)
    cols = ", ".join(columns)
    sql = f"COPY {table} ({cols}) FROM STDIN WITH (FORMAT text, NULL '\\N')"
    cur.copy_expert(sql, buf)


def seed_product_master(cur, rng):
    cols = [
        "sku", "product_name", "product_line", "subcategory", "gtin14", "upc",
        "case_pack_qty", "unit_weight_lbs", "case_weight_lbs",
        "case_length_in", "case_width_in", "case_height_in",
        "msrp", "brand_owner", "country_of_origin", "last_updated",
        "base_product_id", "net_content_value", "net_content_uom", "equivalized_oz", "pack_format",
        "available_from", "discontinued_date",
    ]

    defect = compute_defect_profile()

    rows = []
    for p in ALL_PRODUCTS:   # the club packs and the launches last: the shared stream's 39 draws hold
        sku = p["sku"]
        dp = defect[sku]
        missing = dp["missing_fields"]

        # U9 R1 step 2: weights are A2.20's filled unit and A2.21's case with A2.23's carton; dims A2.21's case.
        # The four draws stay, values unused, so the shared stream the later seeders read does not move.
        if p in ALL_SKUS:                # the 39 drew these before; a club pack or a launch draws nothing
            for lo, hi in ((0.4, 2.0), (10, 18), (8, 14), (6, 12)):
                rng.uniform(lo, hi)
        cpq = p["case_pack_qty"]
        unit_wt = p["unit_weights"][2]
        case_wt = p["case_weight_lbs"]
        case_len, case_wid, case_ht = p["case_dims"]

        rows.append((
            sku, p["product_name"], p["product_line"],
            None if missing.get("subcategory") else p["product_line"],
            dp["gtin14"], dp["upc"], cpq,
            None if missing.get("unit_weight_lbs") else unit_wt,
            None if missing.get("case_weight_lbs") else case_wt,
            None if missing.get("case_length_in") else case_len,
            None if missing.get("case_width_in") else case_wid,
            None if missing.get("case_height_in") else case_ht,
            p["msrp"],
            None if missing.get("brand_owner") else "Cinderhaven Provisions",
            None if missing.get("country_of_origin") else "USA",
            "2025-01-15",
            p["base_product_id"], p["net_content_value"], p["net_content_uom"], p["equivalized_oz"],
            p["pack_format"], IN_CATALOGUE_FROM[sku], DISCONTINUED.get(sku),
        ))
    copy_rows(cur, "raw.product_master", cols, rows)
    print(f"  product_master: {len(rows)} rows")
    truth_writer.populate_truth(cur.connection, "defect_ledger", ("sku", "defect_type", "field_name"),
                                defect_ledger_rows(defect))
    print("  truth.defect_ledger: populated")   # never a count: the egress check keeps truth's values off stdout
    return rows


def defect_ledger_rows(defect):
    """The DEFECT_SEED profile product_master carries, one row per planted defect (spec 03:158; U9 R1 step 3): each
    wrong check digit (A2.14's share) and each field written NULL. Undated: product_master is one snapshot."""
    out = []
    for p in ALL_PRODUCTS:
        dp = defect[p["sku"]]
        if not dp["gtin_valid"]:
            out.append((p["sku"], "check_digit", "gtin14"))
        out.extend((p["sku"], "missing_field", f) for f, gone in dp["missing_fields"].items() if gone)
    return out


def seed_sku_costs(cur, rng):
    cols = [
        "sku", "cogs_per_unit", "landed_cost_per_unit", "wholesale_price",
        "wholesale_walmart", "wholesale_costco", "wholesale_whole_foods",
        "wholesale_sprouts", "wholesale_regional",
        "wholesale_unfi", "wholesale_kehe", "wholesale_dtc",
        "trade_spend_pct_walmart", "trade_spend_pct_costco",
        "trade_spend_pct_whole_foods", "trade_spend_pct_sprouts",
        "trade_spend_pct_kroger", "trade_spend_pct_regional",
        "trade_spend_pct_unfi", "trade_spend_pct_kehe", "trade_spend_pct_dtc",
    ]
    import realism_bundle
    bundle = realism_bundle.load()   # A3.01: landed over manufactured, freight-in and overhead on top
    uplift = bundle.constant("group9_ledger", "COST_12") / bundle.constant("group9_ledger", "COST_MANUFACTURED")
    rows = []
    for p in ALL_PRODUCTS:
        cogs = p["cogs_per_unit"]
        landed = round(cogs * uplift, 2)
        # U9 R2: A3.04's list in effect at window end (y3), by account; wholesale_price is the natural list (WF's)
        y3 = {a: WHOLESALE_BY_YEAR[(p["sku"], k, 2)] if takes(a, p) else None for a, k in PRICE_ACCOUNT.items()}
        club = p["pack_format"] == "club"      # sold to Costco alone: no list elsewhere, none on the own site
        rows.append((
            p["sku"], cogs, landed, y3["RET-COSTCO" if club else "RET-WHOLEFOODS"],
            y3["RET-WALMART"], y3["RET-COSTCO"], y3["RET-WHOLEFOODS"], y3["RET-SPROUTS"], y3["RET-REGIONAL"],
            y3["DIST-UNFI"], y3["DIST-KEHE"], None if club else p["msrp"],   # DTC sells at MSRP, the natural shelf (A3.18)
            # A11.29's card in effect at window end (y3), as the wholesale columns are A3.04's y3 list
            *(round(trade_rate(k, 2), 6) for k in ("walmart", "costco", "whole_foods", "sprouts", "kroger",
                                                   "regional", "unfi", "kehe", "dtc")),
        ))
    copy_rows(cur, "raw.sku_costs", cols, rows)
    print(f"  sku_costs: {len(rows)} rows")


def seed_retailers(cur):
    cols = ["retailer_id", "name", "dispute_portal_name", "dispute_portal_url", "dispute_method", "notes",
            "banner_type"]
    rows = [(r["retailer_id"], r["name"], r["dispute_portal_name"],
             r["dispute_portal_url"], r["dispute_method"], None, r["banner_type"]) for r in RETAILERS]
    copy_rows(cur, "raw.retailers", cols, rows)
    print(f"  retailers: {len(rows)} rows")


def seed_distributors(cur):
    cols = ["distributor_id", "name", "type", "margin_pct", "payment_terms_days", "banner_type"]
    rows = [(d["distributor_id"], d["name"], d["type"], d["margin_pct"],
             d["payment_terms_days"], d["banner_type"]) for d in DISTRIBUTORS]
    copy_rows(cur, "raw.distributors", cols, rows)
    print(f"  distributors: {len(rows)} rows")


YEAR_STARTS = [date(WINDOW_START.year + t, 1, 1) for t in range(3)]   # window years y1, y2, y3


def _largest_remainder(shares: dict, total: int) -> dict:
    raw = {k: v * total / sum(shares.values()) for k, v in shares.items()}
    out = {k: int(v) for k, v in raw.items()}
    for k in sorted(raw, key=lambda k: (out[k] - raw[k], k))[:total - sum(out.values())]:
        out[k] += 1
    return out


def store_plan(bundle) -> list[dict]:
    """A7.04's doors as store records, before ACV: banner, entry year, distributor, east or west (A7.22).

    A store's entry year is the first year its banner's plan reaches its index. Footprint "east" banners sit wholly
    east of the Mississippi, Sprouts half each; the national banners' east doors are solved by year so the window's
    east share is EAST_SHARE, new doors east in proportion to each banner's new doors."""
    doors = bundle.constant("group10_floors", "A704_DOORS")
    share = bundle.constant("group10_floors", "SHARE")
    leg = [float(x) for x in bundle.constant("group10_floors", "wf_leg_share")()]
    plan = []
    for b, (rid, chain, fmt, fp) in STORE_BANNERS.items():
        for i in range(doors[b][2]):
            t = next(t for t in range(3) if i < doors[b][t])
            plan.append(dict(banner=b, retailer_id=rid, chain_name=chain, retail_format=fmt, footprint=fp, entry=t,
                             idx=i))
    # independents' distributor: by entry year, each distributor's non-Whole-Foods dollars (A5.38, A7.30)
    for t in range(3):
        new = [r for r in plan if r["banner"] == "independents" and r["entry"] == t]
        flow = {"UNFI": share["UNFI"][t] * (1 - leg[t]), "KeHE": share["KeHE"][t], "DPI": share["DPI"][t]}
        n = _largest_remainder({k: v for k, v in flow.items() if v > 0}, len(new))
        it = iter(new)
        for k in sorted(n):
            for _ in range(n[k]):
                next(it)["distributor_id"] = DOOR_DISTRIBUTOR[k]
    # A7.22: east or west
    east_nat_prev = 0
    for t in range(3):
        live = [r for r in plan if r["entry"] <= t]
        fixed = sum(1 for r in live if r["footprint"] == "east")
        split = [r for r in plan if r["footprint"] == "split" and r["entry"] == t]
        for j, r in enumerate(split):
            r["east"] = j % 2 == 0
        for r in plan:
            if r["footprint"] == "east":
                r["east"] = True
        fixed += sum(1 for r in live if r["footprint"] == "split" and r["east"])
        want = round(EAST_SHARE[t] * len(live)) - fixed - east_nat_prev
        new_nat = [r for r in plan if r["footprint"] == "national" and r["entry"] == t]
        if not 0 <= want <= len(new_nat):
            raise RuntimeError(f"A7.22's east share in year {t + 1} needs {want} of {len(new_nat)} new national doors")
        by_b = {}
        for r in new_nat:
            by_b.setdefault(r["banner"], []).append(r)
        n = _largest_remainder({b: len(v) for b, v in by_b.items()}, want) if want else {b: 0 for b in by_b}
        for b, rows in by_b.items():
            for j, r in enumerate(rows):
                r["east"] = j < n[b]
        east_nat_prev += want
    return plan


def seed_stores(cur, rng):
    """A7.04's doors (U9 origin-R5): geography per A7.22, ACV per A7.01 / A7.31 (log-normal, mean at the level,
    log-sd 0.35), volume_tier the ACV quartile within the banner, retail_format by banner (N4)."""
    import math
    import realism_bundle
    bundle = realism_bundle.load()
    level = dict(STORE_ACV_MUSD, **STORE_ACV_A731)
    level["Walmart"] = bundle.constant("group10_floors", "supercenter_acv")()
    level["Sprouts"] = bundle.constant("group10_floors", "A701_WALMART")["sprouts"]   # A7.01's Sprouts box
    region_of = {st: reg for reg, sts in STATES_BY_REGION.items() for st in sts}
    footprint_states = {
        "Kroger": [s_ for s_ in STATES_BY_REGION["Midwest"] + STATES_BY_REGION["Southeast"]
                   if s_ not in WEST_OF_MISSISSIPPI],
        "WF": STATES_BY_REGION["Northeast"] + STATES_BY_REGION["Southeast"],
        "Regional": STATES_BY_REGION["Northeast"],
        "Sprouts": STATES_BY_REGION["Southwest"] + STATES_BY_REGION["Southeast"],
    }
    every = [s_ for sts in STATES_BY_REGION.values() for s_ in sts]
    plan = store_plan(bundle)
    for r in plan:
        pool = [s_ for s_ in footprint_states.get(r["banner"], every)
                if (s_ not in WEST_OF_MISSISSIPPI) == r["east"]]
        r["state"] = rng.choice(pool)
        r["region"] = region_of[r["state"]]
        mu = math.log(level[r["banner"]]) - STORE_ACV_LOG_SD ** 2 / 2
        r["acv"] = round(rng.lognormvariate(mu, STORE_ACV_LOG_SD), 2)
    for b in STORE_BANNERS:
        rows = sorted((r for r in plan if r["banner"] == b), key=lambda r: r["acv"])
        q = len(rows) // 4
        for j, r in enumerate(rows):
            r["volume_tier"] = "low" if j < q else ("high" if j >= len(rows) - q else "medium")
    prefix = {b: (rid or "IND") for b, (rid, *_x) in STORE_BANNERS.items()}
    cols = ["store_id", "retailer_id", "distributor_id", "chain_name", "region", "state", "volume_tier",
            "retail_format", "acv_musd"]
    out = []
    for r in plan:
        r["store_id"] = f"{prefix[r['banner']]}-S{r['idx'] + 1:04d}"
        out.append((r["store_id"], r["retailer_id"], r.get("distributor_id"), r["chain_name"], r["region"],
                    r["state"], r["volume_tier"], r["retail_format"], f"{r['acv']:.2f}"))
    copy_rows(cur, "raw.stores", cols, out)
    print(f"  stores: {len(out)} rows")
    return plan


def seed_distribution_log(cur, rng, stores):
    """Who lists what, and when (R4): a banner door follows its chain's dated list (shelf_plan.chain_shelf), an independent its
    own drawn set with the launches it takes (door_shelves). A size that leaves closes its row that day. A door entering in a
    later year starts at A7.08's ramp: entry dates spread evenly so the door's mean live share of its first year is the ramp."""
    import realism_bundle
    ramp = realism_bundle.load().constant("group10_floors", "A708_RAMP")
    weight = {p["sku"]: ARCHETYPE_DISTRIBUTION[SKU_ARCHETYPES[p["sku"]]] for p in ALL_SKUS}
    cols = ["sku", "store_id", "authorized_date", "deauthorized_date"]
    rows = []
    by_entry = {}
    for st in stores:
        by_entry.setdefault((st["banner"], st["entry"]), []).append(st)
    for (b, t), group in sorted(by_entry.items()):
        r = ramp.get(b, [1.0, 1.0, 1.0])[t]  # mirror-exempt: a banner with no ramp enters whole; A9.13's spring days print the same three ones
        span = 2 * (1 - r) * 364          # uniform over [0, span) days has mean live share r
        for j, st in enumerate(group):
            st["start"] = YEAR_STARTS[t] + timedelta(days=int(span * (j + 0.5) / len(group)))
    doors = []
    for st in stores:
        b = st["banner"]
        if b == "Costco":                   # its doors open on the day its packs exist: three quarters of y3, A7.08's 0.75
            st["start"] = CLUB_FROM
        if b == "independents":
            pool, order = sorted(weight), []
            for _ in range(max(ASSORTMENT_COUNTS[b])):
                pick = rng.choices(pool, weights=[weight[x] for x in pool])[0]
                pool.remove(pick)
                order.append(pick)
            doors.append({k: st[k] for k in ("store_id", "start", "entry")} | {"order": order, "counts": ASSORTMENT_COUNTS[b]})
            continue
        for sku, since, gone, _why in shelf_plan.chain_shelf(b):
            if gone is None or gone > st["start"]:
                rows.append((sku, st["store_id"], max(since, st["start"]), gone))
    rows += [row[:4] for row in shelf_plan.door_shelves(doors)]
    copy_rows(cur, "raw.distribution_log", cols, rows)
    print(f"  distribution_log: {len(rows)} rows, {sum(r[3] is not None for r in rows)} closed")


def seed_submissions_log(cur):
    """The submissions the listings come from (N21)."""
    heads, lines = seed_submissions.submissions()
    copy_rows(cur, "raw.item_submissions", seed_submissions.SUBMISSION_COLUMNS, heads)
    copy_rows(cur, "raw.item_submission_lines", seed_submissions.LINE_COLUMNS, lines)
    print(f"  item_submissions: {len(heads)} rows, {len(lines)} lines")


def seed_price_history(cur, rng):
    """U9 R2: A3.04's list by retailer and A3.08's everyday shelf at its banner, one row a window year from 1 January
    (A3.22's increases). Costco's single sizes carry no shelf: Costco shelves only its club packs (A7.26). The rng
    is the shared stream's slot and makes no draw (the random change it drove retires)."""
    cols = ["sku", "retailer_id", "effective_date", "wholesale_price", "shelf_price"]
    rows = []
    for p in ALL_PRODUCTS:
        for ret in RETAILERS:
            rid = ret["retailer_id"]
            if not takes(rid, p):
                continue
            for t in range(p["available_from"].year - WINDOW_START.year, 3):
                start = max(WINDOW_START.replace(year=WINDOW_START.year + t), p["available_from"])
                if not on_sale(p, start):
                    continue
                rows.append((p["sku"], rid, str(start), WHOLESALE_BY_YEAR[(p["sku"], PRICE_ACCOUNT[rid], t)],
                             SHELF_BY_YEAR.get((p["sku"], RETAILER_BANNER[rid], t))))
    copy_rows(cur, "raw.price_history", cols, rows)
    print(f"  price_history: {len(rows)} rows")


def carriers(sku: str, day) -> list[str]:
    """The retailers with the size on their list on `day`, at a chain with doors that year."""
    return [r["retailer_id"] for r in RETAILERS if day.year in account_targets(r["retailer_id"])
            and any(s == sku and since <= day and (gone is None or day < gone)
                    for s, since, gone, _why in shelf_plan.chain_shelf(RETAILER_BANNER[r["retailer_id"]]))]


def seed_promotions(cur, rng):
    """One to four a size, each at a chain that carries the size when it starts (DECISIONS 2026-12-20: a promotion at a chain
    that never stocked the size charged its cost to the little the size sold elsewhere). U11 rebuilds the table."""
    cols = ["promo_id", "sku", "retailer_id", "start_week", "end_week",
            "discount_depth_pct", "promo_type", "promo_cost", "funding_mechanism"]
    promo_types = ["TPR", "BOGO", "endcap", "ad_circular", "digital_coupon"]
    funding = ["scan_based", "off_invoice", "billback", "MCB"]
    rows = []
    promo_num = 0
    for p in ALL_SKUS + LAUNCH_SKUS:
        n_promos = rng.randint(1, 4)
        for _ in range(n_promos):
            promo_num += 1
            pick = rng.random()
            start_offset = rng.randint(0, 650)
            start = WINDOW_START + timedelta(days=start_offset)
            start = start - timedelta(days=start.weekday())  # align to Monday
            at = carriers(p["sku"], max(start, WINDOW_START))
            dur_weeks = rng.choice([1, 2, 2, 4, 4])
            end = start + timedelta(weeks=dur_weeks) - timedelta(days=1)
            if end > WINDOW_END or not at:
                continue
            depth = round(rng.uniform(0.05, 0.30), 4)
            cost = round(rng.uniform(200, 5000), 2)
            rows.append((
                f"PROMO-{promo_num:04d}", p["sku"], at[int(pick * len(at))],
                str(start), str(end), depth,
                rng.choice(promo_types), cost, rng.choice(funding),
            ))
    copy_rows(cur, "raw.promotions", cols, rows)
    print(f"  promotions: {len(rows)} rows")


def seed_retailer_rules(cur, rng):
    cols = ["retailer_id", "deduction_type", "dispute_window_days", "auto_deduct",
            "evidence_required", "typical_recovery_rate", "notes"]
    rows = []
    for ret in RETAILERS:
        for dt in DEDUCTION_TYPES:
            window = rng.choice([30, 45, 60, 90])
            auto = rng.random() < 0.3
            recovery = round(rng.uniform(0.15, 0.75), 4)
            evidence = rng.choice(["BOL + POD", "invoice + ASN", "pack photo", "price confirmation", "all"])
            rows.append((ret["retailer_id"], dt, window, auto, evidence, recovery, None))
    copy_rows(cur, "raw.retailer_rules", cols, rows)
    print(f"  retailer_rules: {len(rows)} rows")


def seed_retailer_requirements(cur, rng):
    cols = ["retailer_id", "field", "required", "notes"]
    fields = ["gtin14", "upc", "brand_owner", "country_of_origin", "unit_weight",
              "case_dimensions", "serving_size", "allergen_statement", "nutrition_facts",
              "product_image", "sds_sheet"]
    rows = []
    for ret in RETAILERS:
        for f in fields:
            req = rng.random() < 0.7
            rows.append((ret["retailer_id"], f, req, None))
    copy_rows(cur, "raw.retailer_requirements", cols, rows)
    print(f"  retailer_requirements: {len(rows)} rows")


def seed_retailer_deduction_codes(cur, rng):
    cols = ["code_id", "retailer_id", "code", "name", "deduction_type", "is_published"]
    code_names = {
        "short_ship": ["Short Ship", "Quantity Variance", "Under-delivery"],
        "promo_billback": ["Promo Billback", "Ad Allowance", "Scan Rebate"],
        "slotting": ["Slotting Fee", "New Item Fee", "Shelf Placement"],
        "late_otif": ["Late Delivery", "MABD Violation", "Appointment Miss"],
        "label_pallet_asn": ["Label Non-Compliance", "Pallet Violation", "ASN Missing or Late"],
        "spoilage_shortdated": ["Spoilage", "Short Date", "Expired Product"],
        "damaged_unsaleables": ["Damaged Goods", "Transit Damage", "Warehouse Damage"],
        "receiving_miscount": ["Receiving Variance", "Count Discrepancy"],
        "post_audit": ["Post-Audit Claim", "Prior-Period Adjustment"],
        "overage": ["Overage", "Unauthorized Overage"],
        "other": ["Miscellaneous", "Unspecified Adjustment"],
        "pricing_error": ["Pricing Variance", "Invoice Mismatch", "Cost Discrepancy"],
    }
    rows = []
    code_num = 0
    for ret in RETAILERS:
        for dt, names in code_names.items():
            n_codes = rng.randint(1, len(names))
            for name in rng.sample(names, n_codes):
                code_num += 1
                code = f"{ret['retailer_id'][-3:]}-{dt[:3].upper()}-{code_num:03d}"
                rows.append((
                    f"DC-{code_num:04d}", ret["retailer_id"], code,
                    name, dt, rng.random() < 0.8,
                ))
    copy_rows(cur, "raw.retailer_deduction_codes", cols, rows)
    print(f"  retailer_deduction_codes: {len(rows)} rows")
    return rows


def seed_retailer_edi_requirements(cur, rng):
    cols = ["retailer_id", "category", "requirement", "penalty_if_violated",
            "is_verified", "source_url"]
    categories = {
        "ASN": ["Must send ASN within 24hrs of ship", "ASN must include SSCC-18", "PO number required on ASN"],
        "Label": ["GS1-128 label required", "SSCC barcode on each pallet", "Retailer-specific label template"],
        "Routing": ["Must use approved carriers", "Appointment scheduling required", "MABD compliance"],
        "Documentation": ["BOL must accompany shipment", "Packing list required", "Certificate of insurance"],
    }
    penalties = ["$500 per violation", "$250 chargeback", "shipment refused", "vendor scorecard impact", None]
    rows = []
    for ret in RETAILERS:
        for cat, reqs in categories.items():
            for req in reqs:
                if rng.random() < 0.7:
                    rows.append((
                        ret["retailer_id"], cat, req,
                        rng.choice(penalties), rng.random() < 0.6, None,
                    ))
    copy_rows(cur, "raw.retailer_edi_requirements", cols, rows)
    print(f"  retailer_edi_requirements: {len(rows)} rows")


def main():
    print("Connecting to Postgres...")
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = False
    cur = conn.cursor()

    # U9 R1 step 3d: each mechanism draws on its own stream (seed_config.SHARED_STREAMS), so a catalogue change moves
    # only the tables that read the catalogue. product_master keeps SEED's stream.
    rng = {name: init_rng(seed) for name, seed in SHARED_STREAMS.items()}

    print("\nSeeding shared tables:")
    seed_product_master(cur, rng["product_master"])
    seed_sku_costs(cur, rng["sku_costs"])
    seed_retailers(cur)
    seed_distributors(cur)
    stores = seed_stores(cur, rng["stores"])

    print("\nSeeding retailer reference tables:")
    seed_retailer_rules(cur, rng["retailer_rules"])
    seed_retailer_requirements(cur, rng["retailer_requirements"])
    deduction_codes = seed_retailer_deduction_codes(cur, rng["deduction_codes"])
    seed_retailer_edi_requirements(cur, rng["edi_requirements"])

    print("\nSeeding shared cross-channel tables:")
    seed_distribution_log(cur, rng["distribution_log"], stores)
    seed_submissions_log(cur)
    seed_price_history(cur, rng["price_history"])
    seed_promotions(cur, rng["promotions"])

    conn.commit()
    print("\nShared tables committed.")
    cur.close()
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
