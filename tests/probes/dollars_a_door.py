"""The canon page's dollars-a-door table: each year's scan dollars, the doors that sold, dollars a door, and the change on the year before. Public rows."""

SQL = """SELECT extract(year FROM week_ending)::int, sum(dollars_sold)::float8, count(DISTINCT store_id) FILTER (WHERE units_sold > 0)
         FROM raw.scan_data WHERE week_ending BETWEEN '2023-01-01' AND '2025-12-31' GROUP BY 1 ORDER BY 1"""


def measure(cur) -> dict:
    cur.execute(SQL)
    found, was = {}, None
    for year, dollars, doors in cur.fetchall():
        found |= {f"{year} scan dollars": round(dollars, 2), f"{year} selling doors": doors, f"{year} dollars a door": round(dollars / doors, 2)}
        if was is not None:
            found[f"{year} change on the year before"] = round(dollars - was, 2)
        was = dollars
    return found
