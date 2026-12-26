"""docs/sizing/price_inversion_hold.py: what it feeds the ledger. The ledger itself runs on a runner. No seed, no database."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "docs" / "sizing"), str(ROOT / "generation"), str(ROOT / "vendor" / "realism")]
import channel_inversion as ci  # noqa: E402
import group9_ledger as G  # noqa: E402
import price_inversion_hold as h  # noqa: E402
import realism_bundle  # noqa: E402

DATED = h.expected(realism_bundle.load(), G)


def test_every_dollar_falls_on_the_scripts_days_and_costs_something():
    assert min(DATED) == ci.CALLED and max(DATED).year == 2025
    assert all(v > 0 for v in DATED.values())
    assert sum(DATED.values()) < 4 * 4 * 450                       # contract: under a year's A11.04 orders at all four shops, whole


def test_the_table_adds_one_cost_a_line_in_the_close_tables_order():
    rows = h.jobs(DATED)
    assert [len(earlier) for _, earlier, _ in rows] == [0, 0, 0, 1, 2, 3, 4, 5, 6, 6]
    assert [bool(dated) for *_, dated in rows] == [False, True, True, *[False] * 6, True]
    assert rows[-1][1] == tuple(c for _, c in h.EARLIER)
    assert round(sum(rows[2][2].values()), 6) == round(sum(DATED.values()), 6)
