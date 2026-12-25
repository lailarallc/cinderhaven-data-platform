"""The registry's cash ledger on the built plant's finished goods in place of A9.12's (owner, 2026-12-24): the November peak, the
owners' note and the first hold, old against new. No world, no database; the vendored rows are not changed.

    gh workflow run by-hand.yml --ref <branch> -f jobs="docs/sizing/ledger_built_stock.py CASE; ..."

CASE: old      the rows as signed; refuses unless it gives the vendored prints back
      level    A9.12's finished goods, 1.945 / 2.605 / 3.119, become the built means; the 40% build follows them (the owner's)
      average  the ledger's own daily finished goods average the built means in each year
      monthly  the ledger's finished goods are the built means month by month, the built Q4 build in them
Raw and packaging, the write-offs' dollars and so EBITDA are held in every case: only the stock moves.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "generation"))

BUILT = (1.843005, 2.363717, 2.655740)      # $M, 30-world means of the weekly shelf (run 51668024487)
MONTHS = (1.655, 1.611, 1.525, 1.647, 1.648, 1.654, 1.784, 1.795, 2.229, 2.390, 2.246, 1.888,      # $M, the same shelf by month
          1.772, 2.007, 2.124, 2.254, 2.276, 2.340, 2.335, 2.401, 2.689, 2.933, 2.833, 2.339,      # (run 51669837218)
          2.158, 2.325, 2.327, 2.763, 2.811, 2.718, 2.564, 2.560, 2.837, 3.128, 3.016, 2.639)
SEAM = "    relief = [cogs_y(yi[i]) * shape[i] for i in range(n)]\n"


def by_day(d, planned):
    """The month means at mid-month, straight lines between; before the window, the ledger's own."""
    mids = [date(2023 + k // 12, k % 12 + 1, 15) for k in range(36)]
    if d < mids[0]:
        return planned if d.year < 2023 else MONTHS[0]
    for k in range(35):
        if d < mids[k + 1]:
            return MONTHS[k] + (MONTHS[k + 1] - MONTHS[k]) * (d - mids[k]).days / (mids[k + 1] - mids[k]).days
    return MONTHS[-1]


def averages(led):
    return [sum(v for d, v in led["fg"].items() if d.year == y) / sum(d.year == y for d in led["fg"]) for y in (2023, 2024, 2025)]


def main() -> None:
    import pc_guard
    pc_guard.require("a sizing")
    import realism_bundle
    case, bundle = sys.argv[1], realism_bundle.load()
    F, G = sys.modules["group10_floors"], sys.modules["group9_ledger"]
    F._SOLVED["acct"] = bundle.solved_factor()

    def forget():
        F._CACHE.clear()
        G._MEMO.clear()

    def hold_goods_at(ratio):
        """A9.12's finished-goods days times `ratio`, its raw and packaging days and the write-offs' dollars as they were."""
        dio = [G.DAYS_RAW_PACK + (d - G.DAYS_RAW_PACK) * r for d, r in zip(G.DIO, ratio)]
        G.WRITE_OFF = [w * d / n for w, d, n in zip(G.WRITE_OFF, G.DIO, dio)]
        G.DIO = dio
        forget()

    forget()
    ebitda = G.pnl()["ebitda"]
    planned = G.working_capital(G.pnl()["cogs"])["fg"]
    if case == "level":
        hold_goods_at([b / p for b, p in zip(BUILT, planned)])
    elif case == "average":
        for _ in range(12):
            hold_goods_at([b / a for b, a in zip(BUILT, averages(F._daily()))])
    elif case == "monthly":
        text = Path(G.__file__).read_text(encoding="utf-8")
        assert text.count(SEAM) == 1
        G.built_by_day = by_day
        swap = ("    for i in range(n):\n        real = built_by_day(days[i], fg[i])\n"
                "        inv[i], fg[i] = inv[i] - fg[i] + real, real\n")
        start = text.index("def daily_ledger(")
        end = text.index("\ndef ", start)
        exec(compile(text[start:end].replace(SEAM, swap + SEAM), "daily_ledger on built stock", "exec"), G.__dict__)
        forget()
    elif case != "old":
        raise SystemExit(f"no case {case!r}")
    assert all(abs(a - b) < 1e-9 for a, b in zip(ebitda, G.pnl()["ebitda"])), "EBITDA moved: more than the stock changed"

    alone, call = F._daily(), F.equity_call()
    if case == "old":
        size = bundle.printed("group10_floors", "A10.19", "A10.19's size and band, group 10's doc")[0]
        assert abs(call["size"] - size) < 1e-9, (call["size"], size)
    print(f"== {case}")
    print("finished goods, the row's level $M:", *(f"{x:.3f}" for x in G.working_capital(G.pnl()["cogs"])["fg"]))
    print("finished goods, the ledger's daily average $M:", *(f"{x:.3f}" for x in averages(alone)))
    if case != "monthly":                     # the yearly ledger holds one level a year, so months have no reading there
        P = G.pnl()
        wc = G.working_capital(P["cogs"])
        year = G.ledger(P["ebitda"], wc, G.borrowing_base(wc))
        if case == "old":
            assert abs(year["peak"][0] - bundle.printed("group9_ledger", "A9.14", "A9.14's November y1 peak need, the row")[0]) < 1e-9
        print("November peak need, A9.14's $M:", *(f"{x:.3f}" for x in year["peak"]))
        print("room under the line there $M:", *(f"{x:.3f}" for x in year["avail"]))
    for e in G.daily_events(alone):
        print("peak need $M:", f"{e['peak']:.3f}", e["peak_day"], " trough run", e["trough_run"])
    print("first hold, no note:", F.hold_day())
    print("owners' note $M:", f"{call['size']:.2f}", call["date"], " before rounding up to the cent", f"{F.call_size(call['date']):.4f}")
    print("holds with the note:", call["holds"], " least room to the trigger $M:", f"{call['tightest'] - call['trigger']:.3f}")
    print("springs, no note:", alone["springs"])


if __name__ == "__main__":
    main()
