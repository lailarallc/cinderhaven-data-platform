"""docs/sizing/keystroke_item.py: which step of the ruling's order a shelf plan falls on. Made-up lists; no database. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import importlib
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / d) for d in ("generation", "docs/sizing", "tests")]
import keystroke_item as k  # noqa: E402

FIRST_ONE, A, B = k.ORIGINAL, "CHP-AS-005-S", "CHP-SC-006-S"
FITS = {FIRST_ONE, A, B}


def step(walmart=(), kroger=(), sprouts=()):
    return k.pick(dict(zip(k.CHAINS, map(set, (walmart, kroger, sprouts)))), FITS)


@pytest.mark.parametrize("on, want", [
    (({FIRST_ONE, A}, {FIRST_ONE, A}, {FIRST_ONE, A}), (0, FIRST_ONE)),
    (({A, B}, {A, B}, {A, B}), (1, A)),                               # the lowest code inside a step
    (({FIRST_ONE, B}, {FIRST_ONE, B}, {B}), (1, B)),                  # three chains come before the original at two
    (({A, B}, {B}, {A}), (2, B)),                                     # Kroger comes before Sprouts
    (({A, B}, {FIRST_ONE}, {A}), (3, A)),
    (({B, FIRST_ONE}, set(), set()), (4, FIRST_ONE)),
    ((set(), {A}, {A}), (5, None)),                                   # nothing happens without Walmart
    (({"CHP-DG-001-L"}, {"CHP-DG-001-L"}, {"CHP-DG-001-L"}), (5, None)),   # a size that packs 6 fits nowhere
])
def test_the_step_and_the_item(on, want):
    assert step(*on) == want


def test_a_size_is_on_a_list_for_all_eight_weeks_or_not_at_all():
    shelf = [("whole", date(2023, 1, 1), None, "start"), ("to the day after", date(2024, 1, 1), date(2024, 9, 29), "start"),
             ("gone on the last day", date(2024, 1, 1), date(2024, 9, 28), "start"), ("a day late", date(2024, 8, 6), None, "launch")]
    assert k.on_all_through(shelf) == {"whole", "to the day after"}


def test_it_says_counts_and_seeds_and_what_it_could_not_read():
    out = k.said({0: 1, 1: 5, 2: 1, 3: None})
    assert out == ["4 run seeds", "AS-001 at all three chains: 0 (no seed)", "another size at all three: 2 (0, 2)", "Walmart and Kroger: 0 (no seed)",
                   "Walmart and Sprouts: 0 (no seed)", "Walmart alone: 0 (no seed)", "none: 1 (1)", "could not be read: 1 (3)"]
    assert not any("CHP-" in line for line in out)


def test_a_seed_that_cannot_be_read_fails_the_run(monkeypatch, capsys):
    monkeypatch.setattr(k, "read", lambda seed: None if seed == 1 else 1)
    assert (k.main(["0"]), k.main(["0-1"])) == (0, 1) and "could not be read: 1 (1)" in capsys.readouterr().out


def test_it_draws_nothing_of_the_answer_key(monkeypatch):
    """It runs at built worlds' run seeds: a call to one of these and the by-hand job would send nothing."""
    import answer_key
    called = []
    for m, functions in answer_key.DRAWS.items():
        module = importlib.import_module(m)
        for f in functions:
            getattr(module, f)
            # by the module it was written in, not by identity: a test that loads seed_config again leaves two copies about
            for holder in [x for x in list(sys.modules.values()) if getattr(getattr(x, f, None), "__module__", None) == m]:
                monkeypatch.setattr(holder, f, lambda *a, _w=getattr(holder, f), _n=f"{m}.{f}", **kw: (called.append(_n), _w(*a, **kw))[1])
    import seed_config
    seed_config.compute_defect_profile()
    assert "seed_config.compute_defect_profile" in called                        # the watch works
    called.clear()
    import shelf_plan
    shelf_plan.chain_shelf.cache_clear()
    assert k.one() in range(len(k.STEPS)) and set(called) == {"seed_case_pack.item"}       # so the by-hand job sends nothing at a built seed
