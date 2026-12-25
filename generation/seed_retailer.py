"""Seed generator for the retailer pipeline.

Tables generated (50 SKUs, 3-year window):
  - retailer_orders (~46,000 orders)
  - retailer_order_lines (~185,000 lines)
  - retailer_shipments (~46,000) + retailer_shipment_lines (~189,000)
  - retailer_receipt_lines (~189,000)
  - retailer_remittances (~220)
  - retailer_deductions (~20,000 — legacy stream + event-driven short/late)
  - retailer_disputes (~4,200)
  - retailer_dispute_evidence (~12,600)
  - retailer_chargebacks (~5,500 — Path A data-defect + event-driven)
  - retailer_post_audit_claims (~230)
  - retailer_pack_records (~46,000)

Requires seed_shared.py to have been run first (retailers, products, stores exist).

Usage:
    python generation/seed_retailer.py
"""
from __future__ import annotations

import io
import math
import psycopg2
import psycopg2.extras
from datetime import date, timedelta

import realism_bundle
import seed_plant_stockouts
import seed_deductions
import seed_over_settlement
import seed_payment_carry
import seed_payment_days
import seed_po_revisions as po
import seed_small_accounts
import seed_submissions
from seed_config import (
    ALL_PRODUCTS, ALL_SKUS, DATABASE_URL, LAUNCH_SKUS, on_sale, RETAILERS, CARRIERS,
    DISPUTE_OUTCOMES, DISPUTE_WINDOW_DAYS, EVIDENCE_TYPES, QUARTERS_PER_YEAR, quarter_start,
    WINDOW_START, WINDOW_END, init_rng, compute_defect_profile,
    DEFECT_SEED,
    FULFILLMENT_SEED,
    RECEIVING_DISCREPANCY_RATE,
    RECEIVING_DISCREPANCY_MIX,
    RETAILER_OTIF_WINDOW_DAYS, EVIDENCE_DQ_STRONG_MIN,
    SHORT_SHIP_CB_ASSESS_BASE, CB_AUTO_DEDUCT_LIFT, SHORT_SHIP_CB_RATE,
    LATE_CB_ASSESS, LATE_CB_RATE, RECEIVING_CB_ASSESS,
    RECEIVING_CB_FEE_MULT, CHARGEBACK_CLAMP,
    SHORT_SHIP_DED_ASSESS, SHORT_SHIP_DED_RATE, SHORT_SHIP_DED_CLAMP,
    LATE_DED_ASSESS, LATE_DED_RATE, LATE_DED_CLAMP,
                    trade_rate, REMITTANCE_RESIDUAL_TARGET, REMITTANCE_SEED,
    wholesale_price, WHOLESALE_BY_YEAR, PRICE_ACCOUNT,
)
from seed_ladder import CENTS, PERCENT, SHARE_ACCOUNT, account_targets, cents
from seed_orders import TRANSIT, wholesale_orders
from truth_writer import populate_truth


COPY_CHUNK_SIZE = 50_000
#: the old draw's types; all but seed_deductions.KEPT are drawn and dropped
OLD_TYPES = ("short_ship", "promo_billback", "slotting", "late_delivery", "label_fine", "pallet_fine", "spoilage",
             "damaged", "pricing_error")
ASN_SEED = 995                  # U10: ship notices' own stream
STALE_PRICE_SEED = 980          # U9 R2: the own-file stale price's own stream
A604_PRICE_FILE_DRIFT = 0.02    # A6.04: the system's price-file drift, per SKU-quarter
A612_PRICING_AT_ORDER = 0.05    # A6.12: cost_if_caught for a pricing error caught at order
LEDGER_COLUMNS = ["row_class", "occurred_date", "actor", "actor_detail", "error_type", "entity_type", "entity_id",
                  "magnitude", "expected_cost", "detected_date", "resolution", "error_event_id", "preventable_by",
                  "cost_if_caught", "benchmark_detection_rate"]


def _quarter(day) -> int:
    return (day.month - 1) // 3 + 1


def stale_cells() -> set:
    """The (sku, year, quarter) cells whose own price file is stale (stale_price_own_file), on their own stream."""
    rng = init_rng(STALE_PRICE_SEED)
    cells = [(p["sku"], y, q) for p in ALL_SKUS + LAUNCH_SKUS for y in range(WINDOW_START.year, WINDOW_START.year + 3)
             for q in range(1, 5) if on_sale(p, quarter_start((y - WINDOW_START.year) * QUARTERS_PER_YEAR + q - 1))]
    since = {p["sku"]: p["available_from"].year for p in ALL_PRODUCTS}
    eligible = [c for c in cells if c[1] > since[c[0]]]          # a size has no old list in its first year
    return set(rng.sample(eligible, round(A604_PRICE_FILE_DRIFT * len(cells))))


def invoiced_price(account_id, sku, day, drift) -> float:
    """The list price in effect, or last year's where the brand's own file is stale and lower."""
    price = wholesale_price(account_id, sku, day)
    if (sku, day.year, _quarter(day)) in drift:
        return min(price, WHOLESALE_BY_YEAR[(sku, PRICE_ACCOUNT[account_id], day.year - WINDOW_START.year - 1)])
    return price


def stale_price_own_file(orders, lines):
    """U9 R2: A6.04's system price-file drift, the own-file stale price (owner, 2026-12-02).

    round(2% x the window's SKU-quarters) SKU-quarters are drawn among y2's and y3's, the quarters that have a
    superseded list (A3.22 raises it each 1 January; y1 has none on file). In a drifted SKU-quarter the brand's own
    price file still holds last year's list: every retailer line for that SKU on a PO dated in the quarter is
    invoiced at its account's previous-year price. The brand underbills itself, so no deduction follows; each line
    is one truth.injection_ledger row keyed order|SKU, undetected, preventable by price-book governance (A6.26's map,
    A6.13's rate). Returns (orders, lines, ledger rows)."""
    detection = realism_bundle.load().constant("group10_floors", "A613_RATE")["price_book_governance"]
    drift = stale_cells()
    po = {o[0]: (o[1], date.fromisoformat(o[3])) for o in orders}
    delta, out, ledger = {}, [], []
    for order_id, sku, units, price, total in lines:
        rid, day = po[order_id]
        if units and (sku, day.year, _quarter(day)) in drift:   # a cancelled line underbills nothing; a 2026 PO is no window-year quarter
            old = WHOLESALE_BY_YEAR[(sku, PRICE_ACCOUNT[rid], day.year - WINDOW_START.year - 1)]
            if old < price:
                short = round((price - old) * units, 2)
                delta[order_id] = delta.get(order_id, 0.0) + short
                ledger.append(("injected_error", day, "system", "brand price file", "stale_price_own_file",
                               "retailer_order_line", f"{order_id}|{sku}", round(price - old, 4), short, None,
                               "undetected", None, "price_book_governance", A612_PRICING_AT_ORDER, detection))
                price, total = old, round(units * old, 2)
        out.append((order_id, sku, units, price, total))
    orders = [o[:6] + (round(o[6] - delta[o[0]], 2),) if o[0] in delta else o for o in orders]
    return orders, out, ledger

def copy_rows(cur, table: str, columns: list[str], rows: list[tuple]):
    cols = ", ".join(columns)
    sql = f"COPY {table} ({cols}) FROM STDIN WITH (FORMAT text, NULL '\\N')"
    for start in range(0, len(rows), COPY_CHUNK_SIZE):
        chunk = rows[start:start + COPY_CHUNK_SIZE]
        buf = io.StringIO()
        for row in chunk:
            line = "\t".join("\\N" if v is None else str(v) for v in row)
            buf.write(line + "\n")
        buf.seek(0)
        cur.copy_expert(sql, buf)


