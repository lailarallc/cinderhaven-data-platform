"""U11 slice 10: A4.19's remittance residual, as main draws it and as the row and the owner's ruling (spec DECISIONS, 2026-11-30) have it.

The row: "Remittance residual target 2% of REMITTANCE GROSS AMOUNT (denominator named), tolerance +/-0.5 pts". The ruling: it sits inside A4.01's
pool, carved out of the known deduction lines pro rata by type, and is no longer added on top. Main adds r / (1 - r) of the known lines (trade
included), r near 2%, on top of them.

Two parts. `expected`: the registry's dollars alone. `world`: both seeders run in memory on made-up sales (tests/po_world.py), a run seed each, which
shows what no average can: the payments whose operational lines come to less than 2% of their gross. Small shops have no residual and are left out.

The floor (owner queue 20261224-1230): a payment's lump is no less than its lines that arrived with no type (A4.21) and its `other` (A4.05), or a
reader would find a line untyped on a day its payment called it explained. The ruling's floor is what raw shows: the lines in
raw.deduction_type_changes, and `other`. It passes at 1.5 to 2.5% of gross, whole and at every account. The second table takes every line that arrived
untyped, those under $250 or named after the window too, which raw never shows: for comparison only.

    seed=5000 docs/sizing/remittance_residual.py        by hand on GitHub (tests/ci_by_hand.py): it draws errors, so never on a built run seed
"""
import contextlib
import io
import json
import os
import random
import subprocess
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
import realism_bundle
import seed_deduction_types as types

WORLDS, YEARS, HOLD = 6, (2023, 2024, 2025), "2024-11-30"
ROW, ROOM = .02, .005                       # A4.19: 2% of remittance gross, +/-0.5 pts
BUILT = (.0337, .0407, .0462)               # A4.01's rate the built world is expected to read, from rates (DECISIONS, slice 6a)
BUILT_SEEDS = range(30)
b = realism_bundle.load()
g9 = lambda n: b.constant("group9_ledger", n)  # noqa: E731
g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
TYPES = tuple(g10("A405_SHARE"))
FLOORS = ("untyped in raw", "untyped")


def line(name, xs, f="14,.0f"):
    print(f"{name:66}" + "".join(f"{x:{f}}" for x in xs))


def expected() -> dict:
    """Dollars by year, from the registry: what retailers and distributors pay on, the two residuals, and the pool each would sit in."""
    out = defaultdict(list)
    for t, gross in enumerate(g9("GROSS")):
        gross *= 1e6
        paid = gross * (1 - g9("S_DTC")) * (1 - g9("SHARE")["small"][t] / 100)
        out["gross"].append(gross)
        out["paid"].append(paid)
        out["new"].append(ROW * paid)
        for name, rate in (("signed", g10("OPDED")[t]), ("built", BUILT[t])):
            out[f"{name} pool"].append(rate * gross)
            out[f"{name} old"].append(ROW / (1 - ROW) * (g9("TRADE") * paid + rate * gross))
    return dict(out)


def print_expected() -> None:
    e = expected()
    print("EXPECTED, from the registry. $ a year")
    line("", YEARS, "14")
    line("what retailers' and distributors' payments are struck on", e["paid"])
    line("main: 2% of the known lines, on top. A4.01 as signed", e["signed old"])
    line("main: the same, A4.01 as the built world is expected to read", e["built old"])
    line("  as % of all gross invoiced", [100 * x / y for x, y in zip(e["built old"], e["gross"])], "14.2f")
    line("the row: 2% of remittance gross, inside the pool", e["new"])
    line("  as % of all gross invoiced", [100 * x / y for x, y in zip(e["new"], e["gross"])], "14.2f")
    line("  over main's", [x / y for x, y in zip(e["new"], e["built old"])], "14.1f")
    line("  share of A4.01's pool as signed, %", [100 * x / y for x, y in zip(e["new"], e["signed pool"])], "14.1f")
    line("  share of the pool as built, %", [100 * x / y for x, y in zip(e["new"], e["built pool"])], "14.1f")
    print("\nTHE OTHER ROWS ON DOLLARS WITH NO REASON, % of the pool")
    kept, arrives = g10("A405_SHARE")["other"] / 100, g10("A421_UNITEMIZED")
    line("A4.05 (signed): never classified", [100 * kept] * 3, "14.1f")
    line("A4.21: arrives with no detail", [100 * arrives] * 3, "14.1f")
    line("A10.13 (signed): the most that may be unexplained", [100 * kept + 100 * arrives * 60 / 365] * 3, "14.2f")
    line("A4.21's and all of A4.05's `other`, as % of remittance gross, signed", [100 * (kept + arrives * (1 - kept)) * p / g for p, g in zip(e["signed pool"], e["paid"])], "14.2f")
    line("  the same on the pool as built", [100 * (kept + arrives * (1 - kept)) * p / g for p, g in zip(e["built pool"], e["paid"])], "14.2f")


