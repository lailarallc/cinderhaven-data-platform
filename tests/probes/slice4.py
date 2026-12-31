"""The own site's first-seen customers beside A8.02, and how many of the trial's items are off
(U10 slice 4). Nothing is written, nothing is judged."""
import realism_bundle
import seed_config as c
import trial_and_stock as t


def read(cur, sql) -> list:
    cur.execute(sql)
    return cur.fetchall()


def measure(cur) -> dict:
    b = realism_bundle.load()
    seen = dict(read(cur, t.SQL_FIRST_ORDERS))
    history = {s: (lo, hi) for s, lo, hi in read(cur, t.SQL_HISTORY)}
    listed = {(ch, s): tuple(x) for ch, s, *x in read(cur, t.SQL_LISTED)}
    out = {"trial items off": len(t.trial_problems(b, c, history, listed, read(cur, t.SQL_BUILDS), dict(read(cur, t.SQL_SEEN))))}
    for y in t.YEARS:
        out[f"{y} customers first seen"] = seen.get(y, 0)
    return {k: round(float(v), 2) for k, v in out.items()}
