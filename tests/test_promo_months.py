"""The calendar-month check's limits (docs/sizing/promo_months.py; owner queue 20261224-0145-U11-season-and-promotions, point 4), on made-up
seeds. The calendar that favours March is planted in the seeder with `--plant`. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import random
import sys
from pathlib import Path

import pytest

sys.path.append(str(Path(__file__).resolve().parents[1] / "docs" / "sizing"))
import promo_months as pm  # noqa: E402

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def seeds(move=None, n: int = 120) -> list[dict]:
    """`n` seeds of centred noise: each month's mean is `move`, in standard errors, to the letter."""
    out = [{"tilt": {}, "weeks": {}} for _ in range(n)]
    for c in pm.CATEGORIES:
        for m in MONTHS:
            xs = [random.Random(f"{c}{m}{i}").gauss(0, 0.05) for i in range(n)]
            mean, _ = pm.in_errors(xs)
            sd = pm.statistics.stdev(xs)
            for f, x in zip(out, xs):
                f["tilt"][f"{c} {m}"] = f["weeks"][f"{c} {m}"] = x - mean + (move or {}).get(f"{c} {m}", 0) * sd / n ** 0.5
    return out


def test_a_calendar_with_no_month_of_its_own_is_chance():
    assert [pm.verdict(seeds(), r) for r in pm.READINGS] == [[], []]


@pytest.mark.parametrize("month, errors, found", [
    ("gifting Mar", 2.1, True), ("gifting Mar", 1.9, False), ("gifting Mar", -3.4, False), ("gifting Mar", -3.6, True),      # named: up, past 2
    ("sauces Mar", 3.6, True), ("sauces Mar", -3.6, True), ("sauces Mar", 3.4, False)])          # the family: either way, past 3.5
def test_each_month_has_its_own_limit(month, errors, found):
    assert [x.startswith(month) for x in pm.verdict(seeds({month: errors}), "weeks")] == [True] * found


def test_a_seed_that_never_promotes_a_category_is_left_out_of_its_months_alone():
    got = seeds({"gifting Mar": 4})
    got[0]["weeks"] = {k: v for k, v in got[0]["weeks"].items() if not k.startswith("gifting")}
    assert [len(pm.read(got, "weeks", k)) for k in ("gifting Mar", "sauces Mar", "December")] == [119, 120, 120]
    assert [x[:11] for x in pm.verdict(got, "weeks")][0] == "gifting Mar"


@pytest.mark.parametrize("way, found", [(-3, True), (3, False)])
def test_december_is_judged_on_the_four_together_and_downwards(way, found):
    assert bool(pm.verdict(seeds({f"{c} Dec": way for c in pm.CATEGORIES}), "tilt")) == found
