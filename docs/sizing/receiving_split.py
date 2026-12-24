"""U11 slice 10: what the typed receiving rate and mix (seed_config.RECEIVING_DISCREPANCY_*) still write, against A6.21's split. Expectations on
test_seed_ladder's made-up sales: nothing is drawn but the orders themselves.

A6.21: 2.5% of receipts differ; retailer miscount 40%, genuine short 45% (A5.12's, not a second short), over-ship 15% (A5.13's). Slice 6a took miscounts
and carrier damage off the typed draw, so at retailers it writes quality rejections alone, which A6.21 has no share for. At small shops it writes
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
import seed_small_accounts
from seed_ladder import CENTS, SHARE_ACCOUNT
from seed_retailer import RETAILER_KEY

A621 = {"any": .025, "miscount": .40, "short": .45, "over": .15}
LOST = [0.10 + 0.30 * (i + 0.5) / 25 for i in range(25)]        # seed_retailer refuses 10 to 40% of the line


def refused(units: int, price: float, key: str) -> tuple[float, float]:
    """(units, the fine's $) one refused line is expected to come to."""
    low, high = c.CHARGEBACK_CLAMP["receiving_discrepancy"]
    gone = [max(1, ceil(units * x)) for x in LOST]
    return mean(gone), c.RECEIVING_CB_ASSESS[key] * mean(min(high, max(low, c.RECEIVING_CB_FEE_MULT * n * price)) for n in gone)


def expected(pos: list[tuple]) -> dict[str, list[float]]:
    """{what: by the PO's year}, retailers."""
    key = {SHARE_ACCOUNT[a]: k for a, k in RETAILER_KEY.items()}
    out = defaultdict(lambda: [0.0] * f.N)
    for account, retail, o in pos:
        t = o.day.year - f.YEARS[0]
        if not retail or t not in range(f.N) or o.cancel or o.arrives > c.WINDOW_END:
            continue
        k = key[account]
        chance = c.RECEIVING_DISCREPANCY_RATE[k] * c.RECEIVING_DISCREPANCY_MIX.get(k, c.RECEIVING_DISCREPANCY_MIX["default"])["quality_rejection"]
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
    row("  their fines, $: what A4.01's reading would lose", e["fines, $"])
    row("  as % of gross, beside A4.01's 4.50 / 5.25 / 6.00", [100 * x / y for x, y in zip(e["fines, $"], gross)], ".5f")
    print("\nA6.21'S THREE PARTS, lines a year, and who writes each today")
    row("miscounts, 1.0% (seed_assessment, on A6.04's 1.0%)", e["A6.21 miscounts"])
    row("genuine shorts, 1.125% (the plant's stockouts, on A5.12)", e["A6.21 shorts"])
    row("over-ship, 0.375% (seed_over_ship, on A5.13's 0.3 to 0.5%, off)", e["A6.21 overs"])
    like = seed_small_accounts.LIKE
    print(f"\nSMALL SHOPS: {100 * c.RECEIVING_DISCREPANCY_RATE[like]:.1f}% of lines arrive short, one unit to the whole line, for one of three reasons "
          f"({', '.join(f'{k} {100 * v:.0f}%' for k, v in c.RECEIVING_DISCREPANCY_MIX['default'].items())}). A6.21's miscount would be 1.0%.")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    if c.RUN_SEED in range(30):
        raise SystemExit("a built world's run seed: start it with seed=5000")
    main()
