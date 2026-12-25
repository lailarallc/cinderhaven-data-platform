"""Why the plant holds less than its stock policy plans (U10 slice 4). seed_costing.simulate on made-up demand, no database and no
world: each row adds one thing the built worlds have. Printed as days of the year's average sales, so the policy's own is A9.12's
goods, and the Q4 build in days: the end of September less the end of July, then June to December's means.

    gh workflow run by-hand.yml --ref <branch> -f jobs="docs/sizing/stock_gap.py in; docs/sizing/stock_gap.py co"
"""
from __future__ import annotations

import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "generation"))
import seed_costing as sc  # noqa: E402
from seed_config import A529_MIN_RUN_UNITS  # noqa: E402

WEEKS = [date(2023, 1, 7) + timedelta(days=7 * i) for i in range(157)]
YEARS, SIZES, A_WEEK = (2023, 2024, 2025), 60, 4200
#: $K sold by month, the mean of 30 built worlds (run 51669837218): the season the plant really serves
SOLD = [1007, 1062, 1205, 1132, 1334, 1365, 1230, 1246, 1235, 1158, 1374, 1359, 1257, 1255, 1431, 1520, 1782, 1583, 1686, 1684, 1476,
        1592, 1826, 1633, 1661, 1445, 1523, 1833, 2124, 1873, 1977, 1875, 1638, 1877, 1733, 1841]
OUT = (0.032, 0.0446, 0.0575)     # the share of size-weeks the plant is out, by year (run 51154910019's 30-world means)


def case(season: bool, dark: bool, mode: str) -> dict:
    rng = random.Random(7)
    sc.MODE["s"] = mode
    held, sold = {}, {}
    for _ in range(SIZES):
        shift = rng.randrange(7) / 7 + 0.5
        units = [max(7, int(shift * A_WEEK * (SOLD[min((w.year - 2023) * 12 + w.month - 1, 35)] / (sum(SOLD) / 36) if season else 1))) for w in WEEKS]
        out, last = set(), 0
        for i, w in enumerate(WEEKS):
            if dark and i > 12 and i - last >= 4 and rng.random() < OUT[min(w.year - 2023, 2)] * 1.15:   # 1.15: the weeks the gap rule loses
                out.add(w)
                last = i
        opens = rng.randrange(12)            # sizes open weeks apart, so they do not all reorder together
        units = [0] * opens + [max(1, int(u * rng.uniform(0.7, 1.3))) for u in units[opens:]]
        out = {w for w in out if w >= WEEKS[opens + 8]}
        sales = {"s": [dict(sold_on=w, channel="dtc", order_id=str(w), units=u) for w, u in zip(WEEKS, units) if u]}
        _r, _l, _b, snaps, _i = sc.simulate({"s": {"product_line": "Artisan Sauces"}}, {}, sales, {"s": out}, [],
                                            {"s": A529_MIN_RUN_UNITS[mode]}, weeks=WEEKS)
        for w, _s, on_hand, *_ in snaps:
            held[w] = held.get(w, 0) + on_hand
        for w, u in zip(WEEKS, units):
            sold[w] = sold.get(w, 0) + u
    res = {}
    for y in YEARS:
        h = {w: v for w, v in held.items() if w.year == y}
        a_day = sum(v for w, v in sold.items() if w.year == y) / len(h) / 7
        month = lambda m: sum(v for w, v in h.items() if w.month == m) / sum(w.month == m for w in h) / a_day  # noqa: E731,B023
        at = lambda d: h[max(w for w in h if w <= d)] / a_day  # noqa: E731,B023
        res[y] = [sum(h.values()) / len(h) / a_day, at(date(y, 9, 30)) - at(date(y, 7, 31)), *map(month, range(6, 13))]
    return res


def main() -> None:
    import pc_guard
    pc_guard.require("a sizing")
    policy = sc.stock_policy()
    print("the policy's goods, days:", policy.goods, " its build at the end of September:", [round(policy.build_share * g, 1) for g in policy.goods])
    for mode in sys.argv[1:]:
        for season in (False, True):
            for dark in (False, True):
                got = case(season, dark, mode)
                print(f"{mode} season={season!s:5} stockouts={dark!s:5} " + "  ".join(
                    f"{y}: {a:4.1f} | {b:5.1f} | " + " ".join(f"{m:3.0f}" for m in months) for y, (a, b, *months) in got.items()))


if __name__ == "__main__":
    main()
