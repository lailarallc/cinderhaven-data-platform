"""Seed generator for the distributor pipeline.

Tables generated (50 SKUs, 3-year window):
  - distributor_orders (~9,000 orders)
  - distributor_order_lines (~40,000 lines)
  - sku_distributors (the sizes each distributor orders)
  - distributor_shipments (~9,000)
  - distributor_shipment_lines (~40,000)
  - distributor_remittances (~110)
  - distributor_deductions (~2,500)
  - distributor_disputes (~470)
  - distributor_chargebacks (~670)

Requires seed_shared.py to have been run first (distributors, products exist).

Usage:
    python generation/seed_distributor.py
"""
from __future__ import annotations

import io
import psycopg2
import psycopg2.extras
from collections import defaultdict
from datetime import date, timedelta

import realism_bundle
import seed_plant_hold
import seed_plant_stockouts
import seed_deductions
import seed_over_settlement
import seed_payment_carry
import seed_payment_days
import seed_po_revisions as po
from seed_ladder import CENTS, SHARE_ACCOUNT, account_targets, cents
from seed_orders import wholesale_orders
from seed_config import (
    DATABASE_URL, DISTRIBUTORS, CARRIERS,
    WINDOW_START, WINDOW_END, init_rng, keyed_rng, wholesale_price,
    compute_defect_profile, BILLBACK_SEED, CARRIER_SEED, DEFECT_CHARGEBACK_SEED, EVENT_CHARGEBACK_SEED,
    EVENT_DEDUCTION_SEED,
    FULFILLMENT_SEED,
    EVIDENCE_DQ_STRONG_MIN,
    DIST_SHORT_SHIP_CB_ASSESS, DIST_SHORT_SHIP_CB_RATE,
    DIST_LATE_CB_ASSESS, DIST_LATE_CB_RATE, DIST_CHARGEBACK_CLAMP,
    DIST_SHORT_SHIP_DED_ASSESS, DIST_SHORT_SHIP_DED_RATE,
    DIST_SHORT_SHIP_DED_CLAMP, DIST_LATE_DED_ASSESS, DIST_LATE_DED_RATE,
    DIST_LATE_DED_CLAMP,
                trade_rate, REMITTANCE_RESIDUAL_TARGET, REMITTANCE_SEED,
)


COPY_CHUNK_SIZE = 50_000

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


# distributor_id -> seed_config key (fill targets)
DISTRIBUTOR_KEY = {
    "DIST-UNFI": "unfi",
    "DIST-KEHE": "kehe",
    "DIST-DPI": "dpi",
}

def generate_orders_and_lines(plan):
    """Distributor orders and their lines from seed_po_revisions, [(account, Order)] in date order, at their current
    units: a cancelled line stays, at none."""
    orders, lines = [], []
    for num, (did, o) in enumerate(plan, 1):
        order_id = f"DO-{num:06d}"
        rows = []
        for ln in o.lines:
            unit_price = wholesale_price(did, ln.sku, o.day)   # A3.04/A3.05
            rows.append((order_id, ln.sku, ln.current, unit_price, round(ln.current * unit_price, 2)))
        orders.append((order_id, did, f"DPO-{did[-4:]}-{num:06d}", str(o.day),
                       sum(r[2] for r in rows), round(sum(r[4] for r in rows), 2)))
        lines.extend(rows)
    return orders, lines


