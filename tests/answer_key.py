"""The generator's functions that draw the answer key: which errors were planted, on what, and for how much.

A figure from one of them at a run seed whose world is built is truth, and so is a count or a sum of them. The repository
is public, so none may reach a log or a file (platform DECISIONS 2026-11-09, "an aggregate of truth is truth").

- `arm` wraps them in every Python process of a hand-started job (tests/at_start/sitecustomize.py). A call at a built
  world's run seed is written down, by name only, and tests/ci_by_hand.py then sends nothing the script printed.
- `NAMES` is what tests/public_failures.py will not let a public test's message come near.

A new function that draws or reads the answer key goes on DRAWS (tests/test_ci_by_hand.py checks each module that writes truth).
"""
from __future__ import annotations

import functools
import os
import sys
from pathlib import Path

#: {generation module: its functions}.
DRAWS = {
    "seed_config": ("compute_defect_profile",),
    "seed_retailer": ("stale_cells",),
    "seed_plant_hold": ("swap", "order_again"),
}
#: Pricing an order reads the stale price cells, so these modules may; what is hidden is the list of them, and its count.
MAY_READ = {"seed_retailer.stale_cells": ("seed_retailer", "seed_plant_calendar"), "seed_plant_hold.swap": ("seed_plant_calendar",),
            "seed_plant_hold.order_again": ("seed_plant_calendar",)}
#: Modules that name truth and draw nothing of it, or draw it only through DRAWS: {module: why}.
REVIEWED = {
    "seed_all": "runs the other seeders",
    "seed_consequences": "its rows go to a database, and it reads the hold's moves there; no hand-started script has one",
    "seed_club_stock": "its rows go to a database, and it prints no count",
    "seed_disputes": "its rows go to a database; no hand-started script has one",
    "seed_plant_calendar": "writes the swapped sizes and the wholesale moves to a database; seed_plant_hold.swap and order_again draw them",
    "seed_distributor": "its rows go to a database",
    "seed_payment_carry": "its rows go to a database, and it prints nothing",
    "seed_scan_data": "its rows go to a database",
    "seed_shared": "its rows go to a database, and its product file is compute_defect_profile's",
    "truth_writer": "writes what it is given",
}
#: Tests read these two for much else, so there only the functions count; elsewhere the module's name is enough.
SHARED = ("seed_config", "seed_retailer")
NAMES = frozenset({*(f for m in SHARED for f in DRAWS[m]), *(m for m in DRAWS if m not in SHARED)})
#: Run seeds whose worlds the seed runs build (seed_runs.TIERS["close"]). A made-up world takes another.
BUILT = range(30)
LOG = "CINDERHAVEN_ANSWER_KEY_LOG"


def _note(line: str) -> None:
    with open(os.environ[LOG], "a", encoding="utf-8") as f:
        f.write(line + "\n")


def _watched(where: str, f):
    @functools.wraps(f)
    def call(*args, **kw):
        config, caller = sys.modules.get("seed_config"), sys._getframe(1).f_globals.get("__name__")
        if caller in MAY_READ.get(where, ()):
            pass
        elif config is None or getattr(config, "RUN_SEED", 0) in BUILT:
            _note(f"drew {where}")
        return f(*args, **kw)
    for name in ("cache_clear", "cache_info"):
        if hasattr(f, name):
            setattr(call, name, getattr(f, name))
    return call


def arm() -> None:
    """Every function on DRAWS is wrapped as its module loads, so `from x import f` gets the wrapped one too."""
    from importlib.machinery import SourceFileLoader
    load = SourceFileLoader.exec_module

    def exec_module(self, module):
        load(self, module)
        name = module.__name__
        if name in DRAWS and Path(module.__file__).parent.name == "generation":
            for f in DRAWS[name]:
                setattr(module, f, _watched(f"{name}.{f}", getattr(module, f)))
    SourceFileLoader.exec_module = exec_module
    _note("armed")
