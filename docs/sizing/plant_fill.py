"""U10, the plant's stockouts and the fill they cause: the before-and-after table at seed 0 (ruling 20261221-1500, condition 9),
for owner review. Reads the harness database's built world and the vendored registry; prints and saves public figures only
(raw, costing and marts; nothing from truth). Run it once on a world built from the branch's base and once on a world built
from the branch, each from its own worktree, after `python tests/seed_runs.py --seeds 1`:
    python docs/sizing/plant_fill.py NAME        adds the column NAME to docs/sizing/plant_fill.json

Never on production: harness.guard refuses any database but the harness's.

What it shows, by window year:
- A1.01's gross on every channel, wholesale read on what shipped and was invoiced (owner, 2026-12-21; company_character's
  CHANNELS), beside A1.01's ladder and A1.02's rates; wholesale units shipped, dollars shipped and ordered, and the orders at
  A5.11's registered fill, which is the ladder when the orders are derived from it (seed_ladder.order_dollars);
- each account's share of wholesale invoiced beside A5.38's, and its dollars less A1.01's ladder through that share (a
  report, no pass mark: tests/invoiced_terms.py's `accounts`);
- A4.01's pool: every deduction type and every chargeback reason by year, and the rate of A4.05's ten, both kinds of row, on
  every channel's gross invoiced (tests/rate_queries.py's check);
- short-ship deductions and chargebacks, retailer and distributor;
- cost of goods (costing's lot shipments);
- A5.11's internal fill, A5.12's fill_failure and A5.21's plant stockout share, built beside registered;
- internal fill in November and December beside the rest of the year (A7.19's Q4 dip);
- the size-weeks drawn out at the plant, honoured and refused (seed_plant_calendar settled again on the built world), with the
  share drawn and honoured beside A5.21's, and whether the weeks honoured are the weeks the shelf ended empty;
- the plant's shorted size-weeks whose shelf did not end empty (A5.21: a fill miss without a stockout week is a defect);
- what is left red on the two acceptance tests (tests/acceptance/test_production_runs.py), by size and year, each with
  the test it fails and its cause read from the data alone (`residuals`). Nothing is invented to clear them.
The rule holds at week ends: a stockout week is one the shelf ends empty. Inside it the shelf still holds what that week's
online orders take, and they ship; only wholesale lines are shorted. An outage can start in weeks before the one a line is
shorted in, when the size had already sold out and nobody ordered it: those weeks end empty and count in A5.21's share.
The hold's dates, EBITDA, the November peak and the owners' note are group 9's ledger, which this world does not feed; they
print as the registry's (condition 5 is measured by the coordinator), beside what the world itself gives toward each: the
P&L lines it writes (gross invoiced, cost of goods, deductions and chargebacks, trade), wholesale cash remitted by month,
supplier invoices by month, and finished goods on hand at each month's end, at actual cost.
"""
import json
import sys
from pathlib import Path

sys.path[:0] = ["tests", "generation", "tests/acceptance"]
import invoiced_terms
import plant_terms
import rate_queries
import realism_bundle
from company_character import CHANNELS, ladder_rates
from test_production_runs import SHORTED, SOLD, emptied_by_a_load, minimum_runs, read_loads, unrefilled, unstocked_misses

YEARS = (2023, 2024, 2025)
SHIPPED = " union all ".join(
    f"select extract(year from o.po_date)::int as y, least(l.units_shipped, ol.units_current) as units_shipped, ol.unit_price from raw.{c}_shipment_lines l"
    f" join raw.{c}_shipments s using (shipment_id) join raw.{c}_orders o on o.order_id = s.order_id"
    f" join raw.{c}_order_lines ol on ol.order_id = s.order_id and ol.sku = l.sku"
    for c in ("retailer", "distributor", "small_account"))
PENALTIES = """
    select 'deductions', extract(year from deduction_date)::int, sum(amount) from (
        select deduction_date, amount from raw.retailer_deductions where deduction_type = 'short_ship'
        union all select deduction_date, amount from raw.distributor_deductions where deduction_type = 'short_ship') d group by 2
    union all select 'chargebacks', extract(year from month)::int, sum(amount) from (
        select month, amount from raw.retailer_chargebacks where reason = 'short_ship'
        union all select month, amount from raw.distributor_chargebacks where reason = 'short_ship') c group by 2"""