def generate_shipments(orders, lives, names, defect, eligible_share):
    """One shipment per order, shorted per-line by the causal model.

    `lives`, each order's seed_po_revisions.Order, sets its dates (A5.06, A5.11).
    The carrier and each line's reason are drawn on streams of their own, keyed by
    the order's name (`names`, seed_deductions.order_names), so another account's
    orders move neither (rule 11). A cancelled order or line is judged like any other
    and is not returned.
    """
    shipments = []
    shipment_lines = []
    empty = 0

    for i, (order, o) in enumerate(zip(orders, lives)):
        order_id = order[0]
        dist_key = DISTRIBUTOR_KEY[order[1]]
        po_date = date.fromisoformat(order[3])
        name = names[order_id]
        carrier = keyed_rng(CARRIER_SEED, name).choice(CARRIERS)

        # U10, A5.21: a line ships none of a size out at the plant in its PO date's week, all of it otherwise; its reason
        # is drawn either way, so the calendar moves no other line's
        order_line_rows = []
        for ln in o.lines:
            sku, units = ln.sku, ln.planned
            cause = seed_plant_stockouts.reason(keyed_rng(FULFILLMENT_SEED, name, sku))
            out = seed_plant_stockouts.out(sku, po_date)
            order_line_rows.append([sku, units, 0 if out else units, cause if out else None, ln.original, ln.cancelled])
        if o.cancel:
            continue
        order_line_rows = [l[:5] for l in order_line_rows if not l[5]]

        units_shipped = sum(l[2] for l in order_line_rows)
        if not units_shipped:   # every size out at the plant: nothing leaves the dock, the lines stand as fill failures
            empty += 1
            continue
        shipment_id = f"DS-{i+1:06d}"

        shipments.append((
            shipment_id, order_id, str(o.ship),
            str(o.arrives) if o.arrives <= WINDOW_END else None,
            carrier, units_shipped,
        ))
        for sku, units, shipped, reason, original in order_line_rows:
            shipment_lines.append((shipment_id, sku, units, shipped, reason, original))

    print(f"  POs with every size out at the plant, so no shipment: {empty}")
    return shipments, shipment_lines


def generate_remittances(orders, billed, shipped):
    """Each remittance pays what its month's orders shipped and were invoiced (`billed`, order -> $; A1.01 is shipped
    and invoiced gross, owner 2026-12-21), on A9.11's day (seed_payment_days; `shipped`, order -> ship day). A month not paid
    inside the window keeps its number, and has no row. Nothing is taken off the gross here:
    finalize_remittances writes what each payment was short. Returns rem_meta
    mapping rem_id -> (distributor_id, year, month)."""
    by_dist_month = defaultdict(list)
    for order in orders:
        dist_id = order[1]
        po_date = date.fromisoformat(order[3])
        month_key = (dist_id, po_date.year, po_date.month)
        by_dist_month[month_key].append(order)

    remittances = []
    rem_num = 0
    remittance_order_map = {}
    rem_meta = {}

    for (did, year, month), month_orders in sorted(by_dist_month.items()):
        rem_num += 1
        rem_id = f"DREM-{rem_num:04d}"
        gross = sum(billed.get(o[0], 0.0) for o in month_orders)
        received = seed_payment_days.received(did, month_orders, billed, shipped)
        if received is None:
            continue

        remittances.append((
            rem_id, did, str(received),
            round(gross, 2), round(gross, 2), 0.0,
        ))
        rem_meta[rem_id] = (did, year, month)
        for o in month_orders:
            remittance_order_map[o[0]] = rem_id

    return remittances, remittance_order_map, rem_meta


