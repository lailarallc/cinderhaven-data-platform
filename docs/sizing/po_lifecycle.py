"""Ruling 20261221-1500, conditions 4, 11 and 12: the PO lifecycle's slice table at seed 0, for owner review. Reads the harness
database's built world and the vendored registry; prints and saves public figures only. From a worktree, after
`python tests/seed_runs.py --seeds 1`:
    python docs/sizing/po_lifecycle.py NAME        adds the column NAME to docs/sizing/po_lifecycle.json

Not here, because the world does not hold it: cancels dropped and line cancels turned into cuts are printed by the seeders as
they run ("not kept as drawn"). A4.02's buckets are read from truth, so U11's suite judges them on its own side."""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
sys.path[:0] = ["tests", "generation"]
import late_fines
import po_terms
import rate_queries
import realism_bundle
import seed_po_revisions as po
import seed_runs
from order_plan import ACCOUNT
from seed_config import WINDOW_START

YEARS = [WINDOW_START.year + t for t in range(3)]
CHANNELS = (("retailer", "retailer_id", "order_id"), ("distributor", "distributor_id", "distributor_order_id"),
            ("small_account", "'small'", "n37_order_id"))
ORDERS = " union all ".join(f"select '{c}' as channel, order_id, {who} as account, extract(year from po_date)::int as y, total_value"
                            f" from raw.{c}_orders" for c, who, _ in CHANNELS)
REVISIONS = " union all ".join(
    f"select '{c}' as channel, {key} as order_id, initiated_by, revision_type, units_before, units_after"
    f" from raw.po_revisions where {key} is not null" for c, _, key in CHANNELS)
LATE = " union all ".join(f"select s.ship_date, l.units_shipped, ol.unit_price from raw.{c}_shipment_lines l"
                          f" join raw.{c}_shipments s using (shipment_id) join raw.{c}_order_lines ol"
                          " on ol.order_id = s.order_id and ol.sku = l.sku" for c, _, _ in CHANNELS)
GOODS = """select extract(year from s.sold_on)::int, sum(s.units * r.lot_cost / r.units_produced) from costing.fct_lot_shipments s
    join costing.dim_inventory_lots l using (lot_code) join costing.fct_production_runs r using (run_id) group by 1 order by 1"""


def table(cur, b) -> dict:
    """{section: {row: figure}}, every section by window year where it has one."""
    def rows(sql):
        cur.execute(sql)
        return cur.fetchall()
    name = lambda a: ACCOUNT.get(a, "small")  # noqa: E731
    out = {}

    # condition 4: rows drawn beside what the registry's rates give, Cinderhaven's less its data_defect share
    pos = {(name(a), y): n for a, y, n in rows(f"select account, y, count(*) from ({ORDERS}) o group by 1, 2")}
    drawn, by_account = Counter(), Counter()
    for a, y, who, kind, n in rows(f"select o.account, o.y, r.initiated_by, r.revision_type, count(*) from ({REVISIONS}) r"
                                   f" join ({ORDERS}) o using (channel, order_id) group by 1, 2, 3, 4"):
        drawn[y, who, kind] += n
        by_account[name(a), who, kind] += n
    want, cancels, reasons = Counter(), defaultdict(float), po.CINDERHAVEN_REASONS
    ours = 1 - reasons["data_defect"] / sum(reasons.values())
    for (a, y), n in pos.items():
        for (who, kind), rate in po.rates(a, y - YEARS[0], b)["expected"].items():
            part = n * rate * (ours if who == po.CINDERHAVEN else 1)
            want[y, who, kind] += part
            if kind.startswith("cancel"):
                cancels[a, who, kind] += part
    out["revision rows, drawn / expected"] = {
        f"{y} {who} {kind}": [drawn[y, who, kind], round(n, 1)] for (y, who, kind), n in sorted(want.items()) if n}
    out["cancels kept / A5.07's, by account"] = {
        " ".join(k): [by_account[k], round(n, 1)] for k, n in sorted(cancels.items())}
    out["increases of one case, outside A5.04's range"] = dict(sorted(Counter(
        name(a) for a, before, after in rows(f"select o.account, r.units_before, r.units_after from ({REVISIONS}) r"
                                             f" join ({ORDERS}) o using (channel, order_id) where r.revision_type = 'increase'")
        if after - before > before * b.constant("group10_floors", "A504_INCREASE")[1] / 100).items()))
    terms, a512 = po_terms.measure(cur), po_terms.centres(b)
    out["A5.12's terms, % of original units, built / registered"] = {k: [round(v, 3), round(a512[k], 3)] for k, v in terms.items()}

    # condition 11: the first-order checks the late fines reach. A4.02 is truth's; the P&L and the hold are group 9's ledger
    gross = dict(rows(f"select y, sum(total_value) from ({ORDERS}) o where channel <> 'small_account' group by 1"))
    kinds = defaultdict(list)
    for y, kind, v in rows("select extract(year from deduction_date)::int, deduction_type, sum(amount) from ("
                           "select deduction_date, deduction_type, amount from raw.retailer_deductions union all"
                           " select deduction_date, deduction_type, amount from raw.distributor_deductions) d group by 1, 2"):
        kinds[y].append((kind, v))
    types, a401 = frozenset(b.constant("group10_floors", "A405_SHARE")), b.constant("group10_floors", "OPDED")
    out["A4.01, operational deductions as % of retailer and distributor gross, built / registered"] = {
        str(y): [round(100 * rate_queries.deduction_rate(kinds[y], float(gross[y]), types), 3), 100 * a401[t]]
        for t, y in enumerate(YEARS)}
    out["A4.14, trade's share of all gross, and its terms"] = {k: round(v[0], 4) for k, v in seed_runs.trade_terms(cur).items()}
    out["EBITDA by year, $M: group 9's ledger, which this world does not feed"] = {
        str(y): round(float(v), 3) for y, v in zip(YEARS, b.constant("group9_ledger", "pnl")()["ebitda"])}
    out["the supplier hold's first day: group 9's ledger, which this world does not feed"] = str(
        b.constant("group10_floors", "hold_day")())

    # condition 12
    out["late and OTIF dollars, chargebacks / deductions / A10.11's (it prints y3)"] = {
        str(y): [round(float(cb), 2), round(float(ded), 2), round(late_fines.registered(b, y - YEARS[0]), 2) if y in YEARS else None]
        for y, cb, ded in rows(late_fines.SQL)}

    units, dollars = rows(f"select coalesce(sum(units_shipped), 0), coalesce(sum(units_shipped * unit_price), 0) from ({LATE}) s"
                          f" where ship_date > date '{YEARS[-1]}-12-31'")[0]
    out[f"shipped after 31 Dec {YEARS[-1]}"] = {"units": int(units), "invoiced dollars": round(float(dollars), 2)}
    out["cost of goods by year"] = {str(y): round(float(v), 2) for y, v in rows(GOODS)}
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
