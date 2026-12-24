"""What the plant holds beside A9.12, the own site's first-seen customers beside A8.02, and how many of the trial's items are off
(U10 slice 4). Nothing is written, nothing is judged."""
import realism_bundle
import seed_config as c
import trial_and_stock as t


def read(cur, sql) -> list:
    cur.execute(sql)
    return cur.fetchall()


def measure(cur) -> dict:
    b = realism_bundle.load()
    got, want, cost = t.stock(dict(read(cur, t.SQL_SHELF))), t.stock_rows(b), dict(read(cur, t.SQL_UNIT_COST))
    seen = dict(read(cur, t.SQL_FIRST_ORDERS))
    history = {s: (lo, hi) for s, lo, hi in read(cur, t.SQL_HISTORY)}
    listed = {(ch, s): tuple(x) for ch, s, *x in read(cur, t.SQL_LISTED)}
    out = {"trial items off": len(t.trial_problems(b, c, history, listed, read(cur, t.SQL_BUILDS)))}
    for y in t.YEARS:
        out |= {f"{y} finished goods $": got[y][0], f"{y} finished goods, A9.12 $": want[y][0],
                f"{y} Q4 build $": got[y][1], f"{y} Q4 build, A9.12 $": want[y][1],
                f"{y} room $": c.A529_MIN_RUN_UNITS["co"] * cost[y], f"{y} customers first seen": seen.get(y, 0)}
    return {k: round(float(v), 2) for k, v in out.items()}
