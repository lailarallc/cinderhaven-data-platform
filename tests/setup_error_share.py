"""A6.16 on the item-setup errors (owner, 2026-12-23): the sizes worst kept in Cinderhaven's own file carry 60% of them. One seed
has too few errors to say, so the share is every seed's together, and the bar was written before any run (DECISIONS, U11 slice
6a). It reads truth, so its two counts stay in the truth-side store and only pass or fail leaves. Planted worlds:
tests/test_setup_error_share.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import seed_config  # noqa: E402

GATE = "setup_errors_on_the_worst_kept_sizes"
POINTS = 10  # contract: not a registry value -- A6.16's 60%, give or take this. A right world fails it under once in 10,000 runs of 30
BAR = tuple((seed_config.A616_CARRY[1] + side * POINTS) / 100 for side in (-1, 1))


def share(sizes: list[str]) -> list[int]:
    """[the errors on a worst-kept size, all of them]. `sizes`: each error's. The worst-kept are this process's run seed's."""
    worst = seed_config.worst_kept()
    return [sum(s in worst for s in sizes), len(sizes)]


def measure(cur) -> list[int]:
    """Charged or not, every error drawn: truth.setup_errors holds them all."""
    cur.execute("select sku from truth.setup_errors")
    return share([s for s, in cur.fetchall()])
