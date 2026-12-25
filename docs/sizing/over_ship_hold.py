"""U11 slice 5's hold test: over-ship's costs on the plant's present stock, each alone and then in the close table's order (section 1a).

    docs/sizing/over_ship_hold.py vendor/realism          by hand on GitHub, a few minutes; no seed= before it

One run gives both halves:
1. **The sizing.** over_ship_return.py --walk, in a process of its own on made-up run seed SIZED_ON, since it draws errors to price its orders. Its table is printed whole.
2. **The hold.** The spec's ledger on the signed rows, the basis keystroke_hold.py checks by hash. The signed line comes back first, or it stops. Then return freight, kept cases and
   the orders left short, each alone; then every cost of section 1a on the ones before it, with those three as sized here and the other two as the table has them; then disasters 1 and 2.
   Disaster 1's cost is run seed 0's item's, so this process stays on run seed 0, and draws no error.

The overage fee has no line: it is inside A4.01's pool, which the ledger charges in full. Expected dollars only. Nothing is resized, reordered or dropped to keep the hold (owner, 2026-12-23).
An online sale a load would leave unsold is a stop (ruling 20261223-1345, point 1): the run says so and exits 1."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "generation"), str(ROOT / "tests")]
import keystroke_hold  # noqa: E402
import price_inversion_hold  # noqa: E402
import promo_cash  # noqa: E402

SIZED_ON = 5000             # the seed table's (promo_slice9_plan.md, section 10): made-up orders for sizings that draw errors; no world is built on it
OURS = ("return freight", "cases partners keep, at cost", "sales lost on short orders, a ceiling")


def sized() -> tuple[str, dict]:
    """(over_ship_return.py --walk's table, its costs)."""
    r = subprocess.run([sys.executable, str(Path(__file__).with_name("over_ship_return.py")), "--walk"], stdout=subprocess.PIPE, text=True, encoding="utf-8",
                       env=os.environ | {"CINDERHAVEN_RUN_SEED": str(SIZED_ON)})
    if r.returncode:
        raise SystemExit("the sizing did not finish: no hold is run")
    *table, last = r.stdout.splitlines()
    return "\n".join(table), json.loads(last)


def in_order(costs: dict) -> list[tuple]:
    """Section 1a's costs in its order, with OURS as `costs` has them."""
    if missing := set(OURS) - {name for name, _ in price_inversion_hold.EARLIER}:
        raise SystemExit(f"section 1a no longer has {sorted(missing)}")
    return [(name, tuple(costs[name]) if name in OURS else was) for name, was in price_inversion_hold.EARLIER]


def jobs(costs: dict, one: dict, two: dict) -> list[tuple]:
    """price_inversion_hold.case's jobs after the signed line. `one`, `two`: {day: $} of the disasters."""
    table = in_order(costs)
    every = tuple(c for _, c in table)
    both = {d: one.get(d, 0.0) + two.get(d, 0.0) for d in {*one, *two}}
    return [*((f"{name}, alone", (c,), {}) for name, c in table if name in OURS),
            *((f"+ {name}", every[:i], {}) for i, (name, _) in enumerate(table, 1)),
            (f"+ {keystroke_hold.NAME}", every, one), (f"+ {price_inversion_hold.NAME}", every, both)]


def main() -> None:
    import seed_config
    if seed_config.RUN_SEED != 0:
        raise SystemExit("disaster 1's cost is run seed 0's item's: run it with no seed= before it")
    keystroke_hold.basis(promo_cash.SPEC)
    import realism_bundle
    G, _F = promo_cash.setup()
    b = realism_bundle.load()
    table, costs = sized()
    print(f"{table}\n\nthe sizing's run seed: {SIZED_ON}; the ledger: spec commit {keystroke_hold.BASIS}\n")
    print(f"{'$ a year, expected':60}{'here':>28}{'on the old stock':>28}")
    for (name, now), (_, was) in zip(in_order(costs), price_inversion_hold.EARLIER, strict=True):
        print(f"{name:60}{' / '.join(f'{x:,.0f}' for x in now):>28}{' / '.join(f'{x:,.0f}' for x in was) if name in OURS else 'not sized here':>28}")
    print(f"\n{'after adding':66}{'first hold':14}{'note, $M':24}EBITDA, $M")
    line = lambda row: print(f"{row[0]:66}{str(row[1]):14}{row[2]:24}{row[3]}", flush=True)  # noqa: E731
    with ProcessPoolExecutor(4, max_tasks_per_child=1) as pool:                  # a job changes the ledger's inputs, so none shares a process
        signed = pool.submit(price_inversion_hold.case, ("signed rows", (), {})).result()
        line(signed)
        if not keystroke_hold.is_signed(signed):
            raise SystemExit("the signed line does not come back: nothing after it is run")
        one, two = keystroke_hold.expected(b, keystroke_hold.unsent(b))["cost"], price_inversion_hold.expected(b, G)
        for row in pool.map(price_inversion_hold.case, jobs(costs, one, two)):
            line(row)
    if costs["never sent"]:
        raise SystemExit("STOP: a load would leave an online sale unsold (ruling 20261223-1345, point 1). It is the owner's before the switch goes on")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    main()