POOL = """
    select 'deduction ' || deduction_type, extract(year from deduction_date)::int, sum(amount) from (
        select deduction_type, deduction_date, amount from raw.retailer_deductions
        union all select deduction_type, deduction_date, amount from raw.distributor_deductions) d group by 1, 2
    union all select 'chargeback ' || reason, extract(year from month)::int, sum(amount) from (
        select reason, month, amount from raw.retailer_chargebacks
        union all select reason, month, amount from raw.distributor_chargebacks) c group by 1, 2"""
REMITTED = """select date_trunc('month', received_date)::date, sum(net_amount), sum(trade_allowance) from (
        select received_date, net_amount, trade_allowance from raw.retailer_remittances
        union all select received_date, net_amount, trade_allowance from raw.distributor_remittances
        union all select received_date, net_amount, trade_allowance from raw.small_account_remittances) r group by 1 order by 1"""
SUPPLIERS = """select date_trunc('month', invoice_date)::date, sum(goods_amount) from costing.fct_supplier_invoices
    group by 1 order by 1"""
ON_HAND = """select snapshot_date, sum(value_at_actual) from costing.fct_inventory_snapshot
    where snapshot_date in (select max(snapshot_date) from costing.fct_inventory_snapshot
                            group by date_trunc('month', snapshot_date)) group by 1 order by 1"""
GOODS = """select extract(year from s.sold_on)::int, sum(s.units * r.lot_cost / r.units_produced) from costing.fct_lot_shipments s
    join costing.dim_inventory_lots l using (lot_code) join costing.fct_production_runs r using (run_id) group by 1 order by 1"""
SEASON = plant_terms.SQL_FILL.replace("select extract(year", "select extract(month from o.po_date) >= 11 as late, extract(year"
                                     ).replace("group by 1", "group by 1, 2")


SHELF_TEST = "test_every_plant_short_falls_in_a_week_the_shelf_ends_empty"
RUN_TEST = "test_stockout_weeks_reconcile_to_production_timing"
FLOOR = "the run on the shelf was raised to A5.29's minimum: its stretch sold under the minimum run, so stock stays"
EARLY = "the week before a stockout week that no outage accounts for: that week has no run at its end"
OTHER = "neither: a defect, unexplained"


def residuals(shorted, empty, runs, last, gone, modes, least, sold, loaded=()) -> dict:
    """{test: {cause: {size: {year: size-weeks}}}} for what each of the two acceptance tests still fails on.

    `runs` is (size, completed day, units). A shorted size-week with stock on the shelf fails SHELF_TEST; it is FLOOR when
    the last run completed by that week made exactly A5.29's minimum for the size's mode. An empty size-week with no run
    completing in it and no outage it starts (`unrefilled`), nor in `loaded`, the weeks an over-shipped load emptied, fails RUN_TEST; it is EARLY when the size is shorted at the
    plant the week after."""
    from datetime import date, timedelta
    done = {}
    for sku, day, units in runs:
        done.setdefault(sku, []).append((day, units))
    out = {SHELF_TEST: {}, RUN_TEST: {}}

    def add(test, cause, sku, week):
        year = out[test].setdefault(cause, {}).setdefault(sku, {})
        year[str(week.year)] = year.get(str(week.year), 0) + 1
    weeks = set(shorted)
    for miss in unstocked_misses(shorted, empty):
        sku, week = miss.split(" ")
        week = date.fromisoformat(week)
        before = [u for d, u in sorted(done.get(sku, [])) if d < week]   # a run completing in the week is received after it
        add(SHELF_TEST, FLOOR if before and before[-1] == least[modes[sku]] else OTHER, sku, week)
    for left in unrefilled(empty, {s: [d for d, _ in r] for s, r in done.items()}, last, gone, sold, shorted, loaded=loaded):
        sku, week = left.split(" ")
        week = date.fromisoformat(week)
        add(RUN_TEST, EARLY if (sku, week + timedelta(days=7)) in weeks else OTHER, sku, week)
    return out


