"""U11 slice 9: A4.15's over-settlement, if the remittances carried it, on the old payment days and on A9.11's (docs/sizing/pay_days.py). Registry
rates only: no built world, no drawn error. Prints only, a few minutes.

    python docs/sizing/over_settlement.py

One even draw in A4.15's 8-15% an account and order month, on that month's rate-card trade (A11.29), taken as generation/seed_over_settlement.py
takes it: on the account's first payment at least A4.30's 30 days after the month's own. A month not paid inside the window, or with no payment
after it, is never taken: both are counted, with their dollars. A small shop pays order by order, and takes it 30 to 60 days on or never (owner queue
20261224-0705); the rule it had, any later payment, is printed beside it. Before, no excess went on a payment dated the window's last day, where the seeders
then put every payment due later. Retailers and distributors: a twelfth of the year's dollars a month, one PO a week. Small shops: their own order
plan on RUN_SEEDS run seeds, nothing out at the plant; their days did not change. The signed P&L (A9.02) takes the midpoint 45 days late, and its
first year carries the end of 2022, which no built order has."""
import contextlib
import io
import json
import os
import random
import statistics
import subprocess
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "docs" / "sizing")]
import pay_days
import realism_bundle
import seed_config as c
import seed_trade_claims

A415, WORLDS, RUN_SEEDS, YEARS, MONTHS, WEEK = (.08, .15), 400, 12, (2023, 2024, 2025), 12, 7
END = c.WINDOW_END
SOONEST, LATEST = seed_trade_claims.A430_LAG_DAYS
UNPAID, NONE_AFTER, MISSED = "its own payment does not come", "no payment comes after its own", f"none comes {SOONEST} to {LATEST} days on"
WHY = UNPAID, NONE_AFTER, MISSED
b = realism_bundle.load()
g9 = lambda n: b.constant("group9_ledger", n)  # noqa: E731
CARD = [c._trade_card(t) for t in range(3)]


def dollars(account, t):
    return g9("GROSS")[t] * 1e6 * (1 - g9("S_DTC")) * g9("SHARE")[account][t] / 100


def trade(account, t):
    return dollars(account, t) * float(CARD[t].get(account, CARD[t]["Walmart"]))


def settle(rng, months, days, by_order=False):
    """One account's months, [(accrued, the day it is paid or None)], on the days it pays: its line of the tables below."""
    out = {"by year": [0.0] * 4, "months": 0, "late": 0, "late $": 0.0, "longest": 0, **{k: [0, 0.0] for k in WHY}}
    for accrued, paid in months:
        over = accrued * rng.uniform(*A415)
        day = next((d for d in sorted(days) if d >= paid + timedelta(days=SOONEST)), None) if paid else None
        missed = by_order and day and day > paid + timedelta(days=LATEST)
        if day is None or missed:
            why = out[MISSED if missed else NONE_AFTER if paid else UNPAID]
            why[0] += 1
            why[1] += over
            continue
        out["by year"][day.year - YEARS[0]] += over
        out["months"] += 1
        late = day > paid + timedelta(days=LATEST)
        out["late"] += late
        out["late $"] += over * late
        out["longest"] = max(out["longest"], (day - paid).days)
    return out


def total(found):
    return {"by year": [sum(x) for x in zip(*(f["by year"] for f in found))], "longest": max(f["longest"] for f in found),
            **{k: sum(f[k] for f in found) for k in ("months", "late", "late $")},
            **{k: [sum(x) for x in zip(*(f[k] for f in found))] for k in WHY}}


def wholesale(seed, clock):
    """Every retailer and distributor in one made-up window. Both clocks draw the same excess."""
    found = []
    for account in g9("SHARE"):
        if account == "small":
            continue
        rng, months = random.Random(f"{seed}-{account}-days"), []
        for t, year in enumerate(YEARS):
            for m in range(1, MONTHS + 1):
                if trade(account, t):
                    first = date(year, m, 1) + timedelta(days=rng.randrange(WEEK))
                    pos = [(d, 1) for k in range(5) if (d := first + timedelta(days=WEEK * k)).month == m]
                    months.append((trade(account, t) / MONTHS, pay_days.paid(clock, rng, account, year, m, pos, b)))
        days = [d for _, d in months if d and (clock == pay_days.NOW or d < END)]
        found.append(settle(random.Random(f"{seed}-{account}"), months, days))
    return total(found)


