"""U11 slice 11: what of disaster 1 only the answer key says. It runs in the private spec repository alone, by its keystroke-truth.yml.

    python docs/sizing/keystroke_truth.py run                    run seed 0, built twice as far as the deductions: the switch off, then on
    python docs/sizing/keystroke_truth.py run --seeds 0 7        other worlds too, for their centers

1. A4.02's three buckets by year, off and on (ruling 20261225-0100, section 0). Which bucket a deduction falls in is who was wrong, in
   truth.deduction_errors, so no public log may hold it. If a whole point of 2024 moves in run seed 0, it goes to the owner.
2. The center the disaster takes, and each one it passed over, with why (section 2, reading 3).
3. The ordinary Sprouts promotions that give way to the match, and what they would have cost (reading 4). None is named by its size.
4. The boxes never sent: how many, their sales and their margin, and 2024's subscription orders with the switch on and with those put back (ruling 20261225-0230,
   condition 6). The public build says only that its own count agrees. These are the close table's lines."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "generation")]
PRIVATE_REPO = "lailarallc/cinderhaven-data-realism"
YEAR = "2024"


def refuse_elsewhere() -> None:
    if os.environ.get("GITHUB_REPOSITORY") != PRIVATE_REPO:
        raise SystemExit(f"refusing: this prints the answer key. It runs in {PRIVATE_REPO} alone, by its keystroke-truth.yml")


def gave_way(cur, b) -> list[dict]:
    """The ordinary events the match overlaps: first day, last day, and what each costs Cinderhaven at the units its weeks sold."""
    import seed_case_pack as k
    import seed_promo_calendar as calendar
    import seed_trade_claims as claims
    from seed_config import wholesale_price
    events = calendar.account_year(k.SPROUTS, k.SCRIPTED.match_from.year)
    after, out = k.match_event(events), []
    for sku, account, first, last, _depth, _kind, funding in (e for e in events if e not in after):
        cur.execute("SELECT coalesce(sum(units_sold), 0) FROM raw.scan_data JOIN raw.stores USING (store_id) WHERE retailer_id = %s AND sku = %s"
                    " AND week_ending BETWEEN %s AND %s", (account, sku, first, last))
        value = float(cur.fetchone()[0]) * wholesale_price(account, sku, first)
        out.append({"first": str(first), "last": str(last), "$": round(sum(claims.event_cost(claims.Event("", account, sku, first, last, funding, value), b).values()), 2)})
    return out


def unsent(cur, b) -> dict:
    """The boxes of those who left early, planned again as the ledger's reader does, and the year's subscription orders in raw."""
    import seed_case_pack as k
    boxes, t = k.lost_on_the_site(cur, b)[1], int(YEAR) - k.WINDOW_START.year
    cur.execute("SELECT count(*) FROM raw.shopify_orders WHERE subscription_id IS NOT NULL AND extract(year FROM created_at) = %s", (int(YEAR),))
    return {"boxes": len(boxes), "sales": sum(o["subtotal"] for o in boxes) / 100, "margin": len(boxes) * k.box_margin(b, t), "sent": cur.fetchone()[0]}


def one(on: bool, out: Path) -> None:
    """This process's run seed, built as far as the deductions, with the switch as asked."""
    import harness
    os.environ["DATABASE_URL"] = harness.dsn(harness.harness_values())       # seed_config reads it on import
    import ci_seeds
    import seed_case_pack
    seed_case_pack.CASE_PACK_ON = on
    ci_seeds._build_scan_world(ci_seeds.TRUTH_STEPS, keys=False)
    import a402_split
    import realism_bundle
    import seed_case_pack as k                   # a world that came back was built again on fresh modules
    import seed_runs
    import seed_trade_claims
    b = realism_bundle.load()
    with seed_runs._validator_conn() as conn, conn.cursor() as cur:
        split = a402_split.read(cur, frozenset(b.constant("group10_floors", "A1017_MEAN")), seed_trade_claims.overbilled(b))
        found = {"split": {str(y): by for y, by in split.items()}, "came back": os.environ.get(harness.DISASTER_1_OFF)}
        if k.active():
            found |= {**k.record()["kept"], "gave way": gave_way(cur, b), "unsent": unsent(cur, b)}
    out.write_text(json.dumps(found), encoding="utf-8")


def build(seed: int, on: bool) -> dict:
    import harness
    with tempfile.TemporaryDirectory() as tmp:
        out, log = Path(tmp) / "found.json", Path(tmp) / "log"
        with log.open("w", encoding="utf-8") as f:
            r = subprocess.run([sys.executable, __file__, "one", "--switch", "on" if on else "off", "--out", str(out)], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT,
                               env=harness.child_env(harness.harness_values(), seed))
        if r.returncode:
            print(log.read_text(encoding="utf-8", errors="replace")[-4000:])          # the private repository's own log
            raise SystemExit(f"run seed {seed}, the switch {'on' if on else 'off'}: not built")
        return json.loads(out.read_text(encoding="utf-8"))


def buckets(off: dict, on: dict) -> list[str]:
    """A4.02's lines, points of the pool, and whether 2024 prints other whole points."""
    share = lambda world, y: " / ".join(f"{100 * v:.1f}" for v in world[y].values())  # noqa: E731
    lines = [f"  {y}: {share(off, y)} off, {share(on, y)} on" for y in off]
    moved = [name for name in off[YEAR] if round(100 * off[YEAR][name]) != round(100 * on[YEAR][name])]
    return [f"A4.02, points of the pool: {' / '.join(off[YEAR])}", *lines,
            f"  {YEAR}'s whole points move in: {', '.join(moved)}. It goes to the owner" if moved else f"  no whole point of {YEAR} moves"]


def said(seed: int, on: dict) -> list[str]:
    if on["came back"]:
        return [f"run seed {seed}: it came back ({on['came back']}), so disaster 1 is wholly off there"]
    if "center" not in on:
        return [f"run seed {seed}: no size fits, so disaster 1 does not happen there"]
    (day, center), u = on["center"], on["unsent"]
    return [f"run seed {seed}: center {center + 1} is taken, by its order of {day}", *(f"  passed over: center {c + 1}, order of {d}: {why}" for d, c, why in on["passed"]),
            *(f"  an ordinary Sprouts promotion gave way: {e['first']} to {e['last']}, ${e['$']:,.2f}" for e in on["gave way"]),
            f"  boxes never sent: {u['boxes']}, sales ${u['sales']:,.2f}, margin ${u['margin']:,.2f}. {YEAR}'s subscription orders: {u['sent'] + u['boxes']:,} off, {u['sent']:,} on"]


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="do", required=True)
    sub.add_parser("run").add_argument("--seeds", type=int, nargs="+", default=[0])
    q = sub.add_parser("one")
    q.add_argument("--switch", choices=("on", "off"), required=True)
    q.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    refuse_elsewhere()
    if a.do == "one":
        one(a.switch == "on", a.out)
        return 0
    for seed in a.seeds:
        on = build(seed, True)
        print("\n".join([*(buckets(build(seed, False)["split"], on["split"]) if not seed else []), *said(seed, on)]), flush=True)
    return 0


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    sys.exit(main(sys.argv[1:]))