def finalize_remittances(legacy_rows, rem_meta, deductions, chargebacks):
    """Group E: causal remittance reconstruction (§3.3) — distributor.

    Same constraints as retailer finalize_remittances (see seed_retailer.py).
    Distributor deduction amount is at index [5], chargeback amount at [4].
    """
    raised, cb_of, worked, payments = defaultdict(list), defaultdict(list), [], []
    ded_by_rem = defaultdict(float)
    for d in deductions:
        if d[3]:
            ded_by_rem[d[3]] += float(d[5])
            raised[d[3]].append(seed_payment_carry.Item(d[6], (d[2], d[4]), cents(float(d[5])), "deduction", d))

    cb_by_pm = defaultdict(float)
    for cb in chargebacks:
        cb_by_pm[(cb[1], cb[0])] += float(cb[4])
        cb_of[cb[1], cb[0]].append(cb)

    final = []
    agg_known = 0.0
    agg_shortfall = 0.0

    for row in legacy_rows:
        rem_id, dist_id = row[0], row[1]
        received_date = row[2]
        gross = float(row[3])

        did, year, month = rem_meta[rem_id]
        key = DISTRIBUTOR_KEY[dist_id]

        itemized = round(max(0.0, ded_by_rem.get(rem_id, 0.0)), 2)
        trade = round(max(0.0, trade_rate(key, year - WINDOW_START.year) * gross), 2)   # A11.29's card
        month_str = str(date(year, month, 1))
        cb = round(max(0.0, cb_by_pm.get((dist_id, month_str), 0.0)), 2)
        known = itemized + trade + cb

        r_raw = keyed_rng(REMITTANCE_SEED, did, year, month).gauss(REMITTANCE_RESIDUAL_TARGET, 0.005)
        r = max(0.01, min(0.03, r_raw))
        timing_residual = round(known * r / (1.0 - r), 2) if known > 0 else 0.0
        timing_residual = max(0.0, timing_residual)

        worked.append((row, itemized, trade, cb, timing_residual))
        payments.append(seed_payment_carry.Payment(received_date, rem_id, dist_id, cents(gross) - cents(trade) - cents(timing_residual)))
        raised[rem_id] += [seed_payment_carry.Item(str(x[0]), (str(x[2]), str(x[3])), cents(float(x[4])), "chargeback", x) for x in cb_of[dist_id, month_str]]

    # what does not fit on a payment goes on the next (seed_payment_carry), and its trade is never the line that gives way
    carried = seed_payment_carry.carries(payments, raised)
    more_itemized, more_cb = (seed_payment_carry.moved(carried, kind) for kind in ("deduction", "chargeback"))
    for row, itemized, trade, cb, timing_residual in worked:
        rem_id, dist_id, received_date = row[:3]
        gross = float(row[3])
        if rem_id in more_itemized:
            itemized = round(itemized + more_itemized[rem_id], 2)
        if rem_id in more_cb:
            cb = round(cb + more_cb[rem_id], 2)
        total_deductions = round(itemized + trade + cb + timing_residual, 2)
        net = round(gross - total_deductions, 2)

        agg_known += (itemized + trade + cb)
        agg_shortfall += total_deductions

        final.append((
            rem_id, dist_id, received_date,
            round(gross, 2), net, total_deductions,
            trade, cb, timing_residual,
        ))

    return final, agg_known, agg_shortfall, carried


def generate_deductions(orders, names, remittance_map):
    """The promo billbacks (seed_deductions.KEPT), until U11 writes the trade claims, unnumbered; shipment events and bucket 3's own
    draw (seed_deductions) write the other types. What an order carries is on a stream of its own, keyed by the order's name
    (`names`, seed_deductions.order_names; rule 11).
    """
    dist_ded_types = ["short_ship", "pricing_error", "promo_billback", "damaged", "late_delivery"]
    deductions = []

    for order in orders:
        order_id = order[0]
        rng = keyed_rng(BILLBACK_SEED, names[order_id])
        if rng.random() > 0.20:
            continue
        dist_id = order[1]
        po_date = date.fromisoformat(order[3])
        order_value = float(order[5])
        rem_id = remittance_map.get(order_id)

        n_deds = rng.choices([1, 2], weights=[80, 20])[0]
        for _ in range(n_deds):
            ded_type = rng.choice(dist_ded_types)
            if ded_type not in seed_deductions.KEPT:
                continue
            amount = round(order_value * rng.uniform(0.02, 0.10), 2)
            ded_date = po_date + timedelta(days=rng.randint(20, 50))
            if ded_date > WINDOW_END:
                continue

            deductions.append((
                None, dist_id, order_id, rem_id,
                ded_type, amount, str(ded_date),
            ))

    return deductions


def _month_floor(d: date) -> str:
    """First-of-month string, the chargeback table's month grain."""
    return str(date(d.year, d.month, 1))


