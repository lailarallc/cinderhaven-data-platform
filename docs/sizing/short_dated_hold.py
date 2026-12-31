"""U11 slice 6b's hold test: what the short-dated deductions build over the pool's share for their type, after section 1a's costs.

    python docs/sizing/short_dated_hold.py vendor/realism          by hand on GitHub, about three minutes

The spec's ledger charges A4.01's pool in full, this type's share in it, so only what is built over the share is a cost it does not hold. Two readings of
that, from GitHub run 51848976391 (30 worlds on U10's merged code, tests/probes/short_dated.py), spread over each year as the freight line is:
- **the 30 worlds' average**, under the share in two years of three, taken as it came. **The hold table's reading (owner, 2026-12-25);**
- **the main dataset's own**, run seed 0. One drawn world against a ledger of expected dollars: no other cost in section 1a is read so. It is the harder one, shown beside the other.
With both disasters on their own days as well (ruling 20261225-2345, condition 8). Those rows print the first hold and no other figure: a note or an EBITDA beside
the row without the disasters would give disaster 1's size.
Ruling 20261225-1130 asks for a hold test once the pool's built total moves, and it did. No figure here is a limit to be met: the hold is printed whatever it is."""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "generation"), str(ROOT / "tests")]
import keystroke_hold  # noqa: E402
import promo_cash  # noqa: E402
import price_inversion_hold  # noqa: E402
from price_inversion_hold import EARLIER, case  # noqa: E402

#: $ over the type's share by year, 2023 to 2025, to the thousand the probe prints
OVER = (("the 30 worlds' average", EARLIER[-1][1]), ("the main dataset's own", (-9_000, 95_000, 105_000)))

#: Section 1a's costs without this one
BEFORE = EARLIER[:-1]


def jobs() -> list[tuple]:
    before = tuple(c for _, c in BEFORE)
    return [("section 1a's costs", before, {}),
            *((f"+ short-dated, {name}", (*before, over), {}) for name, over in OVER),
            *((f"short-dated alone, {name}", (over,), {}) for name, over in OVER)]


def late(disasters: dict) -> list[tuple]:
    """After section 1a's costs and both disasters: without short-dated, then with each reading of it."""
    before = tuple(c for _, c in BEFORE)
    return [("section 1a's costs and both disasters", before, disasters),
            *((f"+ short-dated after them, {name}", (*before, over), disasters) for name, over in OVER)]


def verdict(rows) -> str:
    """`rows`: the signed row, jobs()'s, then late()'s."""
    signed, before, *rest = (str(r[1]) for r in rows)
    n = len(OVER)
    after, alone, (base, *last) = rest[:n], rest[n:2 * n], rest[2 * n:]
    moved = [f"{name}, {what}" for what, was, now in (("after section 1a's costs", before, after), ("alone", signed, alone), ("after the disasters", base, last))
             for (name, _), x in zip(OVER, now, strict=True) if x != was]
    return f"the first hold moves with {'; '.join(moved)}: it is the owner's" if moved else "the first hold does not move in any run"


def main() -> None:
    import seed_config
    if seed_config.RUN_SEED != 0:
        raise SystemExit("disaster 1's cost is run seed 0's item's: run it at seed 0")
    keystroke_hold.basis(promo_cash.SPEC)
    import realism_bundle
    G, _F = promo_cash.setup()
    b = realism_bundle.load()
    disasters: dict = {}
    for part in (price_inversion_hold.expected(b, G), keystroke_hold.expected(b, keystroke_hold.unsent(b))["cost"]):
        for day, dollars in part.items():
            disasters[day] = disasters.get(day, 0.0) + dollars
    print(f"spec commit {keystroke_hold.BASIS}")
    for name, over in OVER:
        print(f"over the type's share, {name}: {' / '.join(f'{x:,}' for x in over)} $")
    print(f"\n{'after adding':66}{'first hold':14}{'note, $M':24}EBITDA, $M")
    line = lambda row: print(f"{row[0]:66}{str(row[1]):14}{row[2]:24}{row[3]}", flush=True)  # noqa: E731
    with ProcessPoolExecutor(4, max_tasks_per_child=1) as pool:                  # a job changes the ledger's inputs, so none shares a process
        signed = pool.submit(case, ("signed rows", (), {})).result()
        line(signed)
        if not keystroke_hold.is_signed(signed):
            raise SystemExit("the signed line does not come back: nothing after it is run")
        rows = [signed]
        for row in pool.map(case, jobs()):
            rows.append(row)
            line(row)
        for row in pool.map(case, late(disasters)):
            rows.append(row)
            print(f"{row[0]:66}{str(row[1]):14}(the date alone)", flush=True)
    print(f"\n{verdict(rows)}")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    main()
