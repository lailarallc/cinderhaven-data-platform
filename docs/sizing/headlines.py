"""Seed 0 before and after a change, off the two files seed-runs.yml's seed0 job sent. No database.

    python docs/sizing/headlines.py docs/sizing/dispute_draws/before.json docs/sizing/dispute_draws/after.json     on a runner (by-hand.yml)

Every first-order row (the owner queue's STOP list) at the precision it prints, before and after. One that moved goes to the owner, and nothing is
adjusted. Then every table and canon key that moved, against the list the change was allowed (tests/probes/dispute_draws.py for the tables).
The first hold, EBITDA, the credit line and the equity call are the spec's daily ledger's. It reads no built world, so they are shown to stand by its
vendored files being the same at both commits, and the built world's by the supplier invoices' own hash.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "generation")]
from probes.dispute_draws import MAY_MOVE  # noqa: E402

YEARS = ("cy2023", "cy2024", "cy2025")
#: canon keys that read a table on the list (DECISIONS, 2026-12-24)
KEYS_MAY_MOVE = re.compile(r"(disputes|recoveries|deductions_recovery|lifecycle)\..*|deductions\.cross_channel_(uncontested_\w+|annualized)\..*|"
                           r"revenue\.net_collected_retailer\..*|payments\.retailer_mean_deduction_rate\..*|margin\.contribution_commercial_pct\..*|"
                           r"sku_scoring\.loaded_margin_pct_p25\..*|trade\.(op_waste_retailer|op_waste_retailer_events|op_waste_retailer_rate_pct|"
                           r"all_in_retailer_annual|all_in_retailer_rate_pct)\..*|window\.(retailer_deductions|distributor_deductions|retailer_disputes)")
LEDGER = ("A9.02 EBITDA", "A9.04 headcount", "A9.14 credit line", "A10.19 equity call and the first supplier hold")
ELSEWHERE = {"A1.05": "banner margins, a registry row no world shows", "A4.02": "the answer key's: seed-runs.yml, tier draws, says stood still or moved",
             "A5.38": "account by account in the compare run; the largest account is below"}


def pct(part, whole):
    return 100 * part / whole


def rows(k: dict) -> dict:
    """{row and period: (figure, the decimals its row prints)}."""
    f = lambda key: float(k[key])  # noqa: E731
    out = {}
    for i, y in enumerate(YEARS):
        gross = f(f"revenue.combined_invoiced.{y}")
        out[f"A1.01 gross, $M, {y}"] = gross / 1e6, 1
        if i:
            out[f"A1.02 growth, %, {y}"] = pct(gross, f(f"revenue.combined_invoiced.{YEARS[i - 1]}")) - 100, 1
        out[f"A8.01 own site's share of gross, %, {y}"] = pct(f(f"revenue.dtc_gross.{y}"), gross), 1
        out[f"A3.02 margin at loaded standard cost, %, {y}"] = f(f"margin.loaded_standard_pct.{y}"), 0
        out[f"A4.01 the part canon keys hold, % of gross, {y}"] = pct(sum(f(f"{key}.{y}") for key in (
            "deductions.operational_waste_ex_billback", "deductions.distributor_total", "chargebacks.retailer_amount")), gross), 2
        out[f"A4.14 trade allowance, % of gross, {y}"] = pct(f(f"trade.structural_allowance.{y}"), gross), 2
        out[f"A9.11 days to pay, {y}"] = f(f"workingcapital.dso_days.{y}"), 0
        out[f"A5.11 internal fill, %, {y}"] = f(f"fulfillment.fill_rate_internal_pct.{y}"), 2
    return out | {"A4.01 deductions and fines a year, % of sales, last 52 weeks": (f("trade.op_waste_rate_pct.trailing_52w"), 2),
                  "retailers' deductions, % of sales, 52 weeks to the last scan": (f("trade.op_waste_retailer_rate_pct.trailing_52w"), 2),
                  "retailers' all-in trade, % of sales, the same weeks": (f("trade.all_in_retailer_rate_pct.trailing_52w"), 2),
                  "A5.38 the largest account's share of orders, %": (100 * f("concentration.top_retailer_share_of_orders.all_time"), 1),
                  "A3.04 Walmart's price a unit, $": (f("price.walmart_realized_wholesale.all_time"), 2),
                  "A4.07 recovered per disputed dollar, %": (f("deductions_recovery.cross_channel_recovered_per_disputed_pct.all_time"), 1)}


def compare(before: dict, after: dict, ledger_moved: bool) -> tuple[list[str], list[str]]:
    """(the table's lines, what goes to the owner or comes back as a defect)."""
    lines, bad, was, now = [], [], rows(before["keys"]), rows(after["keys"])
    for name, (v, d) in was.items():
        w = now[name][0]
        moved = round(v, d) != round(w, d)
        lines.append(f"{name:62}{v:>12,.{d}f}{w:>12,.{d}f}  {'MOVED' if moved else 'same'}")
        if moved:
            bad.append(f"a first-order figure moved, to the owner: {name}")
    lines += [f"{name:62}{'the ledger':>24}  {'ITS FILES MOVED' if ledger_moved else 'same'}" for name in LEDGER]
    lines += [f"{row:62}{why}" for row, why in ELSEWHERE.items()]
    if ledger_moved:
        bad.append("vendor/realism is not the same at the two commits")
    for what, of, allowed in (("table", "tables", MAY_MOVE.__contains__), ("canon key", "keys", KEYS_MAY_MOVE.fullmatch), ("costing hash", "costing", lambda _: False)):
        moved = sorted(k for k in before[of].keys() | after[of].keys() if before[of].get(k) != after[of].get(k))
        lines.append(f"{what}s moved: {len(moved)}")
        bad += [f"{what} moved, and is not on the list: {k}" for k in moved if not allowed(k)]
    if after["switched_on"] or before["switched_on"]:
        bad.append("one side was built with a switch on")
    return lines, bad


def main(paths: list[str]) -> int:
    before, after = (json.loads(Path(p).read_text(encoding="utf-8")) for p in paths)
    diff = subprocess.run(["git", "diff", "--quiet", before["commit"], after["commit"], "--", "vendor/realism"], cwd=ROOT).returncode
    if diff > 1:
        raise SystemExit("a commit of the two is not in this clone: fetch it")
    lines, bad = compare(before, after, diff == 1)
    print("\n".join([f"{'':62}{'before':>12}{'after':>12}", *lines, "", *(bad or ["nothing moved off the list, and no first-order figure moved"])]))
    return 1 if bad else 0


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    sys.exit(main(sys.argv[1:]))
