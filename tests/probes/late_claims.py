"""Which payment took a deduction dated after it arrived, and what moving it to a later payment does to the cash (owner, 2026-12-25: "Fix it on your
branch and show me the before and after"; rulings 20261226-0930, condition 9, and 20261226-1000).

    gh workflow run seed-runs.yml --ref u11-late-claims -f tier=late -f before=origin/u11-keyed-names

tests/draw_checks.py `late` runs it: the thirty worlds, before and after, in one job. Disaster 1's own deduction can be one of the late ones, so no world's own
figure is printed: a world says that the rest stood still, or what moved that may not. The figures go out once, as averages over the thirty, dollars in whole
thousands and counts in tens, with the longest wait as the longest of all. It never reads a build with disaster 1 off. Raw's rows alone, no type or account
named, and no built total of the pool.

Written before the run, and red when it is not so: no deduction, fine or dispute moves but in the payment that takes it, to the cent; no payment's day, gross
or trade moves; after the fix no payment takes a deduction before its day, and none pays less than nothing."""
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
         "the disputes": UNION(f"SELECT row(d.*)::text FROM raw.{c}_disputes d" for c in CHANNELS),
         "the payments' days, gross and trade": UNION(f"SELECT remittance_id, received_date, gross_amount, trade_allowance FROM raw.{c}_remittances" for c in CHANNELS)}
THOUSAND, TENS = 1000, -1
DISASTER_1 = "seed_case_pack.CASE_PACK_ON"
SOONER, LONGEST, CASH, OPEN, BELOW, RESIDUAL = "taken before their day", "longest wait, days", "net", "on no payment $", "payments below zero", "no reason given, of gross"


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
    cur.execute("SELECT (sum(lump) / sum(gross))::float8 FROM (" + UNION(f"SELECT timing_residual AS lump, gross_amount AS gross FROM raw.{c}_remittances" for c in CHANNELS) + ") r")
    out[RESIDUAL] = cur.fetchone()[0]
    for name, sql in STILL.items():
        cur.execute(sql)
        out[name] = hashlib.sha256("\n".join(sorted(map(str, cur.fetchall()))).encode()).hexdigest()
    return out


def refuse_off(on: list[str]) -> None:
    """`on`: the switches on in one side's checkout."""
    if DISASTER_1 not in on:
        raise ValueError("the late claims with disaster 1 off: beside the reading with it on, that could show the disaster")


def problems(before: dict, after: dict) -> list[str]:
    """What must hold in one world and does not. No figure is in it."""
    bad = [f"MOVED: {name}" for name in STILL if before[name] != after[name]]
    if any(v for k, v in after.items() if k.endswith(SOONER)):
        bad.append("MOVED: a payment still takes a deduction before its day")
    if after[BELOW]:
        bad.append("MOVED: a payment pays less than nothing")
    if not any(v for k, v in before.items() if k.endswith(SOONER)):
        bad.append("MOVED: nothing was late before, so nothing is shown")
    return bad


def average(before: dict[int, dict], after: dict[int, dict]) -> list[str]:
    """The lines that go out, over every world at once."""
    mean = lambda side, k: sum(w[k] for w in side.values()) / len(side)  # noqa: E731
    k = lambda dollars: f"{round(dollars / THOUSAND):,}"  # noqa: E731
    paid = [{x.split()[0] for x in w if x.endswith(f" {CASH}")} for side in (before, after) for w in side.values()]
    years, some = sorted(set.intersection(*paid)), sorted(set.union(*paid) - set.intersection(*paid))
    lines = [f"average of {len(after)} worlds. {LONGEST}, of all of them: before {max(w[LONGEST] for w in before.values())}, after {max(w[LONGEST] for w in after.values())}"]
    for y in years:
        n, v = f"{y} {SOONER}", f"{y} {SOONER} $"
        lines.append(f"{y}, deductions {SOONER}: before {round(mean(before, n), TENS):,.0f} worth ${k(mean(before, v))}K, after {round(mean(after, n), TENS):,.0f} "
                     f"worth ${k(mean(after, v))}K; paid that year, after less before: ${k(mean(after, f'{y} {CASH}') - mean(before, f'{y} {CASH}'))}K")
    lines.append(f"{OPEN[:-2]}, after less before: ${k(mean(after, OPEN) - mean(before, OPEN))}K")
    if some:        # an average of a few worlds could be read back to one of them, so not even its size is said
        lines.append(f"{', '.join(some)}: not every world has a payment that year, so it is left out")
    was, now = (round(100 * mean(side, RESIDUAL), 1) for side in (before, after))
    return [*lines, f"A4.19, at a tenth of a point: {'stood still' if was == now else 'MOVED, TO THE OWNER'}"]


def moves(before: dict, after: dict) -> tuple[dict, list[str]]:
    """For ci_seeds.compare, which prints a world at a time: no figure, and what moved that may not."""
    return {}, problems(before, after)