def generate_operational_chargebacks(names, orders, shipments,
                                     lines_by_shipment, price_by_order_sku, due):
    """Distributor operational chargebacks triggered by real shipment
    events (Group C2). Replaces the legacy unconditional short_ship /
    late_delivery draws. Two causal categories, each drawn on the order's
    own stream (EVENT_CHARGEBACK_SEED, the order's name, the category; rule 11):

      short_ship — a shipment with shorted lines draws one assessment
        at the distributor's p(assess). Fine = rate × shorted value,
        clamped. SKU = largest-shortfall line; month = ship month.
      late_delivery — delivery past the order's due date, `due`
        {order: date}: the requested ship date in force plus A5.06's
        longest transit, so an agreed date change is not lateness.
        Design §1.6's "flexible delivery windows" are the low
        assessment, not zero enforcement. Fine =
        rate × shipped value. SKU = largest shipped-value line; month =
        delivery month.

    NO receiving_discrepancy category on this channel: there are no
    receipt lines (§1.6 — distributors report discrepancies via
    deductions; the legacy damaged rows remain that record).

    Draws happen only for triggering events. Shipments delivered after the data
    window (delivery_date NULL) cannot trigger delivery-side
    assessments.
    """
    order_by_id = {o[0]: o for o in orders}
    rows_short, rows_late = [], []

    for s in shipments:
        shipment_id, order_id = s[0], s[1]
        order = order_by_id[order_id]
        dist_id = order[1]
        key = DISTRIBUTOR_KEY[dist_id]
        slines = lines_by_shipment[shipment_id]

        shorted = [(sku, uo, us) for sku, uo, us, reason in slines
                   if reason is not None]
        if shorted:
            if keyed_rng(EVENT_CHARGEBACK_SEED, names[order_id], "short_ship").random() < DIST_SHORT_SHIP_CB_ASSESS[key]:
                shorted_value = sum(
                    (uo - us) * price_by_order_sku[(order_id, sku)]
                    for sku, uo, us in shorted)
                cb_sku = max(
                    shorted,
                    key=lambda l: (l[1] - l[2]) * price_by_order_sku[(order_id, l[0])],
                )[0]
                lo, hi = DIST_CHARGEBACK_CLAMP["short_ship"]
                amount = round(min(hi, max(lo, DIST_SHORT_SHIP_CB_RATE[key] * shorted_value)), 2)
                ship_date = date.fromisoformat(s[2])
                rows_short.append((_month_floor(ship_date), dist_id,
                                   "short_ship", cb_sku, amount))

        if s[3] is not None:
            delivery = date.fromisoformat(s[3])
            if delivery > due[order_id]:
                if keyed_rng(EVENT_CHARGEBACK_SEED, names[order_id], "late_delivery").random() < DIST_LATE_CB_ASSESS[key]:
                    shipped_value = sum(
                        us * price_by_order_sku[(order_id, sku)]
                        for sku, _uo, us, _r in slines)
                    shipped_lines = [(sku, us) for sku, _uo, us, _r in slines
                                     if us > 0]
                    cb_sku = max(
                        shipped_lines,
                        key=lambda l: l[1] * price_by_order_sku[(order_id, l[0])],
                    )[0]
                    lo, hi = DIST_CHARGEBACK_CLAMP["late_delivery"]
                    amount = round(min(hi, max(lo, DIST_LATE_CB_RATE[key] * shipped_value)), 2)
                    rows_late.append((_month_floor(delivery), dist_id,
                                      "late_delivery", cb_sku, amount))

    return rows_short + rows_late


def generate_event_deductions(names, orders, shipments, lines_by_shipment,
                              price_by_order_sku, remittance_map, due):
    """Short-ship and late-delivery deductions driven by fulfillment
    events (Group C2). Amounts are proportional to the event's
    dollar value (design §3.1):

      short_ship — rate × shorted value per shorted shipment (p=0.85:
        distributors short-pay incomplete POs slightly less reflexively
        than retail compliance programs).
      late_delivery — small admin fee proportional to order value for
        deliveries past the due date (same rule as the
        chargebacks, drawn apart from them).

    Each is drawn on the order's own stream (EVENT_DEDUCTION_SEED, the order's name, the event; rule 11). The rows come unnumbered.
    """
    order_by_id = {o[0]: o for o in orders}
    rows = []

    def _append(dist_id, order_id, ded_type, amount, ded_date):
        if ded_date > WINDOW_END:
            return
        rem_id = remittance_map.get(order_id)
        rows.append((
            None, dist_id, order_id, rem_id,
            ded_type, round(amount, 2), str(ded_date),
        ))

    for s in shipments:
        shipment_id, order_id = s[0], s[1]
        order = order_by_id[order_id]
        dist_id = order[1]
        slines = lines_by_shipment[shipment_id]
        ship_date = date.fromisoformat(s[2])
        delivery = date.fromisoformat(s[3]) if s[3] else None

        shorted = [(sku, uo, us) for sku, uo, us, reason in slines
                   if reason is not None]
        ded_rng = keyed_rng(EVENT_DEDUCTION_SEED, names[order_id], "short_ship")
        if shorted and ded_rng.random() < DIST_SHORT_SHIP_DED_ASSESS:
            shorted_value = sum(
                (uo - us) * price_by_order_sku[(order_id, sku)]
                for sku, uo, us in shorted)
            lo, hi = DIST_SHORT_SHIP_DED_CLAMP
            amount = min(hi, max(lo, DIST_SHORT_SHIP_DED_RATE * shorted_value))
            anchor = delivery if delivery else ship_date
            _append(dist_id, order_id, "short_ship", amount,
                    anchor + timedelta(days=ded_rng.randint(15, 45)))

        if delivery is not None:
            if delivery > due[order_id]:
                ded_rng = keyed_rng(EVENT_DEDUCTION_SEED, names[order_id], "late_otif")
                if ded_rng.random() < DIST_LATE_DED_ASSESS:
                    lo, hi = DIST_LATE_DED_CLAMP
                    amount = min(hi, max(lo, DIST_LATE_DED_RATE * float(order[5])))
                    _append(dist_id, order_id, "late_otif", amount,
                            delivery + timedelta(days=ded_rng.randint(15, 40)))

    return rows


