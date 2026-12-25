"""The registry's cash ledger with the sales the co-packers' hold moves (A10.07; U10): EBITDA, the November peak, the first hold and the
owners' note, old against new. No world, no database; the vendored rows are not changed.

    gh workflow run by-hand.yml --ref <branch> -f jobs="docs/sizing/ledger_hold_sales.py"

MOVED is the 30-world mean with the hold less the mean without it (runs 51823163926 and 51811436452), wholesale and own site. The ledger
spreads a year's sales over the whole year, so 2024's loss weighs on the days before the hold as well, which the world's does not: the
reading of the first hold is on the early side."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "generation"))

MOVED = (0.0032 - 0.0, -0.0999 - 0.0071, 0.2178 - 0.0035)      # $M of gross sales, 2023 to 2025


def main() -> None:
    import pc_guard
    pc_guard.require("a sizing")
    import realism_bundle
    bundle = realism_bundle.load()
    F, G = sys.modules["group10_floors"], sys.modules["group9_ledger"]
    F._SOLVED["acct"] = bundle.solved_factor()
    assert F.GROSS is G.GROSS, "group 10 reads another copy of the ladder"
    for name, moved in (("as signed", (0.0, 0.0, 0.0)), ("with the hold's sales", MOVED)):
        G.GROSS[:] = [g + m for g, m in zip(G.GROSS, moved)]
        F._CACHE.clear()
        G._MEMO.clear()
        P, call = G.pnl(), F.equity_call()
        wc = G.working_capital(P["cogs"])
        year = G.ledger(P["ebitda"], wc, G.borrowing_base(wc))
        print(f"== {name}")
        print("gross $M:", *(f"{x:.4f}" for x in G.GROSS))
        print("EBITDA $M:", *(f"{x:.4f}" for x in P["ebitda"]))
        print("November peak need $M:", *(f"{x:.3f}" for x in year["peak"]))
        print("first hold, no note:", F.hold_day())
        print("owners' note $M:", f"{call['size']:.2f}", call["date"], " holds with the note:", call["holds"])


if __name__ == "__main__":
    main()
