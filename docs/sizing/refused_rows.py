"""Which deductions A6.21's receiving change adds and takes away, and why (owner queue 20261224-1730, condition 1).

Both seeders are run on tests/po_world.py's made-up sales by two checkouts' own code: the branch before and this one. A deduction is told by its order,
type, day and dollars, never by its id. Beside each that is on one side only: the error behind it, and whether its line, or another on
its load, was refused on quality before.

    seed=5000 docs/sizing/refused_rows.py origin/u11-s10        by hand on GitHub: it prints single errors, so never a built seed
"""
from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
READ = ("raw.retailer_deductions", "raw.retailer_receipt_lines", "raw.retailer_shipments", "truth.deduction_errors")


def world(root: Path) -> dict:
    """{table: rows} of READ, by the code in `root`."""
    sys.path[:0] = [str(root / "generation"), str(root / "tests")]
    import pytest

    import po_world
    import seed_config
    if seed_config.RUN_SEED in range(30):
        raise SystemExit("a built world's run seed: start it with seed=5000")
    with pytest.MonkeyPatch.context() as mp, contextlib.redirect_stdout(io.StringIO()):
        built = po_world.build(mp)
    return {t: built[t] for t in READ}


def deductions(w: dict) -> tuple[Counter, dict]:
    """(how many of each deduction, {deduction: its error row or None})."""
    error = {e["deduction_id"]: e for e in w["truth.deduction_errors"]}
    count, behind = Counter(), {}
    for d in w["raw.retailer_deductions"]:
        key = (d["order_id"], d["deduction_type"], str(d["deduction_date"]), f"{float(d['amount']):.2f}")
        count[key] += 1
        behind[key] = error.get(d["deduction_id"])
    return count, behind


def compare(before: dict, after: dict) -> tuple[list[str], dict]:
    """(a line for each deduction on one side only, {type: [rows added, dollars added]})."""
    refused = defaultdict(set)
    for r in before["raw.retailer_receipt_lines"]:
        if r["discrepancy_reason"] == "quality_rejection":
            refused[r["shipment_id"]].add(r["sku"])
    load = {s["order_id"]: s["shipment_id"] for s in before["raw.retailer_shipments"]}
    (was, was_behind), (now, now_behind) = deductions(before), deductions(after)
    lines, net = [], defaultdict(lambda: [0, 0.0])
    for side, only, behind, sign in (("added", now - was, now_behind, 1), ("gone", was - now, was_behind, -1)):
        for key, n in sorted(only.items()):
            order, kind, day, dollars = key
            net[kind][0] += sign * n
            net[kind][1] += sign * n * float(dollars)
            e, bad = behind[key], refused[load.get(order)]
            what = (f"{e['error_type']} on {e['sku'] or 'no one size'}" if e else "no error behind it")
            line = "its own line was refused" if e and e["sku"] in bad else "another line on its load was refused" if bad else "nothing refused on its load"
            lines.append(f"{side:<6} {order}  {day}  {kind:<20} ${float(dollars):>9,.2f}  {what}; before, {line}")
    return lines, {k: [n, round(v, 2)] for k, (n, v) in net.items()}


def main(argv: list[str]) -> None:
    if argv[0] == "--one":
        Path(argv[2]).write_text(json.dumps(world(Path(argv[1])), default=str), encoding="utf-8")
        return
    with tempfile.TemporaryDirectory() as tmp:
        there = Path(tmp) / "before"
        subprocess.run(["git", "worktree", "add", "--detach", str(there), argv[0]], cwd=ROOT, check=True, capture_output=True)
        sides = []
        for root in (there, ROOT):
            out = Path(tmp) / "rows.json"
            subprocess.run([sys.executable, __file__, "--one", str(root), str(out)], cwd=root, check=True)
            sides.append(json.loads(out.read_text(encoding="utf-8")))
        subprocess.run(["git", "worktree", "remove", "--force", str(there)], cwd=ROOT, check=True, capture_output=True)
    lines, net = compare(*sides)
    print("\n".join(lines))
    for kind, (n, dollars) in sorted(net.items()):
        print(f"net {kind:<20} {n:+d} rows, ${dollars:+,.2f}")


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main(sys.argv[1:])
