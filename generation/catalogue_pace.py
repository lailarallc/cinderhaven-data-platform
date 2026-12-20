"""How fast each size sells against the catalogue's median (A10.16), with the pinned trial's nine held to its paces.

The trial fixes nine of the 39 sizes: the six A11.26 prunes and 2022's three launches, each at its ratio to the live
median. The other 30 are drawn log-normal at the sigma that leaves the whole catalogue at A10.16's: the expected sample
variance of all 39 log multipliers, before any decline, equals A10.16's sigma squared, the median being the whole 39's.
That sigma is the remainder of A10.16, not a second registered dispersion. It is solved here from the registry and
never again after a build (reviewer's ruling 20261220-1045, for owner review)."""
from __future__ import annotations

import functools
import math


@functools.lru_cache(maxsize=None)
def _normal_order_moments(n: int, k: int) -> tuple[float, float]:
    """(E[z], E[z^2]) of the k-th smallest (from 0) of n standard normals, by the trapezium rule on its density."""
    c = math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k)
    first = second = 0.0
    step = 0.005
    for i in range(-1600, 1601):
        z = i * step
        below = 0.5 * math.erfc(-z / math.sqrt(2))
        above = 0.5 * math.erfc(z / math.sqrt(2))
        if below <= 0 or above <= 0:
            continue
        f = math.exp(c + k * math.log(below) + (n - k - 1) * math.log(above) - z * z / 2) / math.sqrt(2 * math.pi)
        first += z * f * step
        second += z * z * f * step
    return first, second


def expected_variance(s: float, ratios, n: int) -> float:
    """The expected sample variance of n sizes' log multipliers: `ratios` fixed against the whole's median, the rest
    drawn at s. Exact: an order statistic of m normals times their sum has expectation one."""
    fixed = [math.log(r) for r in ratios]
    q, m = len(fixed), n - len(fixed)
    k = (n - 1) // 2 - sum(x < 0 for x in fixed)      # the whole's median is this one of the drawn sizes
    if n % 2 == 0 or not 0 <= k < m:
        raise ValueError("the median of the catalogue is not one of the drawn sizes")
    m1, m2 = _normal_order_moments(m, k)
    total, squares = sum(fixed), sum(x * x for x in fixed)
    sum_sq = s * s * (m + q * m2) + 2 * s * m1 * total + squares
    sq_sum = s * s * (m + 2 * q + q * q * m2) + 2 * s * total * q * m1 + total * total
    return (sum_sq - sq_sum / n) / (n - 1)


@functools.lru_cache(maxsize=None)
def solve_others(sigma: float, ratios: tuple, n: int) -> float:
    """The sigma the sizes the trial does not fix are drawn at."""
    lo, hi = 0.0, sigma
    if not expected_variance(lo, ratios, n) < sigma * sigma < expected_variance(hi, ratios, n):
        raise ValueError("the fixed ratios leave no sigma between 0 and A10.16's")
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if expected_variance(mid, ratios, n) < sigma * sigma else (lo, mid)
    return (lo + hi) / 2
