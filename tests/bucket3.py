"""Bucket 3's deductions against their rows (ruling 20261220-0030). PYTEST_DONT_REWRITE

Dollars by type on group 10's b3 mix of A4.01's pool, amounts at A10.17's means and widths, January and February at
A7.19's multiple, and no order deducted past its value. Planted failures: tests/test_bucket3.py.
"""
from __future__ import annotations

import math
from collections import defaultdict

SIGMAS = 4  # contract: not a registry value -- the width of the mean and spread tests
SPIKE_TOLERANCE = 0.10  # contract: not a registry value -- set before any build: about 1,500 rows a year, two months of them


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


def spike_problems(bundle, rows) -> list[str]:
    """After the first year, whose January follows orders the data does not hold. Two months of twelve at the multiple."""
    spike, bad = bundle.constant("group10_floors", "A719_SPIKE"), []
    for y in (2024, 2025):
        n = [day.month for _, _, day in rows if day.year == y]
        got = sum(m <= 2 for m in n) / len(n) * 6 if n else 0
        if abs(got / spike - 1) > SPIKE_TOLERANCE:
            bad.append(f"{y}: January and February at {got:.2f} of the average month, A7.19 gives {spike}")
    return bad


def value_problems(rows) -> list[str]:
    """`rows` [(order, its dollars, deducted)]."""
    return [f"{o}: ${d:,.2f} deducted from a ${v:,.2f} order" for o, v, d in rows if float(d) > float(v) + 0.005]
