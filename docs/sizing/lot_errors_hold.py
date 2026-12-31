"""U11 slice 13's hold test: the co-packed lots A5.23 destroys, alone, after section 1a's costs, and after those and both disasters. Not run yet.

    python docs/sizing/lot_errors_hold.py vendor/realism          on a runner, about three minutes

Expected dollars at the registry's rates: no database, no built world, nothing drawn but what keystroke_hold.py draws for disaster 1 at run seed 0. The
basis is keystroke_hold.py's: the run checks that the ledger is that commit's, prints the commit, and gives the signed line again first, or stops.

- **What decides:** a destroyed co-packed lot is bought twice. A5.23 puts 2% of lots on hold and destroys 25% of those, so 0.5% of each day's co-packer
  purchases (the noted ledger's own, by day) is a cost of that day. It counts the whole lot as Cinderhaven's, on the day it is bought: no row says who pays
  or when. So it is the ceiling. If any of the three runs moves the first hold, it is the owner's.
- **Not in it:** what a rework costs and the sales a hold cuts. No row gives either.
- **What needs no test:** the label misprints' charges. They are inside A4.01's pool, which the ledger charges in full.
- **Printed beside it, and not deciding:** A5.23 read on every lot, in-house ones too.

The destroyed lots are not built (seed_lot_errors.py builds the misprints alone). This sizes them for the owner's ruling. No figure here is a limit to
be met."""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "generation"), str(ROOT / "tests")]
import keystroke_hold  # noqa: E402
import price_inversion_hold  # noqa: E402
import promo_cash  # noqa: E402
from price_inversion_hold import EARLIER, case  # noqa: E402

ON_HOLD, DESTROYED = 0.02, 0.25          # A5.23; tests/test_lot_errors_hold.py holds both to the row's words
MILLION, HUNDRED = 1e6, 100
NAME = "the destroyed co-packed lots"


def expected(b) -> dict[str, dict[date, float]]:
    """{reading: {day: $}}: `cost` decides, on the co-packers' purchases; `every lot` adds the materials."""
    share = ON_HOLD * DESTROYED * MILLION
    copack = {d["day"]: (d["larger"] + d["smaller"]) * share for d in b.copack_purchases()["days"]}
    materials = {d["day"]: d["materials"] * share for d in b.materials_purchases()["days"]}
    return {"cost": copack, "every lot": both(copack, materials)}


def both(*parts: dict[date, float]) -> dict[date, float]:
    out: dict[date, float] = {}
    for part in parts:
        for day, dollars in part.items():
            out[day] = out.get(day, 0.0) + dollars
    return out


def jobs(parts, disasters) -> list[tuple]:
    earlier = tuple(c for _, c in EARLIER)
    return [(f"{NAME}, alone  DECIDES", (), parts["cost"]),
            (f"section 1a's {len(earlier)} costs before it", earlier, {}), (f"+ {NAME}  DECIDES", earlier, parts["cost"]),
            ("section 1a's costs and both disasters before it", earlier, disasters), (f"+ {NAME}, after the disasters  DECIDES", earlier, both(disasters, parts["cost"])),
            ("beside it, alone: every lot, in-house too", (), parts["every lot"]),
            ("beside it, after 1a's: every lot, in-house too", earlier, parts["every lot"])]


def verdict(rows) -> str:
    """`rows`: the signed row, then jobs()'s."""
    signed, alone, before, after, late, last = (str(r[1]) for r in rows[:6])
    runs = (("alone", signed, alone), ("after section 1a's costs", before, after), ("after the disasters", late, last))
    moved = [name for name, was, now in runs if was != now]
    return f"the first hold moves {' and '.join(moved)}: it is the owner's" if moved else "the first hold does not move in any run"


def said(parts) -> str:
    years = sorted({d.year for d in parts["cost"]})
    a_year = lambda part: " / ".join(f"${round(sum(v for d, v in part.items() if d.year == y) / HUNDRED) * HUNDRED:,}" for y in years)  # noqa: E731
    return f"{NAME}, expected, to the nearest $100: {a_year(parts['cost'])} a year; read on every lot: {a_year(parts['every lot'])}"


def main() -> None:
    import seed_config
    if seed_config.RUN_SEED != 0:
        raise SystemExit("disaster 1's cost is run seed 0's item's: run it at seed 0")
    keystroke_hold.basis(promo_cash.SPEC)
    import realism_bundle
    G, _F = promo_cash.setup()
    b = realism_bundle.load()
    parts = expected(b)
    disasters = both(price_inversion_hold.expected(b, G), keystroke_hold.expected(b, keystroke_hold.unsent(b))["cost"])
    print(f"spec commit {keystroke_hold.BASIS}\n{said(parts)}\n\n{'after adding':86}{'first hold':14}{'note, $M':24}EBITDA, $M")
    line = lambda row: print(f"{row[0]:86}{str(row[1]):14}{row[2]:24}{row[3]}", flush=True)  # noqa: E731
    with ProcessPoolExecutor(4, max_tasks_per_child=1) as pool:                  # a job changes the ledger's inputs, so none shares a process
        rows = [pool.submit(case, ("signed rows", (), {})).result()]
        line(rows[0])
        if not keystroke_hold.is_signed(rows[0]):
            raise SystemExit("the signed line does not come back: nothing after it is run")
        for row in pool.map(case, jobs(parts, disasters)):
            rows.append(row)
            line(row)
    print(f"\n{verdict(rows)}")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    main()
