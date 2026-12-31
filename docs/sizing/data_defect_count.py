"""U11 slice 3: A5.10's data_defect rows beside the item-setup errors that must cause them, and what data-defect shorts would do to
A5.11. Offline, about two minutes:

    python docs/sizing/data_defect_count.py

Ruled 2026-12-22 (by the reviewer, for owner review): A6.01 counts the errors, 25% of the setups with a registered day. A5.10's 20
is the weight a Cinderhaven row draws. A row that draws data_defect keeps it only where its own PO carries a size under an
uncorrected error that day, and that error was charged (slice 6a). Any other takes another reason and is written.

It prints no count from the drawn errors: how many rows wait or are renamed, and which errors have none, are truth's (DECISIONS
2026-11-09, "an aggregate of truth is truth"). The error figures are expectations from A6.01's rate. The rows are those A5.10's 20
draws, before any cause is looked for. The cuts are read off the rows as written, on tests/po_world.py's made-up shelves.
"""
import contextlib
import io
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "generation")]
import po_world
import pytest
import realism_bundle
import seed_config as c
import seed_distributor
import seed_error_injection
import seed_orders
import seed_po_revisions as po
import seed_retailer
import seed_shared
import seed_small_accounts
from seed_ladder import SHARE_ACCOUNT

YEARS = [c.WINDOW_START.year + t for t in range(3)]
#: the data_defect share of each account's shorts, as seed_config typed it when this was sized. Gone since U10's PR 89: a plant stockout never
#: carries one, and no row registered them
OLD_MIX = {"Walmart": 0.07, "Kroger": 0.08, "Costco": 0.10, "WF": 0.25, "Sprouts": 0.15, "Regional": 0.20}
OLD_DISTRIBUTOR_MIX = 0.05
B = realism_bundle.load()
g10 = lambda n: B.constant("group10_floors", n)  # noqa: E731
A512 = (2.00, 2.75, 3.50)
row = lambda name, v, f=",.1f": print(f"  {name:<74}" + "".join(f"{x:>11{f}}" for x in v))  # noqa: E731


def dropped(o, *_key) -> None:
    """As before the ruling: no data_defect row is written, whatever its PO carries."""
    o.rows = [x for x in o.rows if x.reason != po.NEEDS_ERROR]


def placed(need=po._need_a_cause) -> list[tuple]:
    """[(account, Order)], every wholesale PO after its revisions, on made-up sales and `need`'s rule for data_defect rows."""
    with pytest.MonkeyPatch.context() as mp, contextlib.redirect_stdout(io.StringIO()):
        for m in (seed_retailer, seed_distributor):
            mp.setattr(m, "wholesale_orders", lambda _cur, accounts, price: po_world.plans(accounts, price))
        mp.setattr(po, "_need_a_cause", need)
        out = [(SHARE_ACCOUNT[a], o) for a, o in seed_retailer.standing_pos(None, seed_retailer.stale_cells())]
        out += [(SHARE_ACCOUNT[a], o) for a, o in seed_distributor.standing_pos(None)]
        return out + [("small", o) for _, _, o in seed_small_accounts.standing_pos(B)[2]]


def cuts(world) -> list[float]:
    """Cinderhaven's own cuts and cancels, % of units originally ordered, by the PO's year."""
    off, asked = Counter(), Counter()
    for _, o in world:
        at = {id(ln): ln.original for ln in o.lines}
        asked[o.day.year] += sum(at.values())
        for x in o.rows:
            if x.line is not None and x.after is not None:
                off[o.day.year] += (x.before - x.after) * (x.who == po.CINDERHAVEN)
                at[id(x.line)] = x.after
            elif x.kind == "cancel_order":
                off[o.day.year] += sum(at.values()) * (x.who == po.CINDERHAVEN)
    return [100 * off[y] / asked[y] for y in YEARS]


def shelf_log() -> list[tuple[str, str, date, date]]:
    """[(account, size, first day, last day or date.max)], one a door-group: the seeders' own, no database."""
    rows, kept = {}, seed_shared.copy_rows
    seed_shared.copy_rows = lambda _cur, table, _cols, data: rows.__setitem__(table, data)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            stores = seed_shared.seed_stores(None, c.init_rng(c.SHARED_STREAMS["stores"]))
            seed_shared.seed_distribution_log(None, c.init_rng(c.SHARED_STREAMS["distribution_log"]), stores)
    finally:
        seed_shared.copy_rows = kept
    seller = {s["store_id"]: s["retailer_id"] or s["distributor_id"] for s in stores}
    out = set()
    for sku, store, since, gone in rows["raw.distribution_log"]:
        for a in {seller[store]} | ({"DIST-UNFI"} if seller[store] == "RET-WHOLEFOODS" else set()):   # A7.30's leg
            out.add((a, sku, since, gone or date.max))
    return sorted(out)