def carve(payments: list[dict], seed: int) -> dict:
    """`payments`: account, day, gross, operational and residual $ each, as main writes them. What each year would hold under the row: a payment's
    residual is its own draw in the row's band on its gross, and no more than the operational lines it has. Then the same with each floor under it."""
    out = defaultdict(lambda: defaultdict(float))
    for p in payments:
        want = p["gross"] * min(ROW + ROOM, max(ROW - ROOM, random.Random(f"{seed}-{p['id']}").gauss(ROW, ROOM)))
        got = min(want, p["operational"])
        floored = {k: max(got, p[k]) for k in FLOORS}
        for key in (p["day"][:4], p["account"], "all", *(["to hold"] if p["day"] <= HOLD else [])):
            for what, v in (("payments", 1), ("gross", p["gross"]), ("operational", p["operational"]), ("old", p["old"]), ("new", got), *((k, p[k]) for k in FLOORS),
                            ("too small", got < want), ("missing", want - got), *((f"with {k}", v) for k, v in floored.items()),
                            *((f"{k} binds", v > got) for k, v in floored.items()),
                            *((f"{k} over the band", v > (ROW + ROOM) * p["gross"]) for k, v in floored.items())):
                out[key][what] += v
    return {k: dict(v) for k, v in out.items()}


def payments(world: dict, updates: list, keys: dict) -> list[dict]:
    """Every retailer and distributor payment, off the rows the seeders wrote with this unit's switches off. `keys`: po_world.keys, what
    each deduction draws its type on."""
    out, chance = [], types.chances(b)
    for ch in ("retailer", "distributor"):
        done, = [{r[-1]: r[:-1] for r in rows} for sql, rows in updates if f"UPDATE raw.{ch}_remittances " in sql]
        taken, floors = defaultdict(float), {k: defaultdict(float) for k in FLOORS}
        for d in world[f"raw.{ch}_deductions"]:
            kind, amount, of = d["deduction_type"], float(d["amount"]), d["remittance_id"]
            if kind in TYPES:
                taken[of] += amount
                row = keys[d["deduction_id"]], kind
                if types.arrives_untyped(*row, chance[d[f"{ch}_id"]], TYPES):
                    floors["untyped"][of] += amount
                if kind == types.NEVER_NAMED or types.change_day(*row, amount, date.fromisoformat(d["deduction_date"]), chance[d[f"{ch}_id"]], TYPES):
                    floors["untyped in raw"][of] += amount
        for r in world[f"raw.{ch}_remittances"]:
            _, _, _, chargebacks, residual = map(float, done[r["remittance_id"]])
            out.append({"id": r["remittance_id"], "account": r[f"{ch}_id"], "day": r["received_date"], "gross": float(r["gross_amount"]),
                        "operational": taken[r["remittance_id"]] + chargebacks, "old": residual,
                        **{k: v[r["remittance_id"]] for k, v in floors.items()}})
    return out