def small():
    """This process's run seed: every shop's months, on what its orders come to at the plan. {clock: [its line, and its line had any later payment
    taken it]}."""
    import seed_small_accounts as s
    with contextlib.redirect_stdout(io.StringIO()):
        _, drafts, lives = s.standing_pos(b)
    faire_from = date(YEARS[0], 1, 1) + timedelta(days=g9("FAIRE_TERMS_FROM"))
    owed, own, days = defaultdict(float), defaultdict(list), defaultdict(list)
    for (day, channel, shop, _, _), (_, _, o) in zip(drafts, lives):
        value = sum(ln.current * ln.price for ln in o.lines) / 100
        if o.cancel or not value or o.ship > END:
            continue
        paid = o.ship + timedelta(days=g9("FAIRE_DAYS_BEFORE") if channel != "direct" and o.ship < faire_from else g9("DAYS_TO_PAY")["small"])
        key = shop, day.year, day.month
        owed[key] += value * float(CARD[day.year - YEARS[0]]["small"])
        own[key].append(paid if paid <= END else None)
        if paid <= END:
            days[shop].append(paid)
    shops = defaultdict(list)
    for key, v in owed.items():
        shops[key[0]].append((v, None if None in own[key] else max(own[key])))
    return {clock: [total([settle(random.Random(f"{c.RUN_SEED}-{shop}"), months, [d for d in days[shop] if clock == pay_days.NOW or d < END], by_order)
                           for shop, months in shops.items()]) for by_order in (True, False)] for clock in pay_days.CLOCKS}


def report(clock, runs, shops, any_later):
    mean = lambda of, rs: statistics.fmean(of(r) for r in rs)  # noqa: E731
    row = lambda name, xs, f="12,.0f": print(f"{name:52}" + "".join(f"{x:{f}}" for x in xs))  # noqa: E731
    accounts, small_ = ([mean(lambda r, t=t: r["by year"][t], rs) for t in range(4)] for rs in (runs, shops))
    built = [x + y for x, y in zip(accounts, small_)]
    signed, gross = [x * 1e6 for x in g9("pnl")()["over"]], [g * 1e6 for g in g9("GROSS")]
    card = [sum(trade(a, t) for a in g9("SHARE")) for t in range(3)]
    print(f"\n== payment days: {clock}")
    row("$ over the card, by the year it is taken", (*YEARS, YEARS[-1] + 1), "12")
    row("the signed P&L (A9.02)", signed)
    row("expected in the built world", built)
    row("  less the signed", [x - y for x, y in zip(built, signed)])
    row("  retailers and distributors", accounts)
    row("  small shops", small_)
    row("  small shops, had any later payment taken it", [mean(lambda r, t=t: r["by year"][t], any_later) for t in range(4)])
    row("trade taken over gross, %", [100 * (card[t] + built[t]) / gross[t] for t in range(3)], "12.2f")
    row("trade accrued over gross, %", [100 * card[t] / gross[t] for t in range(3)], "12.2f")
    for name, rs in (("retailers and distributors", runs), ("small shops", shops)):
        print(f"{name}, a world: {mean(lambda r: r['months'], rs):.1f} account-months taken; later than {LATEST} days, {mean(lambda r: r['late'], rs):.1f} of them "
              f"on ${mean(lambda r: r['late $'], rs):,.0f}; the longest lag, days: {mean(lambda r: r['longest'], rs):.0f} in a mean world, {max(r['longest'] for r in rs)} in any")
        for why in WHY:
            print(f"  never taken, {why}: {mean(lambda r: r[why][0], rs):.1f} account-months, ${mean(lambda r: r[why][1], rs):,.0f}")


def main():
    shops = [json.loads(subprocess.run([sys.executable, __file__, "--small"], capture_output=True, text=True, check=True,
                                       env=os.environ | {"CINDERHAVEN_RUN_SEED": str(i)}).stdout.splitlines()[-1]) for i in range(RUN_SEEDS)]
    for clock in pay_days.CLOCKS:
        report(clock, [wholesale(i, clock) for i in range(WORLDS)], *zip(*(s[clock] for s in shops)))


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    if sys.argv[1:] == ["--small"]:
        print(json.dumps(small()))
    else:
        main()
