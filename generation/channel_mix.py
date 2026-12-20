"""Which sizes the two online channels sell, year by year (R4).

Group 9 spreads a year's online dollars flat over the sizes on sale. The pinned trial says which those are: each one takes a
share for the days it was on sale. Group 9 also fixes the year's jars, dollars and fees, on the average trial's sizes, so the
jars are moved off the flat reading by the least that keeps them: one factor a size, exp(sum of k x its price, its fees),
the same k for every size (the smallest change in relative entropy)."""
from __future__ import annotations

import math
from datetime import date

from seed_config import ALL_SKUS, DISCONTINUED, LAUNCH_SKUS, WINDOW_START

STEPS = 100                              # Newton steps: a handful settle it
CLOSE = 1e-10


def days_on_sale(t: int) -> dict[str, int]:
    """{size: days on sale in window year t}, the sizes with none left out."""
    start, after = date(WINDOW_START.year + t, 1, 1), date(WINDOW_START.year + t + 1, 1, 1)
    out = {p["sku"]: (min(after, DISCONTINUED.get(p["sku"], after)) - max(start, p["available_from"])).days
           for p in ALL_SKUS + LAUNCH_SKUS}
    return {s: n for s, n in out.items() if n > 0}


def _solve(a: list[list[float]], y: list[float]) -> list[float]:
    """Gaussian elimination on a small system."""
    m = [row[:] + [v] for row, v in zip(a, y)]
    n = len(m)
    for i in range(n):
        j = max(range(i, n), key=lambda r: abs(m[r][i]))
        m[i], m[j] = m[j], m[i]
        for r in range(n):
            if r != i:
                f = m[r][i] / m[i][i]
                m[r] = [x - f * z for x, z in zip(m[r], m[i])]
    return [m[i][n] / m[i][i] for i in range(n)]


def jar_shares(weight: dict[str, float], per_jar: dict[str, tuple], mean: tuple) -> dict[str, float]:
    """{size: share of the year's jars}: the jars `weight` gives, moved by the least that makes a jar's average of each figure in
    `per_jar` equal `mean`."""
    skus, n = sorted(weight), len(mean)
    scaled = {s: [v / m for v, m in zip(per_jar[s], mean)] for s in skus}
    k = [0.0] * n
    for _ in range(STEPS):
        raw = {s: weight[s] * math.exp(sum(a * x for a, x in zip(k, scaled[s]))) for s in skus}
        total = sum(raw.values())
        share = {s: r / total for s, r in raw.items()}
        got = [sum(share[s] * scaled[s][i] for s in skus) for i in range(n)]
        if max(abs(g - 1) for g in got) < CLOSE:
            return share
        spread = [[sum(share[s] * (scaled[s][i] - got[i]) * (scaled[s][j] - got[j]) for s in skus) for j in range(n)]
                  for i in range(n)]
        step = _solve(spread, [1 - g for g in got])
        short = min(1.0, 2.0 / max(abs(x) for x in step))          # never a long jump on a curved surface
        k = [a + short * x for a, x in zip(k, step)]
    raise RuntimeError("no mix of the sizes on sale makes the year's jars, dollars and fees")
