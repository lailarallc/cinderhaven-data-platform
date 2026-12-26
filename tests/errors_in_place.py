"""World 0 with the errors in and every `data_defect` row left on the line it was drawn for (ruling 20261226-2230, question 3). Never merged.

It is seed_all.py with one function replaced in memory, so the generator holds no switch for it. It stops if no row would have moved: the word would
then say nothing about the move.
"""
from __future__ import annotations

import runpy
import sys
from pathlib import Path

GENERATION = Path(__file__).resolve().parents[1] / "generation"
sys.path.insert(0, str(GENERATION))

import seed_po_revisions as po  # noqa: E402

would_move = 0


def in_place(o, *key) -> None:
    """seed_po_revisions._need_a_cause without its move: a row keeps its reason only if its own line's size is in error that day."""
    global would_move
    for i, row in enumerate(o.rows):
        if row.reason != po.NEEDS_ERROR:
            continue
        causes = sorted(ln.sku for ln in o.lines if ln.sku in o.wrong and o.wrong[ln.sku].uncorrected(row.day))
        if row.line and row.line.sku not in causes:
            would_move += any(po._can_move(o, row, ln) for ln in o.lines if ln.sku in causes)
            causes = []
        elif row.line:
            causes = [row.line.sku]
        if causes:
            o.held.append((row, causes, (*key, i)))
        else:
            po._rename(row, (*key, i))


def main() -> None:
    po._need_a_cause = in_place
    sys.argv[0] = str(GENERATION / "seed_all.py")
    try:
        runpy.run_path(sys.argv[0], run_name="__main__")
    except SystemExit as e:
        if e.code:
            raise
    if not would_move:
        raise RuntimeError("no row would have moved, so this build proves nothing")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
