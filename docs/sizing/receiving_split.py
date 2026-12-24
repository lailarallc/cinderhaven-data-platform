"""U11 slice 10: what the typed receiving rate and mix wrote until A6.21's split replaced them (owner queue 20261224-1235), against that split.
Expectations on test_seed_ladder's made-up sales: nothing is drawn but the orders themselves. The five retired settings are kept here, as they stood
in seed_config, so the figures the ruling read can be worked out again. No seeder reads them.

A6.21: 2.5% of receipts differ; retailer miscount 40%, genuine short 45% (A5.12's, not a second short), over-ship 15% (A5.13's). Slice 6a took miscounts
and carrier damage off the typed draw, so at retailers it wrote quality rejections alone, which A6.21 has no share for. At small shops it wrote
all three of its reasons, one unit to the line's whole count missing, with no deduction behind them.

    seed=5000 docs/sizing/receiving_split.py        by hand on GitHub: pricing the orders reads the stale price cells
"""
import sys
from collections import defaultdict
from math import ceil
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a622_feasibility as f  # it puts tests/ and generation/ on the path
import seed_config as c
import seed_plant_stockouts
from seed_ladder import CENTS, SHARE_ACCOUNT
from seed_retailer import RETAILER_KEY

RATE = {"walmart": 0.006, "whole_foods": 0.006, "kroger": 0.005, "sprouts": 0.005, "costco": 0.004, "regional": 0.004}      # of lines; small shops read Regional's
MIX = {"default": {"carrier_damage": 0.50, "receiving_miscount": 0.30, "quality_rejection": 0.20},
       "whole_foods": {"carrier_damage": 0.40, "receiving_miscount": 0.25, "quality_rejection": 0.35}}
ASSESS = {"walmart": 0.26, "kroger": 0.22, "costco": 0.16, "whole_foods": 0.28, "sprouts": 0.20, "regional": 0.12}           # of those lines, fined
FEE_MULT, CLAMP = 1.2, (25.0, 2000.0)
A621 = {"any": .025, "miscount": .40, "short": .45, "over": .15}
LOST = [0.10 + 0.30 * (i + 0.5) / 25 for i in range(25)]        # seed_retailer refused 10 to 40% of the line


def refused(units: int, price: float, key: str) -> tuple[float, float]:
    """(units, the fine's $) one refused line is expected to come to."""
    low, high = CLAMP
    gone = [max(1, ceil(units * x)) for x in LOST]
    return mean(gone), ASSESS[key] * mean(min(high, max(low, FEE_MULT * n * price)) for n in gone)


def expected(pos: list[tuple]) -> dict[str, list[float]]:
    """{what: by the PO's year}, retailers."""
    key = {SHARE_ACCOUNT[a]: k for a, k in RETAILER_KEY.items()}
    out = defaultdict(lambda: [0.0] * f.N)
    for account, retail, o in pos:
        t = o.day.year - f.YEARS[0]
        if not retail or t not in range(f.N) or o.cancel or o.arrives > c.WINDOW_END:
            continue
        k = key[account]
        chance = RATE[k] * MIX.get(k, MIX["default"])["quality_rejection"]
        for ln in o.lines:
            if ln.cancelled or not ln.planned or seed_plant_stockouts.out(ln.sku, o.day):
                continue
            units, fine = refused(ln.planned, ln.price / CENTS, k)
            for what, v in (("lines received", 1), ("units received", ln.planned), ("lines refused", chance), ("units refused", chance * units),
                            ("fines, $", chance * fine), ("A6.21 miscounts", A621["any"] * A621["miscount"]), ("A6.21 shorts", A621["any"] * A621["short"]),
                            ("A6.21 overs", A621["any"] * A621["over"])):
                out[what][t] += v
    return dict(out)


def main() -> None:
    row = lambda name, xs, spec=",.0f": print(f"{name:62}" + "".join(f"{x:>13{spec}}" for x in xs))  # noqa: E731
    e = expected(f.placed())
    gross = [x * 1e6 for x in f.realism_bundle.load().constant("group9_ledger", "GROSS")]
    print("RETAILERS, expected a year")
    row("", f.YEARS, "")
    row("lines received", e["lines received"])
    row("refused on quality, the typed rate and mix: lines", e["lines refused"], ".1f")
    row("  units short of what shipped, % of units", [100 * x / y for x, y in zip(e["units refused"], e["units received"])], ".4f")
    row("  their fines, $: what A4.01's reading lost", e["fines, $"])
    row("  as % of gross, beside A4.01's 4.50 / 5.25 / 6.00", [100 * x / y for x, y in zip(e["fines, $"], gross)], ".5f")
    print("\nA6.21'S THREE PARTS, lines a year, and who writes each")
    row("miscounts, 1.0% (seed_assessment, on A6.04's 1.0%)", e["A6.21 miscounts"])
    row("genuine shorts, 1.125% (the plant's stockouts, on A5.12)", e["A6.21 shorts"])
    row("over-ship, 0.375% (seed_over_ship, on A5.13's 0.3 to 0.5%, off)", e["A6.21 overs"])
    print(f"\nSMALL SHOPS: {100 * RATE["regional"]:.1f}% of lines arrived short, one unit to the whole line, for one of three reasons "
          f"({', '.join(f'{k} {100 * v:.0f}%' for k, v in MIX['default'].items())}). A6.21's miscount is 1.0%.")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    if c.RUN_SEED in range(30):
        raise SystemExit("a built world's run seed: start it with seed=5000")
    main()