def world() -> dict:
    """This process's run seed."""
    import pytest

    import po_world
    import seed_config
    if seed_config.RUN_SEED in BUILT_SEEDS:
        raise SystemExit("a built world's run seed: start it with seed=5000")
    updates = []
    with pytest.MonkeyPatch.context() as mp, contextlib.redirect_stdout(io.StringIO()):
        built = po_world.build(mp, updates)
        return carve(payments(built, updates, po_world.keys(built)), seed_config.RUN_SEED)


def print_worlds(worlds: list[dict]) -> None:
    print(f"\nON MADE-UP SALES, mean of {len(worlds)} worlds, by the day paid")
    print(f"{'':20}{'payments':>10}{'gross $':>14}{'main, $':>12}{'the row, $':>12}{'% of gross':>11}{'% of pool':>10}{'too small':>10}{'missing $':>11}")
    keys = [*map(str, (*YEARS, YEARS[-1] + 1)), "all", *sorted({k for w in worlds for k in w if "-" in k})]
    for key in keys:
        m = {what: sum(w.get(key, {}).get(what, 0) for w in worlds) / len(worlds)
             for what in ("payments", "gross", "operational", "old", "new", "too small", "missing")}
        if m["gross"]:
            print(f"{key:20}{m['payments']:10.0f}{m['gross']:14,.0f}{m['old']:12,.0f}{m['new']:12,.0f}{100 * m['new'] / m['gross']:11.2f}"
                  f"{100 * m['new'] / m['operational']:10.1f}{m['too small']:10.1f}{m['missing']:11,.0f}")
    for floor in FLOORS:
        print(f"\nWITH THE FLOOR: {'every line that arrived untyped, for comparison' if floor == 'untyped' else "the ruling's, the untyped lines raw shows"}, and `other`")
        print(f"{'':20}{'payments':>10}{'it binds on':>12}{'over 2.5%':>11}{'the floor, $':>14}{'it adds, $':>12}{'the lump, $':>13}{'% of gross':>11}{'% of pool':>10}")
        for key in keys:
            m = {what: sum(w.get(key, {}).get(what, 0) for w in worlds) / len(worlds) for what in
                 ("payments", "gross", "operational", "new", floor, f"with {floor}", f"{floor} binds", f"{floor} over the band")}
            if m["gross"]:
                share = 100 * m[f"with {floor}"] / m["gross"]
                print(f"{key:20}{m['payments']:10.0f}{m[f'{floor} binds']:12.1f}{m[f'{floor} over the band']:11.1f}{m[floor]:14,.0f}{m[f'with {floor}'] - m['new']:12,.0f}{m[f'with {floor}']:13,.0f}"
                      f"{share:11.2f}{100 * m[f'with {floor}'] / m['operational']:10.1f}{'' if 100 * (ROW - ROOM) <= share <= 100 * (ROW + ROOM) else '  outside 1.5 to 2.5%'}")
    old = sum(w["to hold"]["old"] for w in worlds) / len(worlds)
    print(f"\nHOLD LINE: main's residual takes ${old:,.0f} from payments to {HOLD}, over and above A4.01's pool. Inside the pool the row's takes nothing more,"
          f"\nso the built world has that much more cash. The spec's ledger charges A4.01 alone and never had either: the signed hold does not read it.")


def main() -> None:
    print_expected()
    first = int(os.environ.get("CINDERHAVEN_RUN_SEED", "0"))
    seeds = range(first, first + WORLDS)
    if set(seeds) & set(BUILT_SEEDS):
        raise SystemExit("a built world's run seed: start it with seed=5000")
    running = [subprocess.Popen([sys.executable, __file__, "--world"], stdout=subprocess.PIPE, text=True,
                                env=os.environ | {"CINDERHAVEN_RUN_SEED": str(i)}) for i in seeds]
    said = [p.communicate()[0] for p in running]
    if any(p.returncode for p in running):
        raise SystemExit("a world did not finish")
    print_worlds([json.loads(s.splitlines()[-1]) for s in said])


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    if sys.argv[1:] == ["--world"]:
        print(json.dumps(world()))
    else:
        main()
