"""A4.05's mix by year: each type's share, in points, of the retailers' and distributors' deductions and fines of its ten types, and the pool's dollars
(A4.01's). Public rows: who was wrong is not read."""


def measure(cur) -> dict:
    import rate_queries as rq
    import realism_bundle
    types = sorted(realism_bundle.load().constant("group10_floors", "A405_SHARE"))
    cur.execute(" UNION ALL ".join(f"SELECT '{t}', extract(year FROM {day})::int, {kind}, sum(amount)::float8 FROM {t} WHERE {day} BETWEEN %s AND %s GROUP BY 2, 3"
                                   for t, kind, day in rq.TABLES), rq.WINDOW * len(rq.TABLES))
    by: dict = {}
    for table, year, kind, dollars in cur.fetchall():
        if (name := rq.typed(table, kind)) in types:
            by.setdefault(year, dict.fromkeys(types, 0.0))[name] += dollars
    found = {}
    for year, mix in sorted(by.items()):
        pool = sum(mix.values())
        found[f"{year} pool, $"] = round(pool, 2)
        found |= {f"{year} {name}, points": round(100 * dollars / pool, 2) for name, dollars in mix.items()}
    return found
