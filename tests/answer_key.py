"""The generator's functions that draw the answer key: which errors were planted, on what, and for how much.

A figure from one of them at a run seed whose world is built is truth, and so is a count or a sum of them. The repository
is public, so none may reach a log or a file (platform DECISIONS 2026-11-09, "an aggregate of truth is truth").

- `arm` wraps them in every Python process of a hand-started job (tests/at_start/sitecustomize.py). A call at a built
  world's run seed is written down, by name only, and tests/ci_by_hand.py then sends nothing the script printed.
- `reads` tells tests/public_failures.py which names of a file reach them: such a test's message is not public.

A new function that draws or reads the answer key goes on DRAWS (tests/test_ci_by_hand.py checks each module that writes truth).
"""
from __future__ import annotations

import functools
import os
import sys
from pathlib import Path

#: {generation module: its functions}.
DRAWS = {
    "seed_config": ("own_file_defects", "compute_defect_profile", "worst_kept"),
    "seed_retailer": ("stale_cells",),
    "seed_error_injection": ("draw", "fate", "setup_errors"),
    "seed_over_ship": ("draw",),
    "seed_case_pack": ("dry_stores", "scans", "choose", "cut_to", "net", "match_event", "lost_orders", "land_later", "item", "leave"),
    "seed_price_inversion": ("script", "choose", "own_site"),
    "seed_item_setup": ("charges",),
    "seed_corruption_pass": ("mutations",),
    "seed_trade_claims": ("claims",),
    "seed_promo_calendar": ("mark",),
    "seed_remittance_residual": ("by_type",),
    "seed_lot_errors": ("misprinted", "charges"),
    "seed_assessment": ("claim", "size", "late_fines", "notice_fines", "short_pays", "damages", "miscounts", "overage_fees", "short_dated",
                        "wrong_tiers", "overbills", "stale_files", "own_errors", "uncharged"),
    "seed_plant_hold": ("swap", "order_again"),
}
#: {a function: the files that may call it, by name}. Pricing an order reads the stale price cells; what is hidden is the list of them, and its count.
#: keystroke_hold.py prices disaster 1 at run seed 0 for the hold table and prints one total to the nearest $100: an allowed aggregate (platform DECISIONS).
MAY_READ = {"seed_retailer.stale_cells": ("seed_retailer", "seed_plant_calendar"),
            "seed_case_pack.item": ("keystroke_hold",), "seed_case_pack.leave": ("keystroke_hold",),
            "seed_plant_hold.swap": ("seed_plant_calendar",), "seed_plant_hold.order_again": ("seed_plant_calendar",)}
#: Modules that name truth and draw nothing of it, or draw it only through DRAWS: {module: why}.
REVIEWED = {
    "seed_all": "runs the other seeders",
    "seed_consequences": "its rows go to a database, and it reads the hold's moves there; no hand-started script has one",
    "seed_club_stock": "its rows go to a database, and it prints no count",
    "seed_disputes": "its rows go to a database; no hand-started script has one",
    "seed_product_master_history": "its rows go to a database, and its product file is compute_defect_profile's",
    "seed_promo_response": "its rows go to a database, and its marks are seed_promo_calendar.mark's",
    "seed_plant_calendar": "writes the swapped sizes and the wholesale moves to a database; seed_plant_hold.swap and order_again draw them",
    "seed_distributor": "its rows go to a database",
    "seed_payment_carry": "its rows go to a database, and it prints nothing",
    "seed_scan_data": "its rows go to a database",
    "seed_shared": "its rows go to a database, and its product file is compute_defect_profile's",
    "truth_writer": "writes what it is given",
}
#: What hands on a draw made elsewhere. `arm` sees the draw itself; `reads` sees only names, so these are named too.
HANDS_ON = {
    "seed_over_ship": ("walk", "slips", "named", "returned"),
    "seed_item_setup": ("by_pair", "trace", "read", "drawn", "named"),
    "seed_remittance_residual": ("lumps",),
    "seed_lot_errors": ("settle", "filled", "happened", "charged", "errors", "named"),
    "seed_trade_claims": ("drawn_marks", "plan", "taken"),
    "seed_retailer": ("stale_price_own_file", "named_stale"),
    "seed_case_pack": ("settled", "surge_order", "lost_on_the_site", "lost_on_amazon", "early", "named", "pick",
                       "move_orders", "own_site", "site_moved", "on_amazon", "resellers", "shortfall", "record", "displaced", "at_the_wrong_price"),
    "seed_price_inversion": ("converted", "churned", "never_placed", "left_on_the_site", "error", "named"),
    "seed_marketplace": ("days_moved",),
}
#: Run seeds whose worlds the seed runs build (seed_runs.TIERS["close"]). A made-up world takes another.
BUILT = range(30)
LOG = "CINDERHAVEN_ANSWER_KEY_LOG"


def reads(words: set[str]) -> set[str]:
    """Of a file's `words` (its names and strings), the functions that reach the answer key, each beside its module's name."""
    return {f for table in (DRAWS, HANDS_ON) for m, functions in table.items() if m in words for f in functions if f in words}


def _note(line: str) -> None:
    with open(os.environ[LOG], "a", encoding="utf-8") as f:
        f.write(line + "\n")


def _watched(where: str, f):
    @functools.wraps(f)
    def call(*args, **kw):
        config, caller = sys.modules.get("seed_config"), Path(sys._getframe(1).f_globals.get("__file__") or "").stem      # a script's name is __main__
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
