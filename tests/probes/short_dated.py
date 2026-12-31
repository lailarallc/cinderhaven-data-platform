"""Slice 6b's sizing (ruling 20261225-1130): the orders that reach a partner with less shelf life left than A2.12 lets it refuse at, what they are
deducted, and what that does to A4.01's pool. National retailers at 75%, regional and distributors at 66%.

`ci_seeds.py compare` alone runs it: the same worlds with the switch off and on. Raw's and costing's rows, and expected values. The pool's built totals
stay on the runner, as A4.01's drawn rate does (tests/rate_queries.py): less the structural part they are the errors' own. What moved goes out, in whole
thousands and tens of deductions, so that no single one can be read off.

One rule reads truth, on the runner, and only pass or fail leaves it (ruling 20261225-2345). Disaster 1's deduction takes the place of rows of its year's
pool, and which rows those are is dealt again when short-dated changes an order's room. So, to the cent, in every world, year and type: a type's dollars
with the rows that gave way put back (truth.displaced_deductions) and the new short-dated deductions taken off are the same off and on. What moved in each
type is not printed: it is made of the rows that gave way."""
from __future__ import annotations

import hashlib
from collections import Counter

EVENTS, EXPECTED = "events", "deductions expected"
KIND, THOUSAND, TENS, A_CENT = "spoilage_shortdated", 1000, -1, 0.005
RECEIPTS = " UNION ALL ".join(f"""SELECT s.order_id, o.{c}_id AS account, s.delivery_date AS day FROM raw.{c}_shipments s JOIN raw.{c}_orders o USING (order_id)
    WHERE s.delivery_date <= '2025-12-31'""" for c in ("retailer", "distributor"))
#: the day a lot was made is its run's: 2% of the co-packers' lots carry a wrong one (A6.25), and each fills many orders
SQL = f"""WITH least AS (SELECT r.order_id, r.account, r.day, min((l.expiry_date - r.day)::float8 / (l.expiry_date - p.completed_date)) AS life
        FROM ({RECEIPTS}) r JOIN costing.fct_lot_shipments f USING (order_id) JOIN costing.dim_inventory_lots l USING (lot_code)
        JOIN costing.fct_production_runs p USING (run_id) GROUP BY 1, 2, 3)
    SELECT extract(year FROM day)::int, account, count(*) FROM least WHERE life < CASE WHEN account = ANY(%s) THEN %s ELSE %s END GROUP BY 1, 2 ORDER BY 1, 2"""
COUNT_SQL = " UNION ALL ".join(f"SELECT extract(year FROM deduction_date)::int, deduction_id FROM raw.{c}_deductions WHERE deduction_type = '{KIND}'"
                               for c in ("retailer", "distributor"))
GAVE_WAY_SQL = "SELECT extract(year FROM deduction_date)::int, deduction_type, amount FROM truth.displaced_deductions"
NEW_SQL = " UNION ALL ".join(f"""SELECT extract(year FROM d.deduction_date)::int, d.deduction_type, d.amount FROM raw.{c}_deductions d
    JOIN truth.deduction_errors e USING (deduction_id) WHERE e.error_type = 'short_dated' AND d.deduction_date BETWEEN '2023-01-01' AND '2025-12-31'"""
                             for c in ("retailer", "distributor"))
WHOLE = "whole "


def whole(rows: dict, gave_way, new) -> dict[tuple, int]:
    """{(year, type): cents} of a world's deductions and fines, with what gave way to disaster 1 put back and the new short-dated ones taken off."""
    out = Counter()
    for sign, some in ((1, [(y, kind, v) for y, of in rows.items() for kind, v in of]), (1, gave_way), (-1, new)):
        for y, kind, v in some:
            out[y, kind] += sign * round(100 * v)
    return dict(out)


def fingerprint(at: tuple, amount: int) -> int:
    """A number that is the same only for the same cents, so that no sum made with truth's rows is written down, on the runner either."""
    return int(hashlib.sha256(f"{at}:{amount}".encode()).hexdigest()[:8], 16)


