"""Bucket 3's deductions against their rows (ruling 20261220-0030). PYTEST_DONT_REWRITE

Dollars by type on group 10's b3 mix of A4.01's pool, amounts at A10.17's means and widths, January and February at
A7.19's multiple, and no order deducted past its value. Planted failures: tests/test_bucket3.py.
"""
from __future__ import annotations

import math
from collections import defaultdict

SIGMAS = 4  # contract: not a registry value -- the width of the mean and spread tests
SPIKE_TOLERANCE = 0.10  # contract: not a registry value -- on both channels' rows of both years together. Set before any build
#                         for "about 1,500 rows a year" in one reading; a distributor year has 456 to 638, so one channel's
#                         year moved by that much on chance alone (corrected, ruling 20261220-1230, for owner review)
SPIKE_MONTHS, SPIKE_YEARS = (1, 2), (2024, 2025)  # 2023's January follows orders the data does not hold
SHARED = {"short_ship", "late_otif"}  # an event row may carry the type, so these are not bucket 3's alone


def want(bundle, gross: dict) -> dict:
    """{(year, type): dollars} for a channel's {year: invoiced dollars}."""
    g10 = lambda n: bundle.constant("group10_floors", n)  # noqa: E731
    mix, part = g10("within_bucket_mix")()["mix"]["b3"], g10("bucket_split")()["operational"][2] / 100
    return {(2023 + t, k): gross[2023 + t] * rate * part * m / 100 for t, rate in enumerate(g10("OPDED"))
            for k, m in mix.items()}


def mix_problems(bundle, gross, rows) -> list[str]:
    """`rows` [(type, dollars, day)]: each type's dollars within one deduction of its own."""
    got = defaultdict(list)
    for kind, amount, day in rows:
        got[day.year, kind].append(float(amount))
    return [f"{k}: ${sum(got[k]):,.0f} against ${v:,.0f}" for k, v in want(bundle, gross).items()
            if abs(sum(got[k]) - v) > max(got[k], default=0)]


def amount_problems(bundle, rows) -> list[str]:
    g10 = lambda n: bundle.constant("group10_floors", n)  # noqa: E731
    got = defaultdict(list)
    for kind, amount, _ in rows:
        got[kind].append(float(amount))
    bad = []
    for kind, mean in g10("A1017_MEAN").items():
        x, (lo, hi) = got[kind], g10("A1017_BAND")[kind]
        if len(x) < 2:
            bad.append(f"{kind}: {len(x)} rows")
            continue
        sigma = math.log(hi / lo) / g10("P10_P90_Z")
        se = mean * math.sqrt((math.exp(sigma ** 2) - 1) / len(x))
        if abs(sum(x) / len(x) - mean) > SIGMAS * se:
            bad.append(f"{kind}: mean ${sum(x) / len(x):,.0f}, A10.17 gives ${mean:,.0f}")
        logs = [math.log(v) for v in x]
        mid = sum(logs) / len(x)
        sd = math.sqrt(sum((v - mid) ** 2 for v in logs) / (len(x) - 1))
        if abs(sd - sigma) > SIGMAS * sigma / math.sqrt(2 * (len(x) - 1)):
            bad.append(f"{kind}: log-sd {sd:.2f}, A10.17's width gives {sigma:.2f}")
    return bad


def own_rows(bundle, rows) -> list:
    """Bucket 3's rows of the types nothing else writes."""
    return [r for r in rows if r[0] in bundle.constant("group10_floors", "A1017_MEAN") and r[0] not in SHARED]


def spike(rows, years=SPIKE_YEARS) -> tuple[float, int]:
    """(January and February over the average month, rows) in `years`."""
    months = [day.month for _, _, day in rows if day.year in years]
    return (sum(m in SPIKE_MONTHS for m in months) / len(months) * 12 / len(SPIKE_MONTHS) if months else 0.0), len(months)


def spike_problems(bundle, by_channel: dict) -> list[str]:
    """{channel: its own rows}. Both channels and both years together within SPIKE_TOLERANCE of A7.19's multiple; each
    channel's two years together within SIGMAS of what so many rows can scatter. A channel's single year is judged across
    the seeds (seed_runs' bucket3_spike gates)."""
    want, bad = bundle.constant("group10_floors", "A719_SPIKE"), []
    share = want * len(SPIKE_MONTHS) / 12
    for name, rows in [("both channels", [r for v in by_channel.values() for r in v]), *sorted(by_channel.items())]:
        got, n = spike(rows)
        wide = SPIKE_TOLERANCE * want
        if name in by_channel and n:
            wide = SIGMAS * want * math.sqrt((1 - share) / (share * n))
        if not n or abs(got - want) > wide:
            bad.append(f"{name}: January and February at {got:.2f} of the average month over {n} rows, A7.19 gives {want}")
    return bad


def read_rows(cur, channel: str) -> list[tuple]:
    """[(type, dollars, day)] of a channel's deductions in the built world."""
    cur.execute(f"select deduction_type, amount::float, deduction_date from raw.{channel}_deductions order by deduction_id")
    return cur.fetchall()


def value_problems(rows) -> list[str]:
    """`rows` [(order, its dollars, deducted)]."""
    return [f"{o}: ${d:,.2f} deducted from a ${v:,.2f} order" for o, v, d in rows if float(d) > float(v) + 0.005]