# retailer_id -> seed_config key (fill targets, mixes, transit profiles)
RETAILER_KEY = {
    "RET-WALMART": "walmart",
    "RET-COSTCO": "costco",
    "RET-WHOLEFOODS": "whole_foods",
    "RET-SPROUTS": "sprouts",
    "RET-KROGER": "kroger",
    "RET-REGIONAL": "regional",
}

ACCOUNT_OF_KEY = {key: SHARE_ACCOUNT[rid] for rid, key in RETAILER_KEY.items()}

# U9 R1 step 2: a shipment's pallets are A2.07's, per SKU on the receiving channel (Walmart's loaded cap, the club
# limits, grocery's height), with A2.22's central tare and A2.23's central carton: each line's cases fill a share of
# one pallet, and a shipment takes the shares' sum rounded up. Replaces units // 48.
PALLET_CHANNEL = {"walmart": "walmart", "costco": "club"}   # every other banner ships on grocery's limits
_PALLET_OF = {p["sku"]: (p["case_pack_qty"], p["pallet"]) for p in ALL_PRODUCTS}


def pallets_for(retailer_key, line_rows):
    """Pallets for one shipment: sum over lines of cases / (Ti x Hi) on the channel, rounded up; at least one."""
    channel = PALLET_CHANNEL.get(retailer_key, "grocery")
    load = 0.0
    for sku, _units, shipped, _reason in line_rows:
        pack, pallet = _PALLET_OF[sku]
        ti, hi = pallet[channel]
        load += math.ceil(shipped / pack) / (ti * hi)
    return max(1, math.ceil(load - 1e-9))


def generate_orders_and_lines(rng, plan):
    """Retailer orders and their lines from seed_po_revisions, [(account, Order)] in date order, at their current units:
    a cancelled line stays, at none. Each account's invoiced
    dollars by year are A1.01's ladder through A5.38's shares (U13): the underbilled lines stale_price_own_file reprices
    count at the price they are invoiced at."""
    orders, lines = [], []
    for num, (rid, o) in enumerate(plan, 1):
        order_id = f"RO-{num:06d}"
        rows = []
        for ln in o.lines:
            unit_price = wholesale_price(rid, ln.sku, o.day)   # A3.04 (R2)
            rows.append((order_id, ln.sku, ln.current, unit_price, round(ln.current * unit_price, 2)))
        rng.randint(1, 5)   # the retired requested-ship draw, kept so this stream moves nothing after it
        orders.append((order_id, rid, f"PO-{rid[-3:]}-{num:06d}", str(o.day), str(o.requested),
                       sum(r[2] for r in rows), round(sum(r[4] for r in rows), 2)))
        lines.extend(rows)
    return orders, lines


# the carriers whose proof of delivery is an LTL one (seed_disputes)
LTL_CARRIERS = ("LTL Freight", "R+L Carriers")


def generate_shipments(rng, orders, lives, fill_rng, defect, eligible_share):
    """One shipment per order, shorted per-line by the causal model.

    `lives` holds each order's seed_po_revisions.Order, which sets its ship and delivery dates. A cancelled order or line
    is drawn like any other, at the units it held, and marked: the caller drops it once every draw on it is made, so a
    cancel moves no other order's fill or receipt. Lines are (shipment, sku, units, shipped, reason, cancelled, drawn);
    `drawn` is what the line would have shipped had nothing been cancelled or out, and sizes its receipt's draws.

    Main-rng draw count and order are preserved EXACTLY — the legacy
    delivery offset is still drawn (then discarded) — so every generator
    after this one (remittances, deductions, disputes, evidence,
    chargebacks, post-audit claims, pack records) sees an unchanged
    stream and reproduces byte-identically. All fulfillment randomness
    rides isolated streams: fill_rng = Random(FULFILLMENT_SEED) for
    shortfall allocation, seed_po_revisions' for the dates.
    """
    shipments = []
    shipment_lines = []
    key_by_shipment = {}
    late, never = (p / PERCENT for p in realism_bundle.load().constant("group10_floors", "A434_ASN"))
    asn_rng = init_rng(ASN_SEED)

    for i, (order, o) in enumerate(zip(orders, lives)):
        order_id = order[0]
        retailer_key = RETAILER_KEY[order[1]]

        # -- main-stream draws: identical count and order to the legacy
        # generator. The delivery offset is a dummy draw: delivery now
        # comes from the PO's life (same pattern as generate_chargebacks'
        # dummy draws).
        rng.randint(1, 7)
        carrier = rng.choice(CARRIERS)
        if rng.random() < 0.85:  # the retired ship-notice draws, kept so this stream moves nothing after it
            rng.random()
        notice = asn_rng.random()   # A5.19's 6% of shipments fail, split by A4.34: never sent, or sent late
        asn_sent = notice >= never
        asn_late = asn_sent and notice < never + late

        # -- fulfillment (U10, A5.21): a line ships none of a size that is out at the plant in its PO date's week, and
        # all of it otherwise. That is the only fill failure written here; its reason is A5.10's split of
        # the plant's causes, one fill_rng draw a line, short or not, so a week the calendar
        # honours or refuses moves no other line's reason, and no other line's receipt.
        order_line_rows = []
        for ln in o.lines:
            sku, units, cause = ln.sku, ln.planned, seed_plant_stockouts.reason(fill_rng)
            out = seed_plant_stockouts.out(sku, o.day)
            order_line_rows.append([sku, units, 0 if out else units, cause if out else None, ln.cancelled, ln.placed])
        live = [l for l in order_line_rows if not l[4]]

        units_shipped = sum(l[2] for l in live)

        shipment_id = f"RS-{i+1:06d}"
        key_by_shipment[shipment_id] = retailer_key
        pallets = pallets_for(retailer_key, [l[:4] for l in live])

        shipments.append((
            shipment_id, order_id, str(o.ship),
            str(o.arrives) if o.arrives <= WINDOW_END else None,
            carrier, f"BOL-{i+1:06d}",
            units_shipped, pallets, asn_sent, asn_late,
        ))
        for sku, units, shipped, reason, cancelled, drawn in order_line_rows:
            shipment_lines.append((shipment_id, sku, units, shipped, reason, cancelled, drawn))

    return shipments, shipment_lines, key_by_shipment