def measure(cur) -> dict:
    import rate_queries as rq
    import realism_bundle
    import seed_assessment as sa
    import seed_runs
    from deduction_solve import CINDERHAVEN_CAUSED, needed
    b = realism_bundle.load()
    types, rates = sorted(b.constant("group10_floors", "A405_SHARE")), b.constant("group10_floors", "OPDED")
    rows, gross = rq.read_by_year(cur.connection)
    years = sorted(gross)
    cur.execute(SQL, (list(sa.REGIONAL), sa.A212_LIFE_LEFT["regional"], sa.A212_LIFE_LEFT["national"]))
    events = cur.fetchall()
    cur.execute(f"SELECT y, count(*) FROM ({COUNT_SQL}) d (y, i) GROUP BY 1")
    count = dict(cur.fetchall())
    share = needed([gross[y] for y in years], b)
    with seed_runs._validator_conn() as conn, conn.cursor() as truth:
        truth.execute(GAVE_WAY_SQL)
        gave_way = truth.fetchall()
        truth.execute(NEW_SQL)
        same = whole(rows, gave_way, truth.fetchall())
    out = {f"{y} {WHOLE}{kind}": fingerprint((y, kind), v) for (y, kind), v in same.items()}
    for t, y in enumerate(years):
        out[f"{y} {EVENTS}"] = sum(n for year, _, n in events if year == y)
        out[f"{y} {EXPECTED}"] = sum(n * sa.chance(sa.SHORT_DATED, a) for year, a, n in events if year == y) if sa.short_dating() else 0.0
        out[f"{y} rows"] = count.get(y, 0)
        out[f"{y} share"] = share[t][KIND, CINDERHAVEN_CAUSED] / 100
        out[f"{y} gross"], out[f"{y} A4.01"] = gross[y], gross[y] * rates[t]
        out |= {f"{y} type {k}": sum(float(v) for kind, v in rows[y] if kind == k) for k in types}
    return out


def moves(before: dict, after: dict) -> tuple[dict, list[str]]:
    """({what moved, and what was expected}, [what the ruling says must be equal and is not]). No built level is in either."""
    years = sorted({k.split()[0] for k in after})
    levels = lambda w: {x for x in w if WHOLE not in x}  # noqa: E731
    if levels(before) != levels(after) or not any(after[f"{y} {EXPECTED}"] for y in years) or any(before[f"{y} {EXPECTED}"] for y in years):
        return {}, ["the worlds are not one with the switch off and one with it on"]
    k = lambda dollars: round(dollars / THOUSAND)  # noqa: E731
    found, bad = {}, []
    for y in years:
        kinds = [x.split("type ")[1] for x in after if x.startswith(f"{y} type ")]
        off, on = (sum(w[f"{y} type {x}"] for x in kinds) for w in (before, after))
        found |= {f"{y} {EVENTS}": after[f"{y} {EVENTS}"], f"{y} {EXPECTED}": round(after[f"{y} {EXPECTED}"], 1),
                  f"{y} deductions built, to 10": round(after[f"{y} rows"] - before[f"{y} rows"], TENS),
                  f"{y} the pool's share $K": k(after[f"{y} share"]), f"{y} over its share $K": k(on - off - after[f"{y} share"]),
                  f"{y} pool built, on less off $K": k(on - off), f"{y} A4.01's pool $K": k(after[f"{y} A4.01"])}
        bad += [f"MOVED: {y} {what}" for what, moved in (("gross", after[f"{y} gross"] - before[f"{y} gross"]),
                                                       (EVENTS, after[f"{y} {EVENTS}"] - before[f"{y} {EVENTS}"])) if abs(moved) > A_CENT]
        if any(before.get(x) != after.get(x) for x in {*before, *after} if x.startswith(f"{y} {WHOLE}")):
            bad.append(f"MOVED: {y} a type's dollars, with the rows that gave way put back and the new deductions taken off")
    return found, bad