def lines_in_error(log, only=lambda _day: True) -> tuple[list, dict, dict]:
    """The setups with a registered day that `only` takes; the expected lines that ship under an uncorrected error, {(account, year): n}; and all its lines.
    A size's lines are its account's (A5.02 x A5.37) shared evenly over the sizes it carries."""
    first, last, wrong, lines = defaultdict(dict), {}, defaultdict(float), {}
    for a, sku, since, gone in log:
        first[a][sku] = min(since, first[a].get(sku, since))
        last[a, sku] = max(gone, last.get((a, sku), gone))
    made = [m for m in seed_error_injection.setups(first) if only(m[2])]
    for a in first:
        name = SHARE_ACCOUNT[a]
        for t, y in enumerate(YEARS):
            middle = date(y, 7, 1)
            carried = sum(day <= middle < last[a, s] for s, day in first[a].items())
            lines[name, y] = g10("POS")[name][t] * g10("A537_LINES")[name]
            if not carried:
                continue
            for _, sku, day in (m for m in made if m[0] == a):
                d = max(day, date(y, 1, 1))
                while d.year == y and d < last[a, sku]:
                    wrong[name, y] += (c.A601_LAUNCH_DEFECTS / 100 * seed_error_injection.still_wrong((d - day).days)
                                       * lines[name, y] / carried / 365)
                    d += timedelta(days=1)
    return made, wrong, lines


def main() -> None:
    log = shelf_log()
    made, wrong, lines = lines_in_error(log)
    hosts = {k for k, n in wrong.items() if n}
    drawn = placed(lambda *_: None)                             # every row under its first reason
    drew = [(a, o.day.year, x) for a, o in drawn for x in o.rows if x.reason == po.NEEDS_ERROR]
    rows = Counter((a, y, x.kind) for a, y, x in drew)
    of = lambda who, y: sum(n for (a, at, _), n in rows.items() if at == y and who(a))  # noqa: E731
    print(f"{'':<76}" + "".join(f"{y:>11}" for y in YEARS))

    print("THE ERRORS A6.01 COUNTS")
    row("setups made in the window, seed 0's shelf log, DPI's left out", [sum(d.year == y for *_, d in made) for y in YEARS], ",.0f")
    row("2022's launches still on their chain's shelf, by the day they were set up", [
        sum(d < c.WINDOW_START for *_, d in made), 0, 0], ",.0f")
    row("expected to go live wrong, 25% of them", [sum(d.year == y for *_, d in made) * c.A601_LAUNCH_DEFECTS / 100 for y in YEARS])
    five = 1.0
    for share in c.A214_MIX.values():
        five *= 1 - share / 100
    print(f"  A6.04's 3% an attribute gives a wrong setup in {100 * (1 - .97 ** len(c.A214_MIX)):.1f}% on A2.14's {len(c.A214_MIX)} classes, "
          f"{100 * (1 - .97 ** 9):.1f}% on 9 attributes, {100 * (1 - .97 ** 10):.1f}% on 10; A2.14's own shares, drawn apart, {100 * (1 - five):.1f}%")
    print(f"  A2.14 holds defective sizes at 20 to 25%; the product file plants {c.A616_CARRY[0]}%")
    standing = []
    for y in YEARS:
        end, clean = date(y, 12, 31), defaultdict(lambda: 1.0)
        for _, sku, day in made:
            if day <= end:
                clean[sku] *= 1 - c.A601_LAUNCH_DEFECTS / 100 * seed_error_injection.still_wrong((end - day).days)
        live = {s for _, s, since, gone in log if since <= end < gone}
        standing.append(100 * sum(1 - clean[s] for s in live) / len(live))
    row("sizes with an uncorrected error at a partner at the year's end, expected %", standing)

    print("THE ROWS A5.10'S 20 DRAWS, before any cause is looked for")
    row("data_defect rows, all accounts", [of(lambda a: True, y) for y in YEARS], ",.0f")
    row("  of them cuts and cancels", [sum(n for (_, at, k), n in rows.items() if at == y and k != "date_change") for y in YEARS], ",.0f")
    row("  of them for the whole order", [sum(at == y and x.line is None for _, at, x in drew) for y in YEARS], ",.0f")
    row("  at the small shops, which have no setup", [of(lambda a: a == "small", y) for y in YEARS], ",.0f")
    row("Cinderhaven's rows in all", [sum(x.who == po.CINDERHAVEN for _, o in drawn for x in o.rows if o.day.year == y) for y in YEARS], ",.0f")

    print("WHERE THEY MEET")
    row("lines shipped under an uncorrected error, expected", [sum(n for (_, at), n in wrong.items() if at == y) for y in YEARS])
    launches = lines_in_error(log, only=lambda day: day < c.WINDOW_START)[1]
    row("  of them 2022's launches", [sum(n for (_, at), n in launches.items() if at == y) for y in YEARS])
    print("    (a622_feasibility.py's 262 / 482 / 701 is a ceiling: it puts each launch on every PO of four accounts)")
    row("  % of the retailers' and distributors' lines", [100 * sum(n for (_, at), n in wrong.items() if at == y)
                                                         / sum(n for (_, at), n in lines.items() if at == y) for y in YEARS], ".2f")
    row("rows at an account and year with such a line: a ceiling, never the count", [sum(
        n for (a, at, _), n in rows.items() if at == y and (a, at) in hosts) for y in YEARS], ",.0f")
    share = {k: wrong[k] / lines[k] for k in hosts}
    row("rows whose own line is one, expected", [sum(n * share.get((a, at), 0) for (a, at, _), n in rows.items() if at == y)
                                                 for y in YEARS], ".2f")

    print("CINDERHAVEN'S OWN CUTS, % of units originally ordered, off the rows as written")
    row("before: no data_defect row written, and none renamed", cuts(placed(dropped)), ".3f")
    row("now", cuts(placed()), ".3f")
    row("A5.12, signed", A512, ".3f")

    two_clocks(log, made, lines)

    print("DATA-DEFECT SHORTS AGAINST A5.11, if built beside the plant's own")
    fill, invoiced = [f / 100 for f in (96.3633, 95.2823, 94.2014)], []
    share_of, points = B.constant("group9_ledger", "SHARE"), []
    for t in range(3):
        accounts = {a: share_of[a][t] for a in lines_accounts(lines)}
        weight = sum(v * mix_share(a) / (1 - mix_share(a)) for a, v in accounts.items()) / sum(accounts.values())
        points.append(100 * (1 - fill[t]) * weight)
        invoiced.append(g10("wholesale")(t) * 1e6 * sum(accounts.values()) / (sum(accounts.values()) + share_of["small"][t]))
    ordered = [v / f for v, f in zip(invoiced, fill)]
    row("invoiced to retailers and distributors, $", invoiced, ",.0f")
    row("A5.11's internal fill, signed", [100 * f for f in fill], ".4f")
    row("(1) at the shortfall mix's data_defect share of all shorts: points of fill", points, ".3f")
    row("    dollars not shipped", [o * p / 100 for o, p in zip(ordered, points)], ",.0f")
    row("    internal fill after", [100 * f - p for f, p in zip(fill, points)], ".4f")
    money = [sum(ordered[t] * share_of[a][t] / sum(share_of[x][t] for x in lines_accounts(lines)) * share.get((a, y), 0)
                 for a in lines_accounts(lines)) for t, y in enumerate(YEARS)]
    row("(2) every line under an uncorrected error refused, the most A6.01 allows: points", [100 * m / o for m, o in zip(money, ordered)], ".3f")
    row("    dollars not shipped", money, ",.0f")
    row("    internal fill after", [100 * f - 100 * m / o for f, m, o in zip(fill, money, ordered)], ".4f")


