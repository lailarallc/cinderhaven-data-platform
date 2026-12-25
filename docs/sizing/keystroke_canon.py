"""U11 slice 11: what disaster 1 moves among the printed figures of seed 0. (Ruling 20261225-0100, sections 0 and 1.)

    gh workflow run seed-runs.yml --ref <branch> -f tier=seed0 -f probes="dollars_a_door deduction_types"       the switch off, then on
                        (since ruling 20261226-0100 seed0 refuses deduction_types in the public repository, so part 3 needs files made in private)
    python docs/sizing/keystroke_canon.py OFF/seed0.json ON/seed0.json

It compares two files that seed-runs' seed0 job already publishes, so it builds nothing and reads no database. Every figure comes from public raw rows. It
starts on a runner like every sizing here: the private keystroke-truth.yml runs it, on the two files committed there in keystroke-seed0/.

1. Each figure the canon prints whose digits differ, at the places the canon prints it.
2. The dollars-a-door table, line by line.
3. A4.05's 2024 mix and A4.01's 2024 pool, line by line, and whether a whole point moves.

A4.02's split is not here. Who was wrong is the answer key, so it is read in private: docs/sizing/keystroke_truth.py."""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "generation")]
PROBES = "dollars_a_door", "deduction_types"
YEAR = "2024"


def canon(off: dict[str, str], on: dict[str, str], printed: dict[str, Decimal]) -> list[str]:
    """`off`, `on`: the canon's keys in each world. A printed figure missing from either is said, never passed over."""
    from verify_canonical import at_precision, parse_gather
    a, b = (parse_gather(f"{key}|{value}" for key, value in world.items()) for world in (off, on))
    lost = sorted(key for key in printed if key not in a or key not in b)
    moved = [(key, *(at_precision(world[key], printed[key]) for world in (a, b))) for key in sorted(printed) if key not in lost]
    moved = [(key, x, y) for key, x, y in moved if x != y]
    return [f"{len(printed)} printed figures. Digits differ in {len(moved)}:", *(f"  {key}: {x:,} off, {y:,} on" for key, x, y in moved),
            f"not in both worlds: {', '.join(lost) or 'none'}"]


def table(off: dict[str, float], on: dict[str, float], only: str = "") -> list[str]:
    if off.keys() != on.keys():
        raise SystemExit("the two worlds do not print the same lines")
    return [f"  {name}: {off[name]:,.2f} off, {on[name]:,.2f} on{'' if off[name] == on[name] else '  MOVES'}" for name in off if name.startswith(only)]


def whole_points(off: dict[str, float], on: dict[str, float]) -> list[str]:
    """The 2024 types whose share prints another whole point."""
    from verify_canonical import at_precision
    whole = lambda x: at_precision(Decimal(str(x)), Decimal(1))  # noqa: E731
    return [name for name in off if name.startswith(YEAR) and name.endswith("points") and whole(off[name]) != whole(on[name])]


def main(args: list[str]) -> int:
    from verify_canonical import CANONICAL_YAML, documented
    off, on = (json.loads(Path(p).read_text(encoding="utf-8")) for p in args)
    if missing := [name for name in PROBES for world in (off, on) if name not in world["probes"]]:
        raise SystemExit(f"a run without its probes: {', '.join(sorted(set(missing)))}")
    if off["tables"] == on["tables"]:
        raise SystemExit("the two worlds are one world: the switch was not on in either, or was on in both")
    print("\n".join(["THE CANON", *canon(off["keys"], on["keys"], documented(CANONICAL_YAML.read_text(encoding="utf-8")))]))
    doors, types = PROBES
    print("\n".join(["\nTHE DOLLARS-A-DOOR TABLE", *table(off["probes"][doors], on["probes"][doors])]))
    print("\n".join([f"\nA4.05's MIX AND A4.01's POOL, {YEAR}", *table(off["probes"][types], on["probes"][types], YEAR)]))
    print(f"  a whole point moves in: {', '.join(whole_points(off['probes'][types], on['probes'][types])) or 'none'}")
    return 0


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    if len(sys.argv) != 3:
        sys.exit("name the two files: the switch off, then on")
    sys.exit(main(sys.argv[1:]))
