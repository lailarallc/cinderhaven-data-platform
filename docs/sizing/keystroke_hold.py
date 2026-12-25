"""U11 slice 11's hold test: disaster 1's cost alone, and after every cost in the close table's section 1a, in order. Written before it runs.

    python docs/sizing/keystroke_hold.py vendor/realism          on a runner, about two minutes

Expected dollars at the registry's rates: no database, no built world. Two things are drawn, both run seed 0's: its shelf plan, which picks the item and says how fast it sells, and the
own site's plan, which says whose boxes stop and when. So the cost is seed 0's item's and no other world's. The basis is the spec's ledger on the rows signed at the time, at BASIS (ruling 20261224-2330, section 3): the run checks
that the ledger it was given is that commit's, prints the commit, and gives the signed line again first, or stops.

- **What decides:** the ledger's cost, counted whole on its days. The margin on the 2,000 jars the site and Amazon may lose together, spread over the three
  weeks of the listings, all at what a one-time order on the site keeps, or at what an order on Amazon does where one of its packs keeps more a jar; and the margin on Kroger's and Sprouts' cut lines on the first day of their week. The
  boxes the twelve who leave early never get are in it too, each at what a subscription order leaves, whole on the box's own day (owner, 2026-12-24; ruling
  20261225-0230, condition 3). It is run alone and after section 1a's costs. If either run moves the first hold, it is the owner's.
- **The deduction's timing is in it too** (ruling 20261225-0100, section 3). The dollars are inside A4.01's pool, which the ledger charges in full, so over 2024 it adds
  nothing. But Walmart takes them all on one day in September, and the other rows that give way to it fall across the year. So the whole deduction goes on its day, and
  comes off the year at an even share a day. Even days are the ruling's own arithmetic. The rows that really give way are drawn, and are not even.
- **What adds nothing:** Sprouts' match, inside the trade. The ledger charges it in full already.
- **Printed beside it, and not deciding:** the deduction's timing left out, the site's orders landing later in the year, and the deduction on top of the pool.

**As built** (owner, 2026-12-25): `keystroke_hold.py vendor/realism AMOUNT` takes the deduction at the dollars run seed 0's world has, which come from truth. So only
keystroke_truth.py calls it that way, in the private repository, and it refuses anywhere else.

No figure here is a limit to be met, and no scripted value or landing rule changes after it runs."""
from __future__ import annotations

import hashlib
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "generation"), str(ROOT / "tests")]
import promo_cash  # noqa: E402
from price_inversion_hold import EARLIER, case  # noqa: E402

BASIS = "e7606ed"                         # the spec commit every line of section 1a is on
LEDGER = "bea7c4c274ed5783caf08708f4bce17abbe8da85a7125b00ea8bc651785fbd89"      # its group9_ledger.py, SHA-256 of the file with Unix line ends
SIGNED = "2024-11-28", 5.995, (-0.592, -0.988, -1.181)
WEEKS, HUNDRED = 52, 100
NAME = "disaster 1, the case-pack keystroke"


def basis(folder: str) -> None:
    """Stop unless the ledger handed in is BASIS's."""
    path = next(p for p in (Path(folder, "scripts", "group9_ledger.py"), Path(folder, "group9_ledger.py")) if p.is_file())
    if hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != LEDGER:
        raise SystemExit(f"the ledger is not the one at spec commit {BASIS}: nothing is run")


def is_signed(row) -> bool:
    """Does `case`'s row for the signed rows alone give the signed line?"""
    _name, hold, note, ebitda = row
    day, size, years = SIGNED
    return (str(hold) == day and round(float(note.split()[0]), 3) == size
            and all(abs(float(x) - y) < 0.0006 for x, y in zip(ebitda.split(" / "), years, strict=True)))


def unsent(b) -> list[date]:
    """The days of the boxes never sent, as the build drops them."""
    import seed_case_pack as k
    import seed_own_site
    from price_inversion_shops import doors
    site = seed_own_site.plan(b, doors())
    *_, gone = k.leave(site["cancellations"], site["subscriptions"], site["orders"], k.item()[1])
    return [o["at"].date() for o in gone]