def generate_chargebacks(ordered):
    """The damaged / pricing_error chargebacks, beside rows of the two reasons the caller drops (Group C2).
    `ordered` is {account: the SKUs it orders}.

    SKU distribution is quality-weighted (lower score → more
    chargebacks), on streams of the account's own (rule 11): how many a month has,
    then each one's reason, amount and product. Rows whose reason
    lands on short_ship/late_delivery are discarded by the caller and
    replaced by generate_operational_chargebacks.
    """
    defect = compute_defect_profile()

    weights = {a: [(101 - defect[s]["quality_score"]) ** 3.5 for s in skus] for a, skus in ordered.items()}

    reasons = ["short_ship", "pricing_error", "damaged", "late_delivery"]
    rows = []
    current = WINDOW_START
    while current <= WINDOW_END:
        month_date = date(current.year, current.month, 1)
        for dist in DISTRIBUTORS:
            if current.year not in account_targets(dist["distributor_id"]):
                continue   # not on the roster this year (A1.10)
            did = dist["distributor_id"]
            n_cbs = keyed_rng(DEFECT_CHARGEBACK_SEED, did, current.year, current.month).randint(0, 3)
            for i in range(n_cbs):
                rng = keyed_rng(DEFECT_CHARGEBACK_SEED, did, current.year, current.month, i)
                reason = rng.choice(reasons)
                amount = round(rng.uniform(100, 3000), 2)
                sku = rng.choices(ordered[did], weights=weights[did])[0]
                rows.append((str(month_date), dist["distributor_id"], reason, sku, amount))
        if current.month == 12:
            current = date(current.year + 1, 1, 1)
        else:
            current = date(current.year, current.month + 1, 1)
    return rows


def standing_pos(cur) -> list:
    """[(account, seed_po_revisions.Order)]: the distributors' POs as they stand after every revision, before any ships."""
    plan = po.wholesale(wholesale_orders(cur, [d["distributor_id"] for d in DISTRIBUTORS], wholesale_price),
                        wholesale_price)
    seed_plant_hold.apply("distributor", [o for _, o in plan])  # A10.07's cuts, once the plant's calendar has settled them
    return plan