def calendar(cur, empty: set) -> dict:
    """{year: [drawn, honoured, refused by reason]}, and the honoured weeks against the weeks the built shelf ended empty."""
    import seed_plant_calendar as cal
    verdicts = cal.settled(cur.connection)
    out = {}
    for y in YEARS:
        at = [why for v in verdicts.values() for w, why in v.items() if w.year == y]
        cur.execute("select count(*) from costing.fct_inventory_snapshot left join (select unnest(%s::text[]) as sku,"
                    " unnest(%s::date[]) as gone) g using (sku) where extract(year from snapshot_date) = %s"
                    " and (g.gone is null or snapshot_date < g.gone)",
                    (list(cal.DISCONTINUED), list(cal.DISCONTINUED.values()), y))
        n = cur.fetchone()[0]
        out[str(y)] = {"drawn": len(at), "honoured": at.count(None), "size-weeks": n,
                       "share drawn / honoured, %": [round(100 * len(at) / n, 3), round(100 * at.count(None) / n, 3)],
                       "refused": {r: at.count(r) for r in cal.REFUSALS}}
    honoured = {(s, w) for s, ws in cal.honoured(verdicts).items() for w in ws}
    out["honoured, not empty / empty, not honoured"] = [len(honoured - empty), len(empty - honoured)]
    return out


