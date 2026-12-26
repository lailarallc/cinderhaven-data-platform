"""Which payment took a deduction dated after it arrived, and what moving it to a later payment does to the cash (owner, 2026-12-25: "Fix it on your
branch and show me the before and after"; ruling 20261226-0930, condition 9).

    gh workflow run seed-runs.yml --ref u11-late-claims -f tier=compare -f before=origin/u11-keyed-names -f probes=late_claims

`ci_seeds.py compare` alone runs it. Raw's rows, no type and no account named, and no built total of the pool: the deductions a payment took before their
day, by the payment's year, the longest of them in days, and what each year's payments came to, after less before. Dollars in whole thousands, counts in tens.

Written before the run, and red when it is not so: no deduction or fine moves but in the payment that takes it, to the cent; no payment's day, gross or trade
moves; after the fix no payment takes a deduction before its day, and none pays less than nothing."""
from __future__ import annotations

import hashlib

CHANNELS = ("retailer", "distributor")
UNION = " UNION ALL ".join
EARLY = UNION(f"""SELECT r.received_date AS paid, d.deduction_date AS day, d.amount FROM raw.{c}_deductions d JOIN raw.{c}_remittances r USING (remittance_id)
    WHERE d.deduction_date > r.received_date""" for c in CHANNELS)
PAID = UNION(f"SELECT received_date AS paid, net_amount AS net FROM raw.{c}_remittances" for c in CHANNELS)
#: what may not move, whichever payment takes a row
STILL = {"the deductions": UNION(f"SELECT deduction_id, order_id, deduction_type, amount, deduction_date FROM raw.{c}_deductions" for c in CHANNELS),
         "the fines": UNION(f"SELECT month::text, {c}_id, reason, sku, amount FROM raw.{c}_chargebacks" for c in CHANNELS),
         "the payments' days, gross and trade": UNION(f"SELECT remittance_id, received_date, gross_amount, trade_allowance FROM raw.{c}_remittances" for c in CHANNELS)}
THOUSAND, TENS = 1000, -1
SOONER, LONGEST, CASH, OPEN, BELOW = "taken before their day", "longest wait, days", "net", "on no payment $", "payments below zero"


def measure(cur) -> dict:
    out = {}
    cur.execute(f"SELECT extract(year FROM paid)::int, count(*), sum(amount)::float8 FROM ({EARLY}) e GROUP BY 1")
    early = {y: (n, v) for y, n, v in cur.fetchall()}
    cur.execute(f"SELECT coalesce(max(day - paid), 0) FROM ({EARLY}) e")
    out[LONGEST] = cur.fetchone()[0]
    cur.execute(f"SELECT extract(year FROM paid)::int, sum(net)::float8, count(*) FILTER (WHERE net < 0) FROM ({PAID}) p GROUP BY 1")
    paid = cur.fetchall()
    out[BELOW] = sum(n for *_, n in paid)
    for y, net, _ in paid:
        out[f"{y} {SOONER}"], out[f"{y} {SOONER} $"] = early.get(y, (0, 0.0))
        out[f"{y} {CASH}"] = net
    cur.execute(UNION(f"SELECT coalesce(sum(amount), 0)::float8 FROM raw.{c}_deductions WHERE remittance_id IS NULL" for c in CHANNELS))
    out[OPEN] = sum(v for v, in cur.fetchall())
    for name, sql in STILL.items():
        cur.execute(sql)
        out[name] = hashlib.sha256("\n".join(sorted(map(str, cur.fetchall()))).encode()).hexdigest()
    return out


def moves(before: dict, after: dict) -> tuple[dict, list[str]]:
    """({what moved}, [what must hold and does not])."""
    k = lambda dollars: round(dollars / THOUSAND)  # noqa: E731
    years = sorted({x.split()[0] for x in after if x.endswith(f" {CASH}")})
    found = {f"{LONGEST}, {when}": w[LONGEST] for when, w in (("before", before), ("after", after))}
    for y in years:
        for when, w in (("before", before), ("after", after)):
            found |= {f"{y} {SOONER}, to 10, {when}": round(w[f"{y} {SOONER}"], TENS), f"{y} {SOONER} $K, {when}": k(w[f"{y} {SOONER} $"])}
        found[f"{y} paid, after less before $K"] = k(after[f"{y} {CASH}"] - before[f"{y} {CASH}"])
    found["on no payment, after less before $K"] = k(after[OPEN] - before[OPEN])
    bad = [f"MOVED: {name}" for name in STILL if before[name] != after[name]]
    if any(after[f"{y} {SOONER}"] for y in years):
        bad.append("MOVED: a payment still takes a deduction before its day")
    if after[BELOW]:
        bad.append("MOVED: a payment pays less than nothing")
    if not any(before[f"{y} {SOONER}"] for y in years):
        bad.append("MOVED: nothing was late before, so nothing is shown")
    return found, bad