def generate_receipt_lines(receipt_rng, shipment_lines, key_by_shipment):
    """What the retailer reports receiving, per shipment line (§1.5). The draws follow each line's `drawn` units, so
    neither a cancel, the units it hands on nor a stockout moves a later line's receipt.

    Rides its own stream (Random(FULFILLMENT_SEED+1)) so later changes to
    shipment generation cannot shift receiving outcomes. A line that
    shipped nothing receives zero with no discrepancy, whatever was
    drawn: nothing arrived at the dock to miscount.
    """
    rows = []
    for shipment_id, sku, _units_ordered, units_shipped, _reason, _cancelled, drawn in shipment_lines:
        key = key_by_shipment[shipment_id]
        if receipt_rng.random() >= RECEIVING_DISCREPANCY_RATE[key]:
            rows.append((shipment_id, sku, units_shipped, None))
            continue
        mix = RECEIVING_DISCREPANCY_MIX.get(key, RECEIVING_DISCREPANCY_MIX["default"])
        reasons = list(mix.keys())
        reason = receipt_rng.choices(reasons, weights=[mix[r] for r in reasons])[0]
        if reason == "carrier_damage":
            missing = max(1, math.ceil(units_shipped * receipt_rng.uniform(0.05, 0.25)))
        elif reason == "receiving_miscount":
            missing = receipt_rng.randint(1, max(1, drawn // 10))
        else:  # quality_rejection
            missing = max(1, math.ceil(units_shipped * receipt_rng.uniform(0.10, 0.40)))
        rows.append((shipment_id, sku, max(0, units_shipped - missing), reason if units_shipped else None))
    return rows


def generate_remittances(rng, orders, billed, shipped):
    """Group orders into monthly remittances per retailer, paying what each month's orders shipped and were invoiced
    (`billed`, order -> $; A1.01 is shipped and invoiced gross, owner 2026-12-21), on A9.11's day (seed_payment_days; `shipped`,
    order -> ship day). A month not paid inside the window keeps its number and its draws, and has no row.

    Legacy rng draws preserved verbatim (stream preservation). The
    deduction_rate draw is a dummy — Group E replaces the amounts with
    causal reconstruction in finalize_remittances. Returns rem_meta
    mapping rem_id -> (retailer_id, year, month) for chargeback matching.
    """
    from collections import defaultdict
    by_retailer_month = defaultdict(list)
    for order in orders:
        retailer_id = order[1]
        po_date = date.fromisoformat(order[3])
        month_key = (retailer_id, po_date.year, po_date.month)
        by_retailer_month[month_key].append(order)

    remittances = []
    rem_num = 0
    remittance_order_map = {}
    rem_meta = {}

    for (rid, year, month), month_orders in sorted(by_retailer_month.items()):
        rem_num += 1
        rem_id = f"RREM-{rem_num:04d}"
        gross = sum(billed.get(o[0], 0.0) for o in month_orders)
        deduction_rate = rng.uniform(0.08, 0.18)
        total_ded = round(gross * deduction_rate, 2)
        net = round(gross - total_ded, 2)
        rng.randint(25, 55)   # the old payment day's draw, kept so the stream holds
        received = seed_payment_days.received(rid, month_orders, billed, shipped)
        fmt = rng.choice(["EDI 820", "PDF", "CSV", "portal_export"])
        clarity = rng.choice(["clear", "clear", "moderate", "vague"])
        if received is None:
            continue

        remittances.append((
            rem_id, rid, str(received), fmt,
            round(gross, 2), round(net, 2), total_ded, clarity,
        ))
        rem_meta[rem_id] = (rid, year, month)
        for o in month_orders:
            remittance_order_map[o[0]] = (rem_id, total_ded / len(month_orders))

    return remittances, remittance_order_map, rem_meta


def finalize_remittances(rem_rng, legacy_rows, rem_meta, deductions, chargebacks):
    """Group E: causal remittance reconstruction (§3.3).

    Replaces legacy random haircuts with:
      net = gross − itemized − trade − chargebacks_applied − residual

    Constraint #1 — residual is the balancing term, not an independent draw.
    Constraint #2 — option (b): residual fraction drawn from gauss(2%, 0.5%)
      then clamped to [1%, 3%]. total_deductions is computed after the clamp,
      so the identity net = gross − total_deductions holds by construction
      (no component needs to absorb a difference).
    Constraint #3 — each component ≥ 0 per row, enforced explicitly.
    Constraint #4 — net ≥ 0: the last value returned is what was taken on another payment, or on none.
    """
    from collections import defaultdict

    raised, cb_of, worked, payments = defaultdict(list), defaultdict(list), [], []
    ded_by_rem = defaultdict(float)
    for d in deductions:
        if d[3]:
            ded_by_rem[d[3]] += float(d[6])
            raised[d[3]].append(seed_payment_carry.Item(d[7], (d[2], d[4]), cents(float(d[6])), "deduction", d))

    cb_by_pm = defaultdict(float)
    for cb in chargebacks:
        cb_by_pm[(cb[1], cb[0])] += float(cb[4])
        cb_of[cb[1], cb[0]].append(cb)

    final = []
    agg_known = 0.0
    agg_shortfall = 0.0
    drawn = 0

    for row in legacy_rows:
        rem_id, retailer_id = row[0], row[1]
        received_date = row[2]
        gross = float(row[4])

        rid, year, month = rem_meta[rem_id]
        key = RETAILER_KEY[retailer_id]

        itemized = round(max(0.0, ded_by_rem.get(rem_id, 0.0)), 2)
        trade = round(max(0.0, trade_rate(key, year - WINDOW_START.year) * gross), 2)   # A11.29's card
        month_str = str(date(year, month, 1))
        cb = round(max(0.0, cb_by_pm.get((retailer_id, month_str), 0.0)), 2)
        known = itemized + trade + cb

        while drawn < int(rem_id.split("-")[1]):   # a payment not written still has its draw, so no other payment's moves
            drawn += 1
            r_raw = rem_rng.gauss(REMITTANCE_RESIDUAL_TARGET, 0.005)
        r = max(0.01, min(0.03, r_raw))
        timing_residual = round(known * r / (1.0 - r), 2) if known > 0 else 0.0
        timing_residual = max(0.0, timing_residual)

        worked.append((row, itemized, trade, cb, timing_residual))
        payments.append(seed_payment_carry.Payment(received_date, rem_id, retailer_id, cents(gross) - cents(trade) - cents(timing_residual)))
        raised[rem_id] += [seed_payment_carry.Item(str(x[0]), (str(x[2]), str(x[3])), cents(float(x[4])), "chargeback", x) for x in cb_of[retailer_id, month_str]]

    # what does not fit on a payment goes on the next (seed_payment_carry), and its trade is never the line that gives way
    carried = seed_payment_carry.carries(payments, raised)
    more_itemized, more_cb = (seed_payment_carry.moved(carried, kind) for kind in ("deduction", "chargeback"))
    for row, itemized, trade, cb, timing_residual in worked:
        rem_id, retailer_id, received_date, fmt = row[:4]
        gross = float(row[4])
        clarity = row[7]
        if rem_id in more_itemized:
            itemized = round(itemized + more_itemized[rem_id], 2)
        if rem_id in more_cb:
            cb = round(cb + more_cb[rem_id], 2)
        total_deductions = round(itemized + trade + cb + timing_residual, 2)
        net = round(gross - total_deductions, 2)

        agg_known += (itemized + trade + cb)
        agg_shortfall += total_deductions

        final.append((
            rem_id, retailer_id, received_date, fmt,
            round(gross, 2), net, total_deductions, clarity,
            trade, cb, timing_residual,
        ))

    return final, agg_known, agg_shortfall, carried


def dispute_deadline(retailer_id, deducted):
    """The last day A4.10 lets the account's deduction be disputed; None where no row registers a window (Costco)."""
    days = DISPUTE_WINDOW_DAYS.get(retailer_id)
    return str(deducted + timedelta(days=days)) if days else None


def generate_deductions(rng, orders, remittance_map, deduction_codes_by_retailer):
    """The old random draw. The caller keeps only seed_deductions.KEPT: promo billbacks until U11 writes the trade
    claims. Slotting is written by seed_submissions. The rest is drawn and dropped: shipment events and bucket 3's own
    draw (seed_deductions) write those.
    """
    deductions = []
    ded_num = 0

    for order in orders:
        if rng.random() > 0.25:
            continue
        order_id = order[0]
        retailer_id = order[1]
        po_date = date.fromisoformat(order[3])
        order_value = float(order[6])

        rem_info = remittance_map.get(order_id)
        rem_id = rem_info[0] if rem_info else None

        n_deds = rng.choices([1, 1, 2, 3], weights=[60, 20, 15, 5])[0]  # mirror-exempt: deductions an old order carries, not A10.08's mode
        for _ in range(n_deds):
            ded_num += 1
            ded_type = rng.choice(OLD_TYPES)
            amount = round(order_value * rng.uniform(0.02, 0.15), 2)
            ded_date = po_date + timedelta(days=rng.randint(20, 60))
            if ded_date > WINDOW_END:
                continue
            rng.choice("held")   # the retired deadline's one-of-four draw, kept so the stream holds

            codes = deduction_codes_by_retailer.get(retailer_id, [])
            matching = [c for c in codes if c[4] == ded_type]
            code_id = matching[0][0] if matching else None

            ded_deadline = None if ded_type == "slotting" else dispute_deadline(retailer_id, ded_date)

            deductions.append((
                f"RD-{ded_num:06d}", retailer_id, order_id, rem_id,
                ded_type, code_id, amount, str(ded_date),
                ded_deadline,
                rng.random() < 0.03,
            ))

    return deductions


def generate_disputes(rng, deductions):
    """~40% of deductions get disputed."""
    disputes = []
    disp_num = 0

    for ded in deductions:
        if rng.random() > 0.40:
            continue
        disp_num += 1
        ded_id = ded[0]
        ded_date = date.fromisoformat(ded[7])
        filed = ded_date + timedelta(days=rng.randint(1, 30))
        if filed > WINDOW_END:
            continue

        outcome = rng.choices(DISPUTE_OUTCOMES, weights=[30, 25, 30, 15])[0]
        ded_amount = float(ded[6])
        if outcome == "won":
            recovered = ded_amount
        elif outcome == "partial":
            recovered = round(ded_amount * rng.uniform(0.20, 0.80), 2)
        elif outcome == "pending":
            recovered = None
        else:
            recovered = 0.0

        closed = None
        if outcome != "pending":
            closed = filed + timedelta(days=rng.randint(14, 90))
            if closed > WINDOW_END:
                closed = None

        labor = round(rng.uniform(0.25, 4.0), 2)
        quality = rng.choice(["strong", "strong", "moderate", "weak"])
        method = rng.choice(["portal", "email", "phone"])

        if ded[4] == "slotting":
            continue

        disputes.append((
            f"RDISP-{disp_num:05d}", ded_id, str(filed), method,
            quality, outcome, recovered,
            str(closed) if closed else None, labor,
        ))

    return disputes


def generate_dispute_evidence(rng, disputes):
    """2-4 evidence items per dispute."""
    evidence = []
    for disp in disputes:
        dispute_id = disp[0]
        n_items = rng.randint(2, 4)
        chosen_types = rng.sample(EVIDENCE_TYPES, min(n_items, len(EVIDENCE_TYPES)))
        for etype in chosen_types:
            submitted = rng.random() < 0.80
            required = rng.random() < 0.60
            fmt = rng.choice(["PDF", "PNG", "CSV", "EDI"])
            evidence.append((
                dispute_id, etype, submitted, required, fmt, None,
            ))
    return evidence


def _month_floor(d: date) -> str:
    """First-of-month string, the chargeback table's month grain."""
    return str(date(d.year, d.month, 1))


def _is_late(key: str, requested_ship: date, delivery: date) -> bool:
    """Delivery beyond the retailer's MABD window (Group C trigger rule).

    MABD = requested ship date + the retailer's longest transit (A5.06)
    + its OTIF window. A shipment that left on the requested date can
    never trip this; only a late one can (A5.11's on-time, drawn in
    seed_po_revisions), which is what makes the chargeback causal
    rather than statistical.
    """
    t_hi = TRANSIT[ACCOUNT_OF_KEY[key]][1]
    window = RETAILER_OTIF_WINDOW_DAYS[key]
    return delivery > requested_ship + timedelta(days=t_hi + window)


def generate_operational_chargebacks(cb_rng, orders, shipments,
                                     lines_by_shipment, receipt_lines,
                                     key_by_shipment, price_by_order_sku,
                                     auto_deduct):
    """Operational chargebacks triggered by real fulfillment events (Group C).

    Replaces the legacy unconditional short_ship/late_delivery draws.
    Three causal categories, all riding cb_rng = Random(FULFILLMENT_SEED+3):

      short_ship — a shipment with shorted lines draws one assessment at
        the retailer's p(assess), lifted where raw.retailer_rules has
        auto_deduct for short_ship (Walmart, Kroger). Fine = rate ×
        shorted value, clamped. SKU = largest-shortfall line; month =
        ship month.
      late_delivery — delivery beyond the MABD window (_is_late). Fine =
        rate × shipped value. SKU = largest shipped-value line; month =
        delivery month.
      receiving_discrepancy — NEW category (decision #2: separate, never
        folded into shortage chargebacks). Per receipt line with
        carrier_damage / quality_rejection; fine = discrepant value ×
        handling multiplier. SKU = the line's SKU; month = delivery
        month. receiving_miscount does not charge back — it short-pays
        as a deduction (design §3.1).

    Draw discipline: cb_rng draws happen only for triggering events, in
    shipment then receipt-line order, so the stream is a pure function
    of the frozen Group B fulfillment state. Shipments delivered after
    the data window (delivery_date NULL) cannot trigger delivery-side
    assessments.
    """
    order_by_id = {o[0]: o for o in orders}
    shipment_by_id = {s[0]: s for s in shipments}
    rows_short, rows_late, rows_recv = [], [], []

    for s in shipments:
        shipment_id, order_id = s[0], s[1]
        key = key_by_shipment[shipment_id]
        order = order_by_id[order_id]
        retailer_id = order[1]
        slines = lines_by_shipment[shipment_id]

        shorted = [(sku, uo, us) for sku, uo, us, reason in slines
                   if reason is not None]
        if shorted:
            p = SHORT_SHIP_CB_ASSESS_BASE[key]
            if auto_deduct.get((retailer_id, "short_ship")):
                p *= CB_AUTO_DEDUCT_LIFT
            if cb_rng.random() < p:
                shorted_value = sum(
                    (uo - us) * price_by_order_sku[(order_id, sku)]
                    for sku, uo, us in shorted)
                cb_sku = max(
                    shorted,
                    key=lambda l: (l[1] - l[2]) * price_by_order_sku[(order_id, l[0])],
                )[0]
                lo, hi = CHARGEBACK_CLAMP["short_ship"]
                amount = round(min(hi, max(lo, SHORT_SHIP_CB_RATE[key] * shorted_value)), 2)
                ship_date = date.fromisoformat(s[2])
                rows_short.append((_month_floor(ship_date), retailer_id,
                                   "short_ship", cb_sku, amount, None))

        if s[3] is not None:
            delivery = date.fromisoformat(s[3])
            requested = date.fromisoformat(order[4])
            if _is_late(key, requested, delivery):
                if cb_rng.random() < LATE_CB_ASSESS[key]:
                    shipped_value = sum(
                        us * price_by_order_sku[(order_id, sku)]
                        for sku, _uo, us, _r in slines)
                    shipped_lines = [(sku, us) for sku, _uo, us, _r in slines
                                     if us > 0]
                    cb_sku = max(
                        shipped_lines,
                        key=lambda l: l[1] * price_by_order_sku[(order_id, l[0])],
                    )[0]
                    lo, hi = CHARGEBACK_CLAMP["late_delivery"]
                    amount = round(min(hi, max(lo, LATE_CB_RATE[key] * shipped_value)), 2)
                    rows_late.append((_month_floor(delivery), retailer_id,
                                      "late_delivery", cb_sku, amount, None))

    for shipment_id, sku, units_received, reason in receipt_lines:
        if reason not in ("carrier_damage", "quality_rejection"):
            continue
        s = shipment_by_id[shipment_id]
        if s[3] is None:
            continue
        key = key_by_shipment[shipment_id]
        if cb_rng.random() < RECEIVING_CB_ASSESS[key]:
            order_id = s[1]
            retailer_id = order_by_id[order_id][1]
            units_shipped = next(
                us for l_sku, _uo, us, _r in lines_by_shipment[shipment_id]
                if l_sku == sku)
            value = (units_shipped - units_received) * price_by_order_sku[(order_id, sku)]
            lo, hi = CHARGEBACK_CLAMP["receiving_discrepancy"]
            amount = round(min(hi, max(lo, RECEIVING_CB_FEE_MULT * value)), 2)
            delivery = date.fromisoformat(s[3])
            rows_recv.append((_month_floor(delivery), retailer_id,
                              "receiving_discrepancy", sku, amount, None))

    return rows_short + rows_late + rows_recv


def generate_event_deductions(ded_rng, orders, shipments, lines_by_shipment,
                              receipt_lines, key_by_shipment,
                              price_by_order_sku, remittance_map,
                              deduction_codes_by_retailer, start_num):
    """Short-ship and late-delivery deductions driven by fulfillment
    events (Group C). The caller discards the legacy random draws for
    these two types; every other deduction type still comes off the
    untouched legacy stream. Amounts are proportional to the event's
    dollar value (design §3.1):

      short_ship — rate × shorted value per shorted shipment (p=0.90:
        retailers nearly always short-pay an incomplete PO), plus the
        EXACT discrepant value for every receiving miscount (AP
        short-pays the invoice/receipt mismatch at face value — no rate,
        no clamp, no assessment gate).
      late_delivery — small admin fee proportional to order value for
        deliveries beyond the MABD window (same _is_late rule as the
        chargebacks, drawn independently on this stream).

    Rides ded_rng = Random(FULFILLMENT_SEED+4). IDs continue the legacy
    RD-______ sequence from start_num so the two populations stay
    distinguishable by position but uniform in format. Returns the rows
    and the positions of those a plant short drew (the caller puts them
    inside A4.01's pool, seed_deductions.in_pool).
    """
    order_by_id = {o[0]: o for o in orders}
    shipment_by_id = {s[0]: s for s in shipments}
    rows, plant = [], []      # plant: the rows a plant short drew, by position; a receiving miscount's are not
    ded_num = start_num

    def _append(retailer_id, order_id, ded_type, amount, ded_date):
        nonlocal ded_num
        if ded_date > WINDOW_END:
            return False
        ded_num += 1
        ded_rng.choice("held")   # the retired deadline's one-of-four draw, kept so the stream holds
        codes = deduction_codes_by_retailer.get(retailer_id, [])
        matching = [c for c in codes if c[4] == ded_type]
        code_id = matching[0][0] if matching else None
        rem_info = remittance_map.get(order_id)
        rem_id = rem_info[0] if rem_info else None
        rows.append((
            f"RD-{ded_num:06d}", retailer_id, order_id, rem_id,
            ded_type, code_id, round(amount, 2), str(ded_date),
            dispute_deadline(retailer_id, ded_date),
            ded_rng.random() < 0.03,
        ))
        return True

    for s in shipments:
        shipment_id, order_id = s[0], s[1]
        key = key_by_shipment[shipment_id]
        order = order_by_id[order_id]
        retailer_id = order[1]
        slines = lines_by_shipment[shipment_id]
        ship_date = date.fromisoformat(s[2])
        delivery = date.fromisoformat(s[3]) if s[3] else None

        shorted = [(sku, uo, us) for sku, uo, us, reason in slines
                   if reason is not None]
        if shorted and ded_rng.random() < SHORT_SHIP_DED_ASSESS:
            shorted_value = sum(
                (uo - us) * price_by_order_sku[(order_id, sku)]
                for sku, uo, us in shorted)
            lo, hi = SHORT_SHIP_DED_CLAMP
            amount = min(hi, max(lo, SHORT_SHIP_DED_RATE * shorted_value))
            anchor = delivery if delivery else ship_date
            if _append(retailer_id, order_id, "short_ship", amount,
                       anchor + timedelta(days=ded_rng.randint(15, 45))):
                plant.append(len(rows) - 1)

        if delivery is not None:
            requested = date.fromisoformat(order[4])
            if _is_late(key, requested, delivery):
                if ded_rng.random() < LATE_DED_ASSESS:
                    lo, hi = LATE_DED_CLAMP
                    amount = min(hi, max(lo, LATE_DED_RATE * float(order[6])))
                    _append(retailer_id, order_id, "late_otif", amount,
                            delivery + timedelta(days=ded_rng.randint(15, 40)))

    for shipment_id, sku, units_received, reason in receipt_lines:
        if reason != "receiving_miscount":
            continue
        s = shipment_by_id[shipment_id]
        if s[3] is None:
            continue
        order_id = s[1]
        retailer_id = order_by_id[order_id][1]
        units_shipped = next(
            us for l_sku, _uo, us, _r in lines_by_shipment[shipment_id]
            if l_sku == sku)
        value = (units_shipped - units_received) * price_by_order_sku[(order_id, sku)]
        if value <= 0:
            continue
        delivery = date.fromisoformat(s[3])
        _append(retailer_id, order_id, "short_ship", value,
                delivery + timedelta(days=ded_rng.randint(10, 30)))

    return rows, plant


def generate_chargebacks(rng, ordered):
    """Legacy chargeback loop — kept verbatim for stream preservation;
    the caller keeps only its Path A output (Group C). `ordered` is {account: {SKU: the order lines it is on}}: no account
    charges back a product it never bought, and a product is charged for its data each time it ships.

    SKU distribution is quality-weighted (lower score → more chargebacks)
    using an isolated defect_rng stream. Reason assignment is conditional:
    data-quality reasons (label_fine, damaged, pricing_error) only fire
    for SKUs with the corresponding defect — those rows carry
    triggered_by_field and ARE the Path A pattern, unchanged. Rows whose
    defect_rng reason lands on short_ship/late_delivery are discarded by
    the caller and replaced by generate_operational_chargebacks (the
    draws still happen, so both the main rng and defect_rng streams stay
    byte-stable for everything downstream).

    reason_defect_map mirrors product-data-health-audit/R/02_build_frames.R
    lines 356-366 (excluding weight_implausible and ows_incomplete which
    are not generated at seed time).
    """
    defect = compute_defect_profile()
    defect_rng = init_rng(DEFECT_SEED + 1)

    # Quality-weighted SKU selection: weight = (101 - score)^3.5 a line ordered
    weights = {a: [(101 - defect[s]["quality_score"]) ** 3.5 * n for s, n in skus.items()] for a, skus in ordered.items()}
    ordered = {a: list(skus) for a, skus in ordered.items()}

    REASON_DEFECT_CONDITIONS = {
        "label_fine": lambda d: not d["gtin_valid"],
        "damaged": lambda d: (
            d["missing_fields"].get("case_length_in")
            or d["missing_fields"].get("case_width_in")
            or d["missing_fields"].get("case_height_in")
            or d["missing_fields"].get("case_weight_lbs")
        ),
        "pricing_error": lambda d: (
            d["missing_fields"].get("brand_owner")
            or d["missing_fields"].get("country_of_origin")
        ),
    }

    REASON_TRIGGER_FIELDS = {
        "label_fine": lambda d, r: r.choice(
            [f for f in ["gtin_valid", "upc_valid"] if not d["gtin_valid"]]
        ),
        "damaged": lambda d, r: r.choice(
            [f for f, k in [
                ("missing_case_dims", "case_length_in"),
                ("missing_case_dims", "case_width_in"),
                ("missing_case_dims", "case_height_in"),
                ("missing_case_weight", "case_weight_lbs"),
            ] if d["missing_fields"].get(k)]
        ),
        "pricing_error": lambda d, r: r.choice(
            [f for f, k in [
                ("missing_brand_owner", "brand_owner"),
                ("missing_country", "country_of_origin"),
            ] if d["missing_fields"].get(k)]
        ),
    }

    rows = []
    reasons_all = ["short_ship", "late_delivery", "label_fine", "damaged", "pricing_error"]
    current = WINDOW_START
    while current <= WINDOW_END:
        month_date = date(current.year, current.month, 1)
        for ret in RETAILERS:
            if current.year not in account_targets(ret["retailer_id"]):
                continue   # not on the roster this year (A1.10): no orders, so nothing to charge back
            n_cbs = rng.randint(1, 5)
            for _ in range(n_cbs):
                rng.choice(ALL_SKUS)
                rng.choice(reasons_all)
                amount = round(rng.uniform(50, 2000), 2)
                rid = ret["retailer_id"]
                sku = defect_rng.choices(ordered[rid], weights=weights[rid])[0]
                dp = defect[sku]
                valid_reasons = ["short_ship", "late_delivery"]
                for r, cond in REASON_DEFECT_CONDITIONS.items():
                    if cond(dp):
                        valid_reasons.append(r)
                reason = defect_rng.choice(valid_reasons)
                triggered_by = None
                if reason in REASON_TRIGGER_FIELDS:
                    triggered_by = REASON_TRIGGER_FIELDS[reason](dp, defect_rng)
                rows.append((str(month_date), ret["retailer_id"], reason, sku, amount, triggered_by))
        if current.month == 12:
            current = date(current.year + 1, 1, 1)
        else:
            current = date(current.year, current.month + 1, 1)
    return rows


def generate_post_audit_claims(rng, deductions):
    """Each post-audit deduction's claim."""
    claims = []
    claim_num = 0
    auditors = ["Naviga", "PRGX", "Retail Solutions Inc", "CoStar Group"]
    claim_types = ["pricing", "promotion", "allowance", "new_item", "freight"]

    for ded in deductions:
        if ded[4] != "post_audit":
            continue
        claim_num += 1
        ded_date = date.fromisoformat(ded[7])
        lookback = rng.choice([6, 12, 18, 24])
        period_start = ded_date - timedelta(days=lookback * 30)
        period_end = ded_date

        claims.append((
            f"PAC-{claim_num:04d}", ded[0],
            rng.choice(auditors),
            str(period_start), str(period_end),
            rng.choice(claim_types), lookback,
        ))
    return claims


def generate_pack_records(rng, orders, shipments, placed):
    """One pack record per order/shipment pair. `placed` holds the units each order was planned at, {order: units}, which
    size the mispick's draw: neither a cancel nor the units it hands on moves a later order's record."""
    rows = []
    ship_map = {s[1]: s for s in shipments}
    for order in orders:
        order_id = order[0]
        ship = ship_map.get(order_id)
        if not ship:
            continue
        ship_id = ship[0]
        ship_date = ship[2]
        units = order[5]
        pick_error = rng.random() < 0.03
        packed = units if not pick_error else max(0, units - rng.randint(1, max(1, placed[order_id] // 10)))
        verification = rng.choice(["scan_verified", "manual_count", "weight_check"])
        scannable = rng.random() < 0.95
        fmt = rng.choice(["photo", "scan_log", "checklist"])

        rows.append((
            order_id, ship_id, ship_date,
            units, packed, verification, scannable, fmt,
        ))
    return rows


def standing_pos(cur, drift) -> list:
    """[(account, seed_po_revisions.Order)]: the retailers' POs as they stand after every revision, before any ships."""
    invoiced = lambda rid, sku, day: invoiced_price(rid, sku, day, drift)  # noqa: E731
    return po.wholesale(wholesale_orders(cur, [r["retailer_id"] for r in RETAILERS], invoiced), invoiced,
                        window={rid: RETAILER_OTIF_WINDOW_DAYS[key] for rid, key in RETAILER_KEY.items()})


def main():
    print("Connecting to Postgres...")
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = False
    cur = conn.cursor()

    rng = init_rng(seed=100)

    # Load existing deduction codes for FK references
    cur.execute("SELECT code_id, retailer_id, code, name, deduction_type FROM raw.retailer_deduction_codes")
    all_codes = cur.fetchall()
    from collections import Counter, defaultdict
    codes_by_retailer = defaultdict(list)
    for row in all_codes:
        codes_by_retailer[row[1]].append(row)

    # Compliance enforcement flags (Group C): retailers whose rules
    # auto-deduct a violation type assess short-ship chargebacks at a
    # lifted rate.
    cur.execute("SELECT retailer_id, deduction_type, auto_deduct FROM raw.retailer_rules")
    auto_deduct = {(r[0], r[1]): r[2] for r in cur.fetchall()}

    print("\nGenerating retailer orders and lines...")
    drift = stale_cells()
    plan = standing_pos(cur, drift)
    lives = [o for _, o in plan]
    orders, lines = generate_orders_and_lines(rng, plan)
    orders, lines, stale = stale_price_own_file(orders, lines)
    populate_truth(conn, "injection_ledger", LEDGER_COLUMNS, stale)
    print("  stale_price_own_file: ledgered")   # never how many: an aggregate of truth is truth (DECISIONS 2026-11-09)
    copy_rows(cur, "raw.retailer_orders",
              ["order_id", "retailer_id", "po_number", "po_date",
               "requested_ship_date", "total_units", "total_value",
               "order_status", "cancelled_date", "cancelled_by"],
              [(*row, *o.columns) for row, o in zip(orders, lives)])
    print(f"  retailer_orders: {len(orders)} rows")

    copy_rows(cur, "raw.retailer_order_lines",
              ["order_id", "sku", "units_ordered", "unit_price", "line_total",
               "units_originally_requested", "units_current", "units_acknowledged", "revision_count", "is_cancelled"],
              [(*row, *ln.columns) for row, ln in zip(lines, [ln for o in lives for ln in o.lines])])
    print(f"  retailer_order_lines: {len(lines)} rows")
    revisions = po.table_rows("order_id", [(row[0], o) for row, o in zip(orders, lives)])
    copy_rows(cur, "raw.po_revisions", po.COLUMNS, revisions)
    print(f"  po_revisions, retailers: {len(revisions)} rows")
    print("\n".join(po.report([(SHARE_ACCOUNT[account], o) for account, o in plan], realism_bundle.load())))

    print("Generating shipments...")
    # Isolated fulfillment streams (design §6.2): they cannot disturb the
    # main seed=100 stream, and each concern gets its own sub-stream so
    # later groups cannot shift earlier outputs.
    fill_rng = init_rng(FULFILLMENT_SEED)         # shortfall allocation
    receipt_rng = init_rng(FULFILLMENT_SEED + 1)  # receiving discrepancies
    defect = compute_defect_profile()
    # Share of the order lines whose SKU can carry a data_defect short (DQ below strong)
    eligible_share = sum(defect[l[1]]["quality_score"] < EVIDENCE_DQ_STRONG_MIN for l in lines) / len(lines)

    lines_by_order = defaultdict(list)
    for order_id, sku, units, _price, _total in lines:
        if units:
            lines_by_order[order_id].append((sku, units))

    all_shipments, all_lines, key_by_shipment = generate_shipments(
        rng, orders, lives, fill_rng, defect, eligible_share)
    all_receipts = generate_receipt_lines(receipt_rng, all_lines, key_by_shipment)
    # every draw on a cancelled PO or line is made; now they go, for they shipped nothing. So does a PO whose every
    # size was out at the plant (U10): nothing left the dock, and its lines stand as fill failures
    empty = {s[0] for s, o in zip(all_shipments, lives) if not o.cancel and not s[6]}
    void = {l[:2] for l in all_lines if l[5] or l[0] in empty}
    original = {(s[0], ln.sku): ln.original for s, o in zip(all_shipments, lives) for ln in o.lines}
    shipments = [s for s, o in zip(all_shipments, lives) if not o.cancel and s[0] not in empty]
    shipment_lines = [l[:5] for l in all_lines if l[:2] not in void]
    receipt_lines = [l for l in all_receipts if l[:2] not in void]
    print(f"  POs with every size out at the plant, so no shipment: {len(empty)}")
    copy_rows(cur, "raw.retailer_shipments",
              ["shipment_id", "order_id", "ship_date", "delivery_date",
               "carrier", "bol_number", "units_shipped", "pallets_shipped",
               "asn_sent", "asn_sent_late"],
              shipments)
    print(f"  retailer_shipments: {len(shipments)} rows")

    copy_rows(cur, "raw.retailer_shipment_lines",
              ["shipment_id", "sku", "units_ordered", "units_shipped",
               "shortfall_reason", "units_originally_requested"],
              [(*l, original[l[:2]]) for l in shipment_lines])
    print(f"  retailer_shipment_lines: {len(shipment_lines)} rows")

    print("Generating receipt lines...")
    copy_rows(cur, "raw.retailer_receipt_lines",
              ["shipment_id", "sku", "units_received", "discrepancy_reason"],
              receipt_lines)
    print(f"  retailer_receipt_lines: {len(receipt_lines)} rows")

    lines_by_shipment = defaultdict(list)
    for sid, sku, units_ordered, units_shipped, reason in shipment_lines:
        lines_by_shipment[sid].append((sku, units_ordered, units_shipped, reason))
    price_by_order_sku = {(order_id, sku): price
                          for order_id, sku, _units, price, _total in lines}

    # what each order shipped and was invoiced, to the cent: its remittance's gross, A11.29's trade and A4.01's pool
    # are drawn on it (owner, 2026-12-21: A1.01 is shipped and invoiced gross)
    billed_value = defaultdict(float)
    for s in shipments:
        for sku, _uo, us, _r in lines_by_shipment[s[0]]:
            billed_value[s[1]] += cents(us * price_by_order_sku[(s[1], sku)]) / CENTS

    # A11.29's card on what each order invoiced: accrued, not taken (owner queue 20261223-2140, ruled by the reviewer). The orders were written
    # before anything shipped, so their trade follows here
    accrued = seed_over_settlement.accrued(orders, billed_value, lambda a, y: trade_rate(RETAILER_KEY[a], y - WINDOW_START.year))
    psycopg2.extras.execute_values(cur, """UPDATE raw.retailer_orders AS o SET trade_allowance = v.trade::numeric
           FROM (VALUES %s) AS v (trade, id) WHERE o.order_id = v.id""", [(t, o) for o, t in accrued.items()])

    print("Generating remittance skeletons...")
    legacy_remittances, rem_map, rem_meta = generate_remittances(rng, orders, billed_value, {s[1]: s[2] for s in shipments})
    skeleton_rows = [
        (r[0], r[1], r[2], r[3], r[4], r[5], r[6], r[7], 0, 0, 0)
        for r in legacy_remittances
    ]
    copy_rows(cur, "raw.retailer_remittances",
              ["remittance_id", "retailer_id", "received_date", "format",
               "gross_amount", "net_amount", "total_deductions", "clarity",
               "trade_allowance", "chargebacks_applied", "timing_residual"],
              skeleton_rows)
    print(f"  remittance skeletons: {len(legacy_remittances)} (placeholder amounts; finalized in Group E)")

    # ── Group C: causal money tables ─────────────────────────────────
    # Every legacy generator below still runs on the main rng with its
    # ORIGINAL input list, so the seed=100 stream stays byte-stable all
    # the way through pack records. The causal replacement happens in
    # what gets WRITTEN: legacy short_ship/late_delivery rows (and their
    # dependent disputes/evidence/claims) are filtered out and the
    # event-driven rows ride isolated streams (FULFILLMENT_SEED+3/+4).
    cb_rng = init_rng(FULFILLMENT_SEED + 3)   # operational chargeback assessment
    ded_rng = init_rng(FULFILLMENT_SEED + 4)  # event-driven deductions

    print("Generating deductions...")
    legacy_deductions = generate_deductions(rng, orders, rem_map, codes_by_retailer)
    billed = {s[1] for s in shipments}   # a cancelled PO is drawn on, and deducts nothing
    kept_deductions = [d for d in legacy_deductions if d[4] in seed_deductions.KEPT and d[2] in billed]
    max_legacy_num = max(int(d[0].split("-")[1]) for d in legacy_deductions)
    event_deductions, plant = generate_event_deductions(
        ded_rng, orders, shipments, lines_by_shipment, receipt_lines,
        key_by_shipment, price_by_order_sku, rem_map, codes_by_retailer,
        max_legacy_num)
    # drawn here on its own stream (cb_rng), so the plant's short-ships, deductions and chargebacks, go into A4.01's pool
    # together before any other row is placed beside them (owner, 2026-12-21: inside the pool, not on top of it)
    event_cb = generate_operational_chargebacks(
        cb_rng, orders, shipments, lines_by_shipment, receipt_lines,
        key_by_shipment, price_by_order_sku, auto_deduct)
    po_year = {o[0]: int(o[3][:4]) for o in orders}
    invoiced = defaultdict(float)
    for order_id, v in billed_value.items():
        invoiced[po_year[order_id]] += v
    short_cb = [i for i, r in enumerate(event_cb) if r[2] == "short_ship"]
    pooled = seed_deductions.in_pool(
        [(date.fromisoformat(event_deductions[i][7]), event_deductions[i][6]) for i in plant]
        + [(date.fromisoformat(event_cb[i][0]), event_cb[i][4]) for i in short_cb], invoiced, realism_bundle.load())
    for i, v in zip(plant + [None] * len(short_cb), pooled):
        if i is not None:
            event_deductions[i] = (*event_deductions[i][:6], v, *event_deductions[i][7:])
    for i, v in zip(short_cb, pooled[len(plant):]):
        event_cb[i] = (*event_cb[i][:4], v, *event_cb[i][5:])
    ship_day = {s[1]: date.fromisoformat(s[2]) for s in shipments}
    order_of = {o[0]: o for o in orders}
    # A4.29's deducted slotting, off the first orders each new size came in on, the day their payment lands
    cur.execute("SELECT l.sku, s.distributor_id, count(*) FROM raw.distribution_log l JOIN raw.stores s USING (store_id)"
                " WHERE s.retailer_id IS NULL AND l.sku = ANY(%s) GROUP BY 1, 2", ([p["sku"] for p in LAUNCH_SKUS],))
    took = defaultdict(dict)
    for sku, did, n in cur.fetchall():
        took[sku][did] = n
    placed, used = seed_submissions.placements(took), Counter()
    for d in kept_deductions + event_deductions:
        used[d[2]] += cents(float(d[6]))
    paid_on = {r[0]: r[2] for r in legacy_remittances}
    slotting, slotted = [], {}
    for order_id, sku, _day, amount, i in seed_submissions.deductions(
            placed, sorted((date.fromisoformat(o[3]), o[0], o[1], cents(float(o[6])), {s for s, _ in lines_by_order[o[0]]})
                           for o in orders if o[0] in ship_day), used):
        if order_id not in rem_map:
            continue                       # not paid inside the window, so nothing has been deducted from a payment yet
        rid, rem = order_of[order_id][1], rem_map[order_id][0]
        code = next((c[0] for c in codes_by_retailer.get(rid, []) if c[4] == "slotting"), None)
        slotting.append((None, rid, order_id, rem, "slotting", code, amount / CENTS, paid_on[rem], None, False))
        slotted[i] = slotting[-1]
    others = kept_deductions + event_deductions + slotting
    flag_rng = init_rng(seed_deductions.CODE_SEED)
    structural = []
    for order_id, kind, amount, day in seed_deductions.structural(
            init_rng(seed_deductions.DEDUCTION_SEED),
            [(o[0], date.fromisoformat(o[3]), ship_day[o[0]], billed_value[o[0]]) for o in orders if o[0] in ship_day],
            [(d[2], d[4], float(d[6])) for d in others], realism_bundle.load()):
        rid = order_of[order_id][1]
        codes = [c[0] for c in codes_by_retailer.get(rid, []) if c[4] == kind]
        structural.append((None, rid, order_id, rem_map.get(order_id, (None,))[0], kind, flag_rng.choice(codes) if codes else None,
                           amount, str(day), dispute_deadline(rid, day), kind == "post_audit"))
    # numbered by date across every source, so an id says nothing about which draw wrote the row
    ranked = sorted(others + structural, key=lambda d: (d[7], d[2], d[4], d[6]))
    deductions = [(f"RD-{n:06d}", *d[1:]) for n, d in enumerate(ranked, 1)]
    number = {id(d): f"RD-{n:06d}" for n, d in enumerate(ranked, 1)}
    copy_rows(cur, "raw.retailer_deductions",
              ["deduction_id", "retailer_id", "order_id", "remittance_id",
               "deduction_type", "code_id", "amount", "deduction_date",
               "dispute_deadline", "is_post_audit"],
              deductions)
    print(f"  retailer_deductions: {len(deductions)} rows "
          f"({len(kept_deductions)} trade + {len(event_deductions)} event-driven + {len(structural)} structural "
          f"+ {len(slotting)} slotting)")
    copy_rows(cur, "raw.placement_costs", seed_submissions.COST_COLUMNS,
              [(f"PL-{i + 1:04d}", sku, account, day, how, places, f"{amount / CENTS:.2f}", number[id(slotted[i])] if i in slotted else None)
               for i, (sku, account, day, how, places, amount) in enumerate(placed)])
    print(f"  placement_costs: {len(placed)} rows")

    print("Generating disputes...")
    # ── Group D: the legacy dispute and evidence generators still run
    # verbatim on the main rng (the chargeback, post-audit-claim, and
    # pack-record draws that follow depend on their stream position),
    # but their output is fully replaced: every written deduction —
    # legacy-stream and event-driven, both populations — gets §2.5
    # weakest-link evidence assembly and §2.4 tier-conditioned outcomes
    # on isolated EVIDENCE_SEED streams. The causal sets are written
    # after pack records exist (evidence assembly reads pack
    # verification states).
    legacy_disputes = generate_disputes(rng, legacy_deductions)
    print(f"  legacy dispute stream preserved "
          f"({len(legacy_disputes)} candidate rows, replaced by Group D)")

    print("Generating dispute evidence...")
    legacy_evidence = generate_dispute_evidence(rng, legacy_disputes)
    print(f"  legacy evidence stream preserved "
          f"({len(legacy_evidence)} candidate rows, replaced by Group D)")

    print("Generating chargebacks...")
    account_of = {o[0]: o[1] for o in orders}
    ordered = defaultdict(Counter)
    for l in lines:
        ordered[account_of[l[0]]][l[1]] += 1
    legacy_cb = generate_chargebacks(rng, {a: dict(sorted(n.items())) for a, n in ordered.items()})
    path_a_cb = [r for r in legacy_cb if r[5] is not None]
    chargebacks = path_a_cb + event_cb
    copy_rows(cur, "raw.retailer_chargebacks",
              ["month", "retailer_id", "reason", "sku", "amount", "triggered_by_field"],
              chargebacks)
    print(f"  retailer_chargebacks: {len(chargebacks)} rows "
          f"({len(path_a_cb)} Path A data-defect + {len(event_cb)} event-driven; "
          f"{len(legacy_cb) - len(path_a_cb)} legacy operational replaced)")

    # ── Group E: causal remittance reconstruction (§3.3) ────────────
    rem_rng = init_rng(REMITTANCE_SEED)
    print("Finalizing remittances (Group E)...")
    final_remittances, ret_known, ret_shortfall, carried = finalize_remittances(
        rem_rng, legacy_remittances, rem_meta, deductions, chargebacks)
    seed_payment_carry.record(conn, cur, "retailer", carried)
    # One statement, not one per row (bulk write, owner 2026-12-17); the same values land in the same columns.
    psycopg2.extras.execute_values(cur, """UPDATE raw.retailer_remittances AS r
           SET net_amount = v.net::numeric, total_deductions = v.ded::numeric,
               trade_allowance = v.trade::numeric, chargebacks_applied = v.cb::numeric,
               timing_residual = v.resid::numeric
           FROM (VALUES %s) AS v (net, ded, trade, cb, resid, id)
           WHERE r.remittance_id = v.id""",
        [(row[5], row[6], row[8], row[9], row[10], row[0]) for row in final_remittances])

    ret_classif = ret_known / ret_shortfall * 100 if ret_shortfall > 0 else 100
    ret_residual_pct = (ret_shortfall - ret_known) / ret_shortfall * 100 if ret_shortfall > 0 else 0
    print(f"  retailer_remittances: {len(final_remittances)} rows")
    print(f"\n  === Classification rate: {ret_classif:.2f}% (target >=97%) ===")
    print(f"  === Residual: {ret_residual_pct:.2f}% of shortfall (target 1-3%) ===\n")

    print("Generating post-audit claims...")
    pac = generate_post_audit_claims(rng, deductions)
    copy_rows(cur, "raw.retailer_post_audit_claims",
              ["claim_id", "deduction_id", "auditor_name",
               "audit_period_start", "audit_period_end",
               "claim_type", "lookback_months"],
              pac)
    print(f"  retailer_post_audit_claims: {len(pac)} rows")

    print("Generating pack records...")
    pack = [r for r in generate_pack_records(rng, orders, all_shipments, {
        row[0]: sum(ln.placed for ln in o.lines) for row, o in zip(orders, lives)}) if r[0] in billed]
    copy_rows(cur, "raw.retailer_pack_records",
              ["order_id", "shipment_id", "pack_date",
               "units_picked", "units_packed", "pack_verification",
               "label_scannable", "evidence_format"],
              pack)
    print(f"  retailer_pack_records: {len(pack)} rows")

    print("Generating the small-account channel...")
    for table, rows in seed_small_accounts.plan(realism_bundle.load()).items():
        copy_rows(cur, table, seed_small_accounts.COLUMNS[table], rows)
        print(f"  {table}: {len(rows)} rows")

    conn.commit()
    print("\nRetailer pipeline committed.")
    cur.close()
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
