"""A1.11's ceiling: the largest yearly growth in errors, against sales, that a supplier's days survive in 2025 (ruling 20261226-1930; DECISIONS, 2026-12-26, has it all before the run).

    docs/sizing/error_ceiling.py vendor/realism          by hand on GitHub, a few minutes; no database, no built world, nothing drawn

Lines 2 to 6 of the hold table grow together: a line's cost in year t is its 2023 cost x (gross in t / gross in 2023) x m to the power (t - 1), so m = 1 is errors growing with sales.
"Passes in year 3" is read as "no supplier reaches A10.07's credit-hold line in days past terms in 2025". The ledger's other way to a hold, pay runs missed, prints beside it and decides nothing.
The deductions pool stays as signed (A4.01), so a ceiling found here is a high one. It is provisional until the close, on the rows signed that day; the value is the owner's to sign."""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "generation"), str(ROOT / "tests")]
import keystroke_hold  # noqa: E402
import price_inversion_hold  # noqa: E402
import promo_cash  # noqa: E402

#: Lines 2 to 6 at their built size, $ a year, as over_ship_hold.py printed them (run 51969475486).
LINES = (("order changes on data errors, a ceiling", (1_250, 1_250, 1_250)), ("return freight", (9_305, 16_532, 21_206)),
         ("cases partners keep, at cost", (707, 1_021, 1_352)), ("sales lost on short orders, a ceiling", (8_837, 19_503, 30_507)),
         ("wrong tier billed too low", (443, 609, 661)))
LINE_5 = LINES[3][0]
#: The hold table's line 6, with all five in: its hold, its note in $M and its EBITDA (the same run). It comes back, or nothing is searched.
LINE_6 = "2024-11-15", 6.099, (-0.6123, -1.0274, -1.2355)
POINTS = (100, 140, 180, 220, 260, 300)          # m in hundredths: read first, to show the days only rise with m
HEADLINE = "the note sized once with lines 2 to 6 in", True


def is_line_6(row) -> bool:
    """LINES are whole dollars, so the note may differ by one in its last printed place."""
    _name, hold, note, ebitda = row
    day, size, years = LINE_6
    return (str(hold) == day and abs(float(note.split()[0]) - size) < 0.0011
            and all(abs(float(x) - y) < 0.0006 for x, y in zip(ebitda.split(" / "), years, strict=True)))


def grown(lines, gross, m: float) -> list[float]:
    """$M a year of `lines` together, at growth m."""
    return [sum(c[0] for _, c in lines) * gross[t] / gross[0] * m ** t / 1e6 for t in range(3)]


def notes() -> dict:
    """{reading: (size as issued, $M to the cent, its day), or None}."""
    G, F = promo_cash.setup()
    signed, out = G.opex, {}
    for name, costs in ((HEADLINE[0], [sum(c[t] for _, c in LINES) / 1e6 for t in range(3)]), ("the note as signed today", [0.0] * 3)):
        price_inversion_hold.with_costs(G, F, signed, costs)
        when = F.call_date()
        out[name] = F.note(F.call_size(when)), when
    return {**out, "no note": None}


def days(job) -> tuple[int, str, bool]:
    """(most days past terms in 2025, whose, does any supplier reach a hold in 2025) at `hundredths`/100."""
    note, with_5, hundredths = job
    G, F = promo_cash.setup()
    lines = [x for x in LINES if with_5 or x[0] != LINE_5]
    price_inversion_hold.with_costs(G, F, G.opex, grown(lines, G.GROSS, hundredths / 100))
    suppliers = G.daily_ledger(call=note)["supplier"]
    worst = max(suppliers, key=lambda s: suppliers[s]["max_past"][2])
    return suppliers[worst]["max_past"][2], worst, any("hold" in r["first"][2] for r in suppliers.values())


def search(read, line: int) -> tuple[str, list]:
    """(what it found, [(hundredths, reading)]). `read`: hundredths -> `days`'s answer. Halves down from 3.00 to 0.01, after POINTS."""
    seen = {p: read(p) for p in POINTS}
    past = [seen[p][0] for p in POINTS]
    if past != sorted(past):
        return "STOP: the days do not only rise with growth, so nothing is searched", sorted(seen.items())
    if past[0] >= line:
        return f"already past at 1.00: {seen[100][1]}, {past[0]} days", sorted(seen.items())
    if past[-1] < line:
        return "none up to 3.00", sorted(seen.items())
    lo, hi = max(p for p in POINTS if seen[p][0] < line), min(p for p in POINTS if seen[p][0] >= line)
    while hi - lo > 1:
        mid = (lo + hi) // 2
        seen[mid] = read(mid)
        lo, hi = (mid, hi) if seen[mid][0] < line else (lo, mid)
    return f"{lo / 100:.2f}; at {hi / 100:.2f} what binds is days past terms in 2025, {seen[hi][1]}, {seen[hi][0]} days", sorted(seen.items())


def main() -> int:
    keystroke_hold.basis(promo_cash.SPEC)
    G, F = promo_cash.setup()
    line, stopped = F.SUPPLIER_DAYS[2], False
    print(f"PROVISIONAL until the close. The ledger: spec commit {keystroke_hold.BASIS}. 'Passes in year 3' is read as: no supplier reaches {line} days past terms in 2025.")
    print("The deductions pool stays as signed, so a ceiling here is a high one.\n")
    with ProcessPoolExecutor(4, max_tasks_per_child=1) as pool:                  # a job changes the ledger's inputs, so none shares a process
        for name, costs, right in (("signed rows", (), keystroke_hold.is_signed), ("with lines 2 to 6 in", tuple(c for _, c in LINES), is_line_6)):
            row = pool.submit(price_inversion_hold.case, (name, costs, {})).result()
            print(" | ".join(str(x) for x in row), flush=True)
            if not right(row):
                raise SystemExit("the line does not come back: nothing is searched")
        print("\nbuilt growth against sales, 2024 and 2025: " + "; ".join(
            f"{n} {c[1] / c[0] / (G.GROSS[1] / G.GROSS[0]):.2f}, {c[2] / c[1] / (G.GROSS[2] / G.GROSS[1]):.2f}" for n, c in LINES))
        for name, note in pool.submit(notes).result().items():
            for with_5 in (True, False):
                first = dict(zip(POINTS, pool.map(days, [(note, with_5, p) for p in POINTS])))
                found, seen = search(lambda p: first[p] if p in first else pool.submit(days, (note, with_5, p)).result(), line)
                stopped |= found.startswith("STOP")
                print(f"\n{'HEADLINE: ' if (name, with_5) == HEADLINE else ''}{name}{f' (${note[0]:.2f}M on {note[1]})' if note else ''}, {'with' if with_5 else 'without'} line 5: {found}")
                for p, (past, who, held) in seen:
                    print(f"  {p / 100:.2f}: {past} days, {who}{'; a hold in 2025' if held else ''}", flush=True)
    return int(stopped)


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    sys.exit(main())