def expected(b, boxes: list[date], took: float | None = None) -> dict:
    """{part: {day: $}}, a positive sum a cost. `boxes`: unsent()'s. `took`: the deduction as built, where one is given, in place of the expected one. `cost` decides; `untimed`, `landing` and `deduction` are printed beside it."""
    import seed_case_pack as k
    import shelf_plan
    from seed_config import ALL_SKUS, LAUNCH_SKUS, WINDOW_START, wholesale_price
    from seed_ladder import CENTS, SHARE_ACCOUNT, account_targets
    s, t = k.SCRIPTED, k.SCRIPTED.keyed.year - WINDOW_START.year
    step, sku = k.item()
    if not sku:
        raise SystemExit("run seed 0 has no item, so there is nothing to test")
    span = (s.site_to - s.site_from).days + 1
    listed = next(p["msrp"] for p in ALL_SKUS + LAUNCH_SKUS if p["sku"] == sku)
    # the script does not split the jars between the two, so each is taken at the dearer place to lose it
    margin = s.most_jars * max(listed * k.site_margin(b, t), *(k.amazon_margin(b, sku, n, t) / n for n in b.constant("group9_ledger", "PACK_MIX")))
    cost = {s.site_from + timedelta(days=i): margin / span for i in range(span)}

    speed, quarter = shelf_plan.velocity()[-1], t * 4 + (s.keyed.month - 1) // 3

    def a_year(account, chain):
        """The dollars of the size an account orders that year: its signed year, shared by what each size on its list sells there at the list price."""
        sells = {x: speed(x, quarter, chain) * wholesale_price(account, x, s.keyed) for x in k.on_all_through(shelf_plan.chain_shelf(chain))}
        return account_targets(account, b)[s.keyed.year] / CENTS * sells[sku] / sum(sells.values())
    monday = s.plant_week - timedelta(days=5)
    for account, chain in ((k.KROGER, "Kroger"), (k.SPROUTS, "Sprouts")):
        if k.legs(step)[account]:
            kept = k.wholesale_margin(b, account, sku, monday) / wholesale_price(account, sku, monday)
            cost[monday] = cost.get(monday, 0.0) + a_year(account, chain) / WEEKS * kept
    for day in boxes:
        cost[day] = cost.get(day, 0.0) + k.box_margin(b, t)
    untimed = dict(cost)
    back = [s.site_to + timedelta(days=i + 1) for i in range((k.year_end(s.site_to) - s.site_to).days)]
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    name, price = SHARE_ACCOUNT[k.WALMART], wholesale_price(k.WALMART, sku, s.keyed)
    line = a_year(k.WALMART, name) / g10("POS")[name][t]                      # each order covers one center for one turn
    took = s.order_times * line / price * (price - k.wrong_cost(sku)) if took is None else took
    end = k.year_end(s.deducted)
    days = [end - timedelta(days=i) for i in range((end - date(end.year, 1, 1)).days + 1)]
    for d in days:
        cost[d] = cost.get(d, 0.0) - took / len(days) + (took if d == s.deducted else 0.0)
    return {"cost": cost, "untimed": untimed, "landing": {**cost, **{d: cost[d] - margin / len(back) for d in back}},
            "deduction": {**untimed, s.deducted: untimed.get(s.deducted, 0.0) + took}}


def jobs(parts) -> list[tuple]:
    earlier, cost = tuple(c for _, c in EARLIER), parts["cost"]
    beside = (("the deduction's timing left out", parts["untimed"]), ("the site's orders landing later", parts["landing"]), ("the deduction on top of the pool", parts["deduction"]))
    return [(f"{NAME}, alone  DECIDES", (), cost), (f"section 1a's {len(earlier)} costs before it", earlier, {}), (f"+ {NAME}  DECIDES", earlier, cost),
            *((f"beside it, alone: {what}", (), dated) for what, dated in beside), *((f"beside it, after 1a's: {what}", earlier, dated) for what, dated in beside)]


def verdict(rows) -> str:
    """`rows`: the signed row, then jobs()'s."""
    signed, alone, before, after = (str(r[1]) for r in rows[:4])
    moved = [name for name, was, now in (("alone", signed, alone), ("after section 1a's costs", before, after)) if was != now]
    return f"the first hold moves {' and '.join(moved)}: it is the owner's" if moved else "the first hold does not move in either run"


def said(parts) -> str:
    total = {n: round(sum(d.values()) / HUNDRED) * HUNDRED for n, d in parts.items()}
    return (f"{NAME}, expected, to the nearest $100, seed 0's item's: ${total['cost']:,} counted whole on its days from {min(parts['untimed'])}; the deduction, "
            f"${total['deduction'] - total['untimed']:,}, all on its day and taken off the rest of its year, which adds nothing to the year. The boxes never sent are in it, each on its day")


def main(took: float | None = None) -> None:
    import seed_config
    if seed_config.RUN_SEED != 0:
        raise SystemExit("the cost is run seed 0's item's: run it at seed 0")
    if took is not None:
        from keystroke_truth import refuse_elsewhere
        refuse_elsewhere()
    basis(promo_cash.SPEC)
    import realism_bundle
    promo_cash.setup()
    b = realism_bundle.load()
    boxes = unsent(b)
    if not boxes:
        raise SystemExit("no box stops at run seed 0, where the sizing counted some: nothing is run")
    parts = expected(b, boxes, took)
    print(f"spec commit {BASIS}, the deduction {'expected at the rates' if took is None else 'as built'}\n{said(parts)}\n\n{'after adding':86}{'first hold':14}{'note, $M':24}EBITDA, $M")
    line = lambda row: print(f"{row[0]:86}{str(row[1]):14}{row[2]:24}{row[3]}", flush=True)  # noqa: E731
    with ProcessPoolExecutor(4, max_tasks_per_child=1) as pool:                  # a job changes the ledger's inputs, so none shares a process
        rows = [pool.submit(case, ("signed rows", (), {})).result()]
        line(rows[0])
        if not is_signed(rows[0]):
            raise SystemExit("the signed line does not come back: nothing after it is run")
        for row in pool.map(case, jobs(parts)):
            rows.append(row)
            line(row)
    print(f"\n{verdict(rows)}")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    main(float(sys.argv[2]) if len(sys.argv) > 2 else None)
