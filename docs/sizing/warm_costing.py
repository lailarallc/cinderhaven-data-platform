"""Ruling 20261221-1055, condition 4: what the outage warm start moves on the costing side at seed 0, before any fixture or run.
Reads the harness database's built world and reruns seed_costing.simulate on it to tag each run; prints costing figures only
(the anchored stockout weeks are truth-derived: never printed). From a worktree, after `python tests/seed_runs.py --seeds 1`:
    python docs/sizing/warm_costing.py NAME        adds the column NAME to docs/sizing/warm_costing.json"""
import collections as C
import json
import sys
from datetime import date
from pathlib import Path
sys.path[:0] = ["tests", "generation"]
import pc_guard; pc_guard.require("a sizing")
import harness
import psycopg2
import psycopg2.extras
import realism_bundle
import seed_costing as sc

v = harness.harness_values()
harness.guard(v)
r = {}
with psycopg2.connect(harness.dsn(v), connect_timeout=5) as conn:
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    products, demand, _shipped, _ubm, outs, slug, _stores, sales = sc.load_inputs(cur)

    def rows(sql):
        cur.execute(sql)
        return [tuple(x.values()) for x in cur.fetchall()]
    built = rows("select sku, scheduled_date, units_produced, run_reason from costing.fct_production_runs order by run_id")
    r["units made by year"] = {str(int(y)): int(n) for y, n in rows(
        "select extract(year from completed_date) y, sum(units_produced) from costing.fct_production_runs group by 1 order by 1")}
    r["is_stockout share by year"] = {str(int(y)): round(float(s), 4) for y, s in rows(
        "select extract(year from snapshot_date) y, avg(is_stockout::int) from costing.fct_inventory_snapshot group by 1 order by 1")}
    r["cost of goods by year, $M"] = {str(int(y)): round(float(s) / 1e6, 3) for y, s in rows("""
        select extract(year from s.sold_on) y, sum(s.units * r.lot_cost / r.units_produced) from costing.fct_lot_shipments s
        join costing.dim_inventory_lots l using (lot_code) join costing.fct_production_runs r using (run_id) group by 1 order by 1""")}
    r["year-end stock on hand, units"] = {str(d): int(n) for d, n in rows("""
        select snapshot_date, sum(units_on_hand) from costing.fct_inventory_snapshot where snapshot_date in
        (select max(snapshot_date) from costing.fct_inventory_snapshot group by extract(year from snapshot_date)) group by 1 order by 1""")}
    r["supplier invoices paid past terms: count, first, last paid"] = [str(x) for x in rows(
        "select count(*), min(paid_date), max(paid_date) from costing.fct_supplier_invoices where paid_date > due_date + 7")[0]]
    r["scan units by year"] = {str(int(y)): int(n) for y, n in rows(
        "select extract(year from week_ending) y, sum(units_sold) from raw.scan_data group by 1 order by 1")}
bundle = realism_bundle.load()
runs = sc.simulate(products, demand, sales, outs, slug, None)[0]
assert [(x[1], x[3], x[5], x[6]) for x in runs] == built, "the rerun is not the built world"
weeks = sc.week_ends({w for d in demand.values() for w in d}, max(x["sold_on"] for s in sales.values() for x in s))
at, lead, tags = {w: i for i, w in enumerate(weeks)}, sc.LEAD_TIME_DAYS // 7, C.Counter()
held = {sku: {i for w in ws if w in at for i in range(max(0, at[w] - lead - 2), at[w] + 1)} for sku, ws in outs.items()}
for _rid, sku, _s, day, _done, _units, reason in runs:
    tag = ("launch" if reason == "launch_build" else "hold-back" if at[day] in held.get(sku, ()) else
           "slug" if sku in slug and date(2024, 1, 1) <= day <= date(2024, 6, 30) else "plain")
    tags[f"{tag}, {day.year}" if tag == "hold-back" else tag] += 1
r["production runs"], r["runs by tag"] = len(runs), dict(sorted(tags.items()))
path = Path(__file__).with_suffix(".json")
table = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
table[sys.argv[1]] = r
path.write_text(json.dumps(table, indent=1) + "\n", encoding="utf-8", newline="\n")
print(json.dumps(r, indent=1))
