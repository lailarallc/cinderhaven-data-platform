"""tests/probes/late_claims.py on made-up readings: what goes out, and each rule broken once."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "probes"))
import late_claims as lc  # noqa: E402

BEFORE = {lc.LONGEST: 511, lc.BELOW: 0, lc.OPEN: 10_000.0, "2024 taken before their day": 123, "2024 taken before their day $": 45_600.0, "2024 net": 9_000_000.0,
          "2025 taken before their day": 7, "2025 taken before their day $": 1_400.0, "2025 net": 8_000_000.0, **dict.fromkeys(lc.STILL, "same")}
AFTER = BEFORE | {lc.LONGEST: 0, lc.OPEN: 12_000.0, "2024 taken before their day": 0, "2024 taken before their day $": 0.0, "2024 net": 9_045_600.0,
                  "2025 taken before their day": 0, "2025 taken before their day $": 0.0, "2025 net": 7_956_400.0}


def test_it_says_what_moved_and_no_level_of_the_cash():
    found, bad = lc.moves(BEFORE, AFTER)
    assert bad == [] and found == {
        "longest wait, days, before": 511, "longest wait, days, after": 0,
        "2024 taken before their day, to 10, before": 120, "2024 taken before their day $K, before": 46,
        "2024 taken before their day, to 10, after": 0, "2024 taken before their day $K, after": 0, "2024 paid, after less before $K": 46,
        "2025 taken before their day, to 10, before": 10, "2025 taken before their day $K, before": 1,
        "2025 taken before their day, to 10, after": 0, "2025 taken before their day $K, after": 0, "2025 paid, after less before $K": -44,
        "on no payment, after less before $K": 2}


def test_each_rule_broken_once_is_red():
    for name in lc.STILL:
        assert lc.moves(BEFORE, AFTER | {name: "other"})[1] == [f"MOVED: {name}"]
    assert lc.moves(BEFORE, AFTER | {"2025 taken before their day": 1})[1] == ["MOVED: a payment still takes a deduction before its day"]
    assert lc.moves(BEFORE, AFTER | {lc.BELOW: 1})[1] == ["MOVED: a payment pays less than nothing"]
    assert len(lc.moves(AFTER, AFTER)[1]) == 1