def table(cur, b) -> dict:
    """{section: {row: figure}}."""
    def rows(sql, *args):
        cur.execute(sql, args or None)
        return cur.fetchall()
    g9 = lambda n: b.constant("group9_ledger", n)  # noqa: E731
    out = {}

    gross = {}
    for channel, (tbl, day, dollars) in CHANNELS.items():
        for y, v in rows(f"select extract(year from {day})::int, sum({dollars}) from {tbl} group by 1"):
            if y in YEARS:
                gross[y] = gross.get(y, 0.0) + float(v)
    ladder, rates = list(g9("GROSS")), ladder_rates(b)
    out["A1.01's gross, wholesale shipped and invoiced, $M: built / A1.01's ladder / A1.02's rate"] = {
        str(y): [round(gross.get(y, 0.0) / 1e6, 3), round(float(ladder[t]), 3), round(rates[t], 4)] for t, y in enumerate(YEARS)}
    shipped = {y: (int(u), float(v)) for y, u, v in rows(
        f"select y, sum(units_shipped), sum(units_shipped * unit_price) from ({SHIPPED}) s group by 1")}
    ordered = {y: float(v) for y, v in rows(
        "select extract(year from po_date)::int, sum(total_value) from (select po_date, total_value from raw.retailer_orders"
        " union all select po_date, total_value from raw.distributor_orders union all select po_date, total_value"
        " from raw.small_account_orders) o group by 1")}
    fill = b.constant("group10_floors", "A511_INTERNAL")
    out["wholesale: units shipped / dollars shipped $M / dollars ordered $M / ordered at A5.11's fill $M / ladder $M"] = {
        str(y): [shipped.get(y, (0, 0.0))[0], round(shipped.get(y, (0, 0.0))[1] / 1e6, 3), round(ordered.get(y, 0.0) / 1e6, 3),
                 round(ordered.get(y, 0.0) * fill[t] / 100 / 1e6, 3), round(float(ladder[t]) * (1 - g9("S_DTC")), 3)]
        for t, y in enumerate(YEARS)}
    by_account = {}
    for key, v in invoiced_terms.accounts(cur, b).items():
        at, reading = key.split(", ", 1)
        by_account.setdefault(at, {})[reading] = round(v, 3 if reading.endswith("%") else 0)
    out["wholesale invoiced by account and year: share built and registered (A5.38), and $ off A1.01's ladder"] = by_account
    pool = {}
    for kind, y, v in rows(POOL):
        if y in YEARS:
            pool.setdefault(kind, {})[str(y)] = round(float(v), 2)
    out["A4.01's pool by type and year, $ (deductions, retailer and distributor; chargebacks by reason)"] = pool
    a405 = set(b.constant("group10_floors", "A405_SHARE"))
    typed, everyone = rate_queries.read_by_year(cur.connection)
    out["A4.05's ten types, deductions and chargebacks, % of every channel's gross invoiced (A4.01: 4.5 / 5.25 / 6.0)"] = {
        str(y): round(100 * rate_queries.deduction_rate(typed.get(y, []), everyone[y], a405), 3) for y in YEARS}
    pen = {}
    for kind, y, v in rows(PENALTIES):
        pen.setdefault(str(y), {})[kind] = round(float(v), 2)
    out["short-ship penalties, retailer and distributor, $"] = {y: pen.get(y, {}) for y in map(str, YEARS)}
    out["cost of goods by year, $"] = {str(y): round(float(v), 2) for y, v in rows(GOODS)}

    built, want = plant_terms.measure(cur), plant_terms.centres(b)
    out["the plant's terms, % built / registered (A5.21, A5.12, A5.11)"] = {k: [round(v, 3), round(want[k], 3)]
                                                                           for k, v in built.items()}
    season = {}
    for late, y, _ff, fill in rows(SEASON):
        season.setdefault(f"y{y}", {})["Nov-Dec" if late else "Jan-Oct"] = round(float(fill), 3)
    out["internal fill by season, % (A7.19: Nov-Dec 2 points under the rest)"] = season
    shorted, empty = rows(SHORTED), rows("select sku, snapshot_date from costing.fct_inventory_snapshot where units_on_hand = 0")
    out["shorted size-weeks with stock on the shelf / all shorted size-weeks"] = [
        len(unstocked_misses(shorted, empty)), len(set(shorted))]
    import seed_config
    made = {(s, w) for s, w in empty if s not in seed_config.DISCONTINUED or w < seed_config.DISCONTINUED[s]}
    out["the plant's size-weeks: drawn, honoured, refused"] = calendar(cur, made)
    last = rows("select max(snapshot_date) from costing.fct_inventory_snapshot")[0][0]
    out["left red on the plant's two acceptance tests: {test: {cause: {size: {year: size-weeks}}}}"] = residuals(
        shorted, empty, rows("select sku, completed_date, units_produced from costing.fct_production_runs"), last,
        dict(seed_config.DISCONTINUED), {p["sku"]: p["mode"] for p in seed_config.ALL_PRODUCTS}, minimum_runs(), rows(SOLD),
        emptied_by_a_load(empty, *read_loads(cur)))
    out["EBITDA by year, $M: group 9's ledger, which this world does not feed"] = [
        round(float(v), 3) for v in g9("pnl")()["ebitda"]]
    out["the supplier hold's first day: group 9's ledger"] = str(b.constant("group10_floors", "hold_day")())
    out["the November peak: group 9's ledger, an input it derives"] = dict(
        (k, v) for k, v, _why in g9("INPUTS")).get("peak month")
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    out["the owners' note, $M, and the day it lands: group 10's, on group 9's ledger"] = [
        g10("note")(g10("call_size")(g10("call_date")())), str(g10("call_date")())]
    cash = rows(REMITTED)
    out["wholesale cash remitted by month, $: net / trade allowance (toward the hold and the peak)"] = {
        str(m): [round(float(n or 0), 2), round(float(t or 0), 2)] for m, n, t in cash}
    out["supplier invoices by month, goods $ (toward the hold)"] = {str(m): round(float(v), 2) for m, v in rows(SUPPLIERS)}
    out["finished goods on hand at each month's last snapshot, $ at actual (toward the November peak)"] = {
        str(d): round(float(v), 2) for d, v in rows(ON_HAND)}
    return out


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    import harness
    import psycopg2
    v = harness.harness_values()
    harness.guard(v)
    with psycopg2.connect(harness.dsn(v), connect_timeout=5) as conn, conn.cursor() as cur:
        found = table(cur, realism_bundle.load())
    path = Path(__file__).with_suffix(".json")
    saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    saved[sys.argv[1]] = found
    path.write_text(json.dumps(saved, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(found, indent=1))