def main():
    print("Connecting to Postgres...")
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = False
    cur = conn.cursor()

    print("\nGenerating distributor orders and lines...")
    plan = standing_pos(cur)
    lives = [o for _, o in plan]
    orders, lines = generate_orders_and_lines(plan)
    names = seed_deductions.order_names((o[0], o[1], o[3]) for o in orders)   # what every draw below is keyed on
    copy_rows(cur, "raw.distributor_orders",
              ["order_id", "distributor_id", "po_number", "po_date",
               "total_units", "total_value", "requested_ship_date",
               "order_status", "cancelled_date", "cancelled_by"],
              [(*row, str(o.requested), *o.columns) for row, o in zip(orders, lives)])
    print(f"  distributor_orders: {len(orders)} rows")

    copy_rows(cur, "raw.distributor_order_lines",
              ["order_id", "sku", "units_ordered", "unit_price", "line_total",
               "units_originally_requested", "units_current", "units_acknowledged", "revision_count", "is_cancelled"],
              [(*row, *ln.columns) for row, ln in zip(lines, [ln for o in lives for ln in o.lines])])
    print(f"  distributor_order_lines: {len(lines)} rows")
    revisions = po.table_rows("distributor_order_id", [(row[0], o) for row, o in zip(orders, lives)])
    copy_rows(cur, "raw.po_revisions", po.COLUMNS, revisions)
    print(f"  po_revisions, distributors: {len(revisions)} rows")
    print("\n".join(po.report([(SHARE_ACCOUNT[account], o) for account, o in plan], realism_bundle.load())))

    account = {o[0]: o[1] for o in orders}
    listed = sorted({(l[1], account[l[0]]) for l in lines})      # a distributor carries what it orders
    copy_rows(cur, "raw.sku_distributors", ["sku", "distributor_id"], listed)
    print(f"  sku_distributors: {len(listed)} rows")

    print("Generating shipments...")
    defect = compute_defect_profile()
    eligible_share = sum(defect[l[1]]["quality_score"] < EVIDENCE_DQ_STRONG_MIN for l in lines) / len(lines)

    shipments, shipment_lines = generate_shipments(
        orders, lives, names, defect, eligible_share)
    copy_rows(cur, "raw.distributor_shipments",
              ["shipment_id", "order_id", "ship_date", "delivery_date",
               "carrier", "units_shipped"],
              shipments)
    print(f"  distributor_shipments: {len(shipments)} rows")

    copy_rows(cur, "raw.distributor_shipment_lines",
              ["shipment_id", "sku", "units_ordered", "units_shipped",
               "shortfall_reason", "units_originally_requested"],
              shipment_lines)
    print(f"  distributor_shipment_lines: {len(shipment_lines)} rows")

    lines_by_shipment = defaultdict(list)
    for sid, sku, units_ordered, units_shipped, reason, _original in shipment_lines:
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
    accrued = seed_over_settlement.accrued(orders, billed_value, lambda a, y: trade_rate(DISTRIBUTOR_KEY[a], y - WINDOW_START.year))
    psycopg2.extras.execute_values(cur, """UPDATE raw.distributor_orders AS o SET trade_allowance = v.trade::numeric
           FROM (VALUES %s) AS v (trade, id) WHERE o.order_id = v.id""", [(t, o) for o, t in accrued.items()])

    print("Generating remittance skeletons...")
    legacy_remittances, rem_map, rem_meta = generate_remittances(orders, billed_value, {s[1]: s[2] for s in shipments})
    skeleton_rows = [
        (r[0], r[1], r[2], r[3], r[4], r[5], 0, 0, 0)
        for r in legacy_remittances
    ]
    copy_rows(cur, "raw.distributor_remittances",
              ["remittance_id", "distributor_id", "received_date",
               "gross_amount", "net_amount", "total_deductions",
               "trade_allowance", "chargebacks_applied", "timing_residual"],
              skeleton_rows)
    print(f"  remittance skeletons: {len(legacy_remittances)} (placeholder amounts; finalized in Group E)")

    # ── Group C2: causal distributor money tables ────────────────────
    print("Generating deductions...")
    due = {row[0]: o.due for row, o in zip(orders, lives)}
    billed = {s[1] for s in shipments}   # a cancelled PO deducts nothing
    kept_deductions = [d for d in generate_deductions(orders, names, rem_map) if d[2] in billed]
    event_deductions = generate_event_deductions(
        names, orders, shipments, lines_by_shipment, price_by_order_sku,
        rem_map, due)
    # drawn here, so the plant's short-ships, deductions and chargebacks, go into A4.01's pool
    # together before any other row is placed beside them (owner, 2026-12-21: inside the pool, not on top of it). Every
    # event short_ship row on this channel is a plant short: distributors have no receipt lines. The pool is shared on purpose:
    # a year's is a share of what every distributor invoiced, so one that orders more resizes the others' (ruling 20261226-0500)
    event_cb = generate_operational_chargebacks(
        names, orders, shipments, lines_by_shipment, price_by_order_sku, due)
    po_year = {o[0]: int(o[3][:4]) for o in orders}
    invoiced = defaultdict(float)
    for order_id, v in billed_value.items():
        invoiced[po_year[order_id]] += v
    short_ded = [i for i, d in enumerate(event_deductions) if d[4] == "short_ship"]
    short_cb = [i for i, r in enumerate(event_cb) if r[2] == "short_ship"]
    pooled = seed_deductions.in_pool(
        [(date.fromisoformat(event_deductions[i][6]), event_deductions[i][5]) for i in short_ded]
        + [(date.fromisoformat(event_cb[i][0]), event_cb[i][4]) for i in short_cb], invoiced, realism_bundle.load())
    for i, v in zip(short_ded, pooled):
        event_deductions[i] = (*event_deductions[i][:5], v, *event_deductions[i][6:])
    for i, v in zip(short_cb, pooled[len(short_ded):]):
        event_cb[i] = (*event_cb[i][:4], v, *event_cb[i][5:])
    others = kept_deductions + event_deductions
    ship_day = {s[1]: date.fromisoformat(s[2]) for s in shipments}
    structural = [(None, account[order_id], order_id, rem_map.get(order_id), kind, amount, str(day))
                  for order_id, kind, amount, day in seed_deductions.structural(
                      init_rng(seed_deductions.DISTRIBUTOR_SEED),
                      [(o[0], date.fromisoformat(o[3]), ship_day[o[0]], billed_value[o[0]], names[o[0]]) for o in orders if o[0] in ship_day],
                      [(d[2], d[4], float(d[5])) for d in others], realism_bundle.load())]
    # numbered by date across every source, so an id says nothing about which draw wrote the row
    deductions = [(f"DD-{n:06d}", *d[1:]) for n, d in
                  enumerate(sorted(others + structural, key=lambda d: (d[6], d[2], d[4], d[5])), 1)]
    copy_rows(cur, "raw.distributor_deductions",
              ["deduction_id", "distributor_id", "order_id", "remittance_id",
               "deduction_type", "amount", "deduction_date"],
              deductions)
    print(f"  distributor_deductions: {len(deductions)} rows "
          f"({len(kept_deductions)} trade + {len(event_deductions)} event-driven + {len(structural)} structural)")

    print("Generating chargebacks...")
    account_of = {o[0]: o[1] for o in orders}
    ordered = defaultdict(set)
    for l in lines:
        ordered[account_of[l[0]]].add(l[1])
    legacy_cb = generate_chargebacks({a: sorted(s) for a, s in ordered.items()})
    kept_cb = [r for r in legacy_cb if r[2] in ("damaged", "pricing_error")]
    chargebacks = kept_cb + event_cb
    copy_rows(cur, "raw.distributor_chargebacks",
              ["month", "distributor_id", "reason", "sku", "amount"],
              chargebacks)
    print(f"  distributor_chargebacks: {len(chargebacks)} rows "
          f"({len(kept_cb)} quality-linked legacy + {len(event_cb)} event-driven; "
          f"{len(legacy_cb) - len(kept_cb)} operational dropped)")

    # ── Group E: causal remittance reconstruction (§3.3) ────────────
    print("Finalizing remittances (Group E)...")
    final_remittances, dist_known, dist_shortfall, carried = finalize_remittances(
        legacy_remittances, rem_meta, deductions, chargebacks)
    seed_payment_carry.record(conn, cur, "distributor", carried)
    # One statement, not one per row (bulk write, owner 2026-12-17); the same values land in the same columns.
    psycopg2.extras.execute_values(cur, """UPDATE raw.distributor_remittances AS r
           SET net_amount = v.net::numeric, total_deductions = v.ded::numeric,
               trade_allowance = v.trade::numeric, chargebacks_applied = v.cb::numeric,
               timing_residual = v.resid::numeric
           FROM (VALUES %s) AS v (net, ded, trade, cb, resid, id)
           WHERE r.remittance_id = v.id""",
        [(row[4], row[5], row[6], row[7], row[8], row[0]) for row in final_remittances])
    dist_classif = dist_known / dist_shortfall * 100 if dist_shortfall > 0 else 100
    dist_residual_pct = (dist_shortfall - dist_known) / dist_shortfall * 100 if dist_shortfall > 0 else 0
    print(f"  distributor_remittances: {len(final_remittances)} rows")
    print(f"\n  === Classification rate: {dist_classif:.2f}% (target >=97%) ===")
    print(f"  === Residual: {dist_residual_pct:.2f}% of shortfall (target 1-3%) ===\n")

    conn.commit()
    print("\nDistributor pipeline committed.")
    cur.close()
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
