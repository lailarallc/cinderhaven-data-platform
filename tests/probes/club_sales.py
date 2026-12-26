"""Store sales by account and year, and Costco's clubs in more detail, before and after its clubs stop selling a size that has run out (owner,
2026-12-26). Raw only. Nothing is judged."""
SALES = """SELECT coalesce(s.retailer_id, s.distributor_id), extract(year FROM d.week_ending)::int, sum(d.units_sold)::float8,
           sum(d.dollars_sold)::float8 FROM raw.scan_data d JOIN raw.stores s USING (store_id) GROUP BY 1, 2 ORDER BY 1, 2"""
CLUBS = """SELECT count(DISTINCT (d.store_id, d.week_ending)), sum(d.dollars_sold)::float8, count(*), count(*) FILTER (WHERE d.units_sold = 0)
           FROM raw.scan_data d JOIN raw.stores s USING (store_id) WHERE s.retailer_id = 'RET-COSTCO' AND d.week_ending <= '2025-12-31'"""
QUARTERS = """SELECT extract(quarter FROM d.week_ending)::int, sum(d.units_sold)::float8 FROM raw.scan_data d JOIN raw.stores s USING (store_id)
              WHERE s.retailer_id = 'RET-COSTCO' AND d.week_ending <= '2025-12-31' GROUP BY 1 ORDER BY 1"""
EMPTY = """SELECT count(*) FROM (SELECT d.sku, d.week_ending FROM raw.scan_data d JOIN raw.stores s USING (store_id)
           WHERE s.retailer_id = 'RET-COSTCO' GROUP BY 1, 2 HAVING sum(d.units_sold) = 0) x"""


def measure(cur) -> dict:
    cur.execute(SALES)
    out = {}
    for account, year, units, usd in cur.fetchall():
        out |= {f"{account} {year} units": units, f"{account} {year} $": usd}
    cur.execute(CLUBS)
    [(club_weeks, usd, rows, zero)] = cur.fetchall()
    out |= {"Costco $ a club-week": usd / club_weeks, "Costco rows at zero, %": 100 * zero / rows}
    cur.execute(QUARTERS)
    out |= {f"Costco units, quarter {q} of 2025": n for q, n in cur.fetchall()}
    cur.execute(EMPTY)
    out["Costco size-weeks with nothing sold anywhere"] = cur.fetchone()[0]
    return {k: round(float(v), 2) for k, v in out.items()}
