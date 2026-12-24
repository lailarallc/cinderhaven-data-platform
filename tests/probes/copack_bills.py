"""Can co-packer invoices follow a world's own lots (owner, 2026-12-24)? Each world's co-packed lots against the daily cash
ledger's co-pack purchases, and what paying lot-made bills from the ledger's cash does to lateness and to cash paid."""
from collections import defaultdict
from datetime import date

RUNS = "SELECT run_id, supplier_id, completed_date, lot_cost::float8 FROM costing.fct_production_runs ORDER BY 1"
INVOICES = """SELECT invoice_id, supplier_id, run_id, invoice_date, due_date, NULL, invoice_type, goods_amount::float8,
              0.0, 0.0, 0.0 FROM costing.fct_supplier_invoices WHERE invoice_type IN ('copack', 'materials') ORDER BY 1"""


def measure(cur) -> dict:
    import realism_bundle
    import seed_costing as c
    bundle = realism_bundle.load()
    cur.execute(RUNS)
    runs = [r for r in cur.fetchall() if date(2023, 1, 1) <= r[2] <= date(2025, 12, 31)]
    cur.execute(INVOICES)
    invoices = [tuple(r) for r in cur.fetchall()]
    co = set(c.COPACKER_ID.values())
    found = defaultdict(float)
    for _, sid, day, cost in runs:
        found[f"{day.year} {'co-packed' if sid in co else 'in-house'} lots"] += cost
        found[f"{day.year} co-packed runs"] += sid in co
    for r in invoices:
        found[f"{r[3].year} {r[6]} invoiced"] += r[7]
    for y in (2023, 2024, 2025):
        found[f"{y} co-pack lots less invoices"] = found[f"{y} co-packed lots"] - found[f"{y} copack invoiced"]
    materials = [r for r in invoices if r[6] == "materials"]
    from_lots = [(f"LOT-{rid}", sid, rid, day, None, None, "copack", cost, 0.0, 0.0, 0.0) for rid, sid, day, cost in runs if sid in co]
    paid = {}
    for name, rows in (("ledger", invoices), ("lots", from_lots + materials)):
        try:
            planned = c.plan(bundle, rows)
        except RuntimeError:                     # a bill is still unpaid at the ledger's last run
            found[f"{name}: bills left unpaid"] = 1
            continue
        late, flow = defaultdict(int), defaultdict(float)
        for r in planned:
            who = "co-packers" if r[1] in co else "materials"
            late[who, r[5].year] = max(late[who, r[5].year], (r[5] - r[4]).days)
            flow[r[5]] += r[7]
        found |= {f"{name}: {w} worst days past terms {y}": v for (w, y), v in late.items() if y <= 2025}
        paid[name] = flow
    if len(paid) == 2:
        gap, widest = 0.0, [0.0, 0.0]
        for day in sorted(set(paid["ledger"]) | set(paid["lots"])):
            gap += paid["lots"].get(day, 0.0) - paid["ledger"].get(day, 0.0)
            widest = [min(widest[0], gap), max(widest[1], gap)]
            if day.year <= 2025:
                found[f"{day.year} cash paid above the ledger, cumulative at year end"] = gap
        found["cash paid above the ledger, lowest"], found["cash paid above the ledger, highest"] = widest
    return {k: round(float(v), 2) for k, v in sorted(found.items())}
