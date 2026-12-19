"""The Amazon gap's two halves on a planted world (tests/amazon_gap.py): an honest one closes, and each planted fault
fails a named part of the check."""
from __future__ import annotations

import copy
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import amazon_gap as ag  # noqa: E402
import realism_bundle  # noqa: E402

STANDARD = {"A": 2.10, "B": 0.51, "C": 3.75}
SOLD = {"A": 40000, "B": 9000, "C": 15000}
AMAZON = {"A": 6000, "B": 500, "C": 2500}


@pytest.fixture(scope="module")
def reg():
    return ag.registry(realism_bundle.load())


@pytest.fixture()
def world(reg):
    """Three SKUs, one month a year. Freight is spread evenly a unit; half of 2024's units left lots of 2023's."""
    months = [date(y, 6, 1) for y in (2023, 2024, 2025)]
    years = len(months)
    bill = ag.seed_costing.bill_prices({s: {"cogs_per_unit": c} for s, c in STANDARD.items()},
                                       {s: n * years for s, n in SOLD.items()}, reg["path"])
    flat = reg["freight"] * sum(STANDARD[s] * SOLD[s] for s in SOLD) / sum(SOLD.values())
    w = {"amazon": {}, "standard": dict(STANDARD), "costed": {}, "lots": {}}
    for t, mo in enumerate(months):
        for s, n in SOLD.items():
            unit = bill[s, mo] if t != 1 else (bill[s, months[0]] + bill[s, mo]) / 2
            w["amazon"][s, mo] = AMAZON[s]
            w["lots"][s, mo] = (unit * n, n)
            w["costed"][s, mo] = (round(unit, 4), round(flat * reg["path"][t], 4),
                                  round(STANDARD[s] * reg["overhead"] * reg["path"][t], 4), n)
    return w


def _row(w, reg):
    return [v / 1000 for v in ag.exact(w, reg)]


def test_an_honest_world_closes_and_its_older_lots_lower_the_gap(world, reg):
    assert ag.exact_problems(world, reg, _row(world, reg)) == [] and ag.bridge_problems(world, reg) == []
    assert ag.terms(world, reg)["lot lag"][1] < 0


def _old_layers(w, reg):
    w["costed"] = {k: (m, f / 2, o / 2, n) for k, (m, f, o, n) in w["costed"].items()}


def _wrong_years_level(w, reg):
    for (s, mo), (d, n) in list(w["lots"].items()):
        if mo.year == 2023:
            w["lots"][s, mo] = (d * reg["path"][1], n)
            m, f, o, u = w["costed"][s, mo]
            w["costed"][s, mo] = (m * reg["path"][1], f, o, u)


def _a_cent_on_a_standard(w, reg):
    w["standard"]["A"] += 0.01


def _a_cost_in_no_term(w, reg):
    w["costed"] = {k: (m + 0.01, f, o, n) for k, (m, f, o, n) in w["costed"].items()}


@pytest.mark.parametrize("fault,says", [(_old_layers, "pool is"), (_wrong_years_level, "off 2023's bill"),
                                        (_a_cent_on_a_standard, "off 2023's bill"),
                                        (_a_cost_in_no_term, "in no named term")])
def test_a_planted_fault_fails_the_bridge(world, reg, fault, says):
    w = copy.deepcopy(world)
    fault(w, reg)
    assert any(says in p for p in ag.bridge_problems(w, reg)), ag.bridge_problems(w, reg)


def test_a_wrong_amazon_unit_count_fails_the_exact_half(world, reg):
    row = _row(world, reg)
    w = copy.deepcopy(world)
    w["amazon"] = {k: q * 2 for k, q in w["amazon"].items()}
    assert ag.exact_problems(w, reg, row) != []