def two_clocks(log, made, lines) -> None:
    """A6.09's "corrected before any financial consequence" on this stream: found, then corrected, then the first line ships."""
    print("A6.09'S 'CORRECTED IN TIME' ON THE TWO CLOCKS, expected, the window's setups")
    lag = c.A610_LAG_DAYS["item_setup"]
    found_by = lambda days: 1 - seed_error_injection.still_wrong(days * c.A601_PERSISTENCE[0] / lag)  # noqa: E731
    inside = [m for m in made if m[2] >= c.WINDOW_START]
    waits = []
    for a, _, day in inside:
        carried = len({sku for x, sku, since, gone in log if x == a and since <= day < gone})   # sizes, not the log's door-groups
        waits.append(max(1, round(365 * carried / lines[SHARE_ACCOUNT[a], day.year])))
    errors = len(inside) * c.A601_LAUNCH_DEFECTS / 100
    each = c.A601_LAUNCH_DEFECTS / 100
    print(f"  days from go-live to the size's next PO at that account, median: {sorted(waits)[len(waits) // 2]}")
    print(f"  errors: {errors:.1f}")
    print(f"  corrected by that PO, found or not: {sum(each * (1 - seed_error_injection.still_wrong(w)) for w in waits):.2f}")
    print(f"  found and corrected by it: a ceiling, for found must come first. By the size's NEXT PO, one line a PO, every error findable: "
          f"{sum(each * found_by(w) * (1 - seed_error_injection.still_wrong(w)) for w in waits):.2f}")
    print(f"  A6.09's 25%: {errors * c.A609_RESOLUTION['corrected'] / 100:.2f}, 45%: "
          f"{errors * c.A609_RESOLUTION['corrected_after_consequence'] / 100:.2f}, 30% never found: "
          f"{errors * c.A607_NEVER_DETECTED[0] / 100:.2f}")
    early = [(c.WINDOW_START - day).days for *_, day in made if day < c.WINDOW_START]
    left = [each * seed_error_injection.still_wrong(d) for d in early]
    print(f"  2022's {len(early)} launch setups: {each * len(early):.2f} errors, {sum(left):.2f} still wrong on the window's first day, "
          f"{sum(n * found_by(d) for n, d in zip(left, early)):.2f} of them found before it")


def lines_accounts(lines) -> list[str]:
    return sorted({a for a, _ in lines})


def mix_share(name: str) -> float:
    return OLD_DISTRIBUTOR_MIX if name in seed_orders.DISTRIBUTORS else OLD_MIX[name]


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    main()
