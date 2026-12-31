"""U11 slice 9: does any promo cost move the first supplier hold? Runs the SPEC's current ledger, changed one input at a time.

    python docs/sizing/promo_cash.py PATH_TO_SPEC_REPO        about a minute; reads the spec's scripts, writes nothing
    python docs/sizing/promo_cash.py PATH_TO_SPEC_REPO goods  the lift's own hold line, six run seeds, about four minutes: goods only, receipts left out
    python docs/sizing/promo_cash.py PATH_TO_SPEC_REPO net    the lift's line, goods and receipts, the same seeds; one seed: net 3

Registry rates only: no database, no built world. $M inside, as the ledger has them."""
import contextlib
import io
import json
import os
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

SPEC = sys.argv[1] if len(sys.argv) > 1 else ""
FLOW = 0.0426             # billback and MCB the calendar makes, of gross: the mean of 12 seeds and three years (promo_response.py)
KEHE = 0.0883             # KeHE's part of wholesale, A5.38's three-year mean, standing in for its part of all trade
#: promo_claims.py: what disputes win back, $000 a year, one claim a wrong event at its own event's cost. Weak evidence is the owner's answer
WON = {"weak": (96, 128, 151), "as built": (111, 145, 172)}
EARLIER = 365.25 / 12 / 2 - 7       # days a claim every two weeks beats a monthly one, on average


SEEDS = 6


class Paid:
    """Money out on many days, in the place of the ledger's one call: (size, day), and the ledger asks the day on each day it runs."""
    __hash__ = None

    def __init__(self, by_day):
        self.by_day, self.today = by_day, 0.0

    def __getitem__(self, i):
        return self if i else self.today

    def __eq__(self, day):
        self.today = -self.by_day.get(day, 0.0)
        return day in self.by_day


def response(seed, mode):
    r = subprocess.run([sys.executable, str(Path(__file__).with_name("promo_response.py")), mode], capture_output=True, text=True, check=True,
                       env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed), "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1"})
    return json.loads(r.stdout.splitlines()[-1])


def goods(seed):
    """{day: $ of goods in that day's orders with the lift less without it}, promo_response.py --goods."""
    return {date.fromisoformat(d): v for d, v in response(seed, "--goods").items()}


def setup():
    sys.path.insert(0, str(Path(SPEC, "scripts") if Path(SPEC, "scripts").is_dir() else Path(SPEC).resolve()))      # the spec repo, or vendor/realism
    with contextlib.redirect_stdout(io.StringIO()):
        import group9_ledger as G
        import group10_floors as F
    return G, F


def run(case):
    G, F = setup()
    kind, value = case
    if kind == "flow":
        G.BILLBACK_MCB = value
    elif kind == "lag":
        G.SETTLE_LAG = value
    elif kind == "oversettle":              # what A4.15 already takes out of A9.02, by year
        return case, " / ".join(f"${x * 1e6:,.0f}" for x in G.pnl()["over"]), None, None
    elif kind == "won":                     # what the claims' sizing wins back, over what the ledger has: A4.08's rate on A4.01 and A4.31
        rate = F.filing_cascade()["current"]
        has = [g * 1000 * (o + F.INVALID_TRADE) * r for g, o, r in zip(F.GROSS, F.OPDED, rate)]
        kind, value = "recovery", tuple(w / h for w, h in zip(WON[value], has))
    if kind == "recovery":
        kept = F.filing_cascade
        by_year = value if isinstance(value, tuple) else (value,) * 3
        F.filing_cascade = lambda sigma=None: {**kept(sigma), "current": [r * v for r, v in zip(kept(sigma)["current"], by_year)]}
    elif kind == "goods":
        return case, str(F.holds(G.daily_ledger(call=Paid({d: v / 1e6 for d, v in value.items()})))[0]), None, None
    elif kind == "lump":
        amount, day = value
        L = G.daily_ledger(call=(-amount, day))
        return case, str(F.holds(L)[0]), None, None
    P = G.pnl()
    hold = F.hold_day()
    when = F.call_date()
    return case, str(hold), f"{F.note(F.call_size(when)):.2f} on {when}", [round(x, 4) for x in P["ebitda"]]


def goods_line():
    """Each seed's goods bought earlier: on the days they were ordered, and as one payment at its highest running total before the hold."""
    signed = date(2024, 11, 28)
    with ThreadPoolExecutor(3) as pool:
        found = list(pool.map(goods, range(SEEDS)))
    jobs, said = [], []
    for seed, days in enumerate(found):
        total, top = 0.0, (0.0, None)
        for d in sorted(d for d in days if d < signed):
            total += days[d]
            top = max(top, (total, d), key=lambda x: x[0])
        out = {d: v for d, v in days.items() if d < signed}
        jobs += [("goods", out), ("lump", (top[0] / 1e6, top[1])), ("lump", (total / 1e6, date(2024, 10, 1)))]
        said.append((seed, total, top))
    with ProcessPoolExecutor(6, max_tasks_per_child=1) as pool:
        holds = [r[1] for r in pool.map(run, jobs)]
    for (seed, total, top), dated, highest, late in zip(said, holds[::3], holds[1::3], holds[2::3]):
        print(f"seed {seed}: ${total:9,.0f} of goods more to {signed}; on the orders' own days, hold {dated}; the highest running total "
              f"${top[0]:,.0f} paid on {top[1]}, hold {highest}; the whole on 2024-10-01, hold {late}", flush=True)


def net_line(seed):
    """The lift's hold line (owner queue 20261223-2245, point 1): what its orders pay for goods less what they bring in, each on its own day."""
    G, F = setup()
    got = response(seed, "--net")
    mine = {"index": G._cost_index(), "tariff": G.TARIFF, "days held": G.DIO, "supplier days": G.DPO, "days to pay": G.DAYS_TO_PAY,
            "A4.01": G.OPDED, "card": [{k: float(v) for k, v in G.trade_rate_card(t).items()} for t in range(3)]}
    if got["terms"] != json.loads(json.dumps(mine)):
        raise SystemExit("the platform's vendored terms are not this spec's")
    first, last = date(2023, 1, 1), date(2025, 12, 31)
    by_day, late = {}, 0.0
    for sign, stream in ((1, got["goods"]), (-1, got["cash"])):
        for d, v in stream.items():
            d = max(date.fromisoformat(d), first)      # paid before the ledger opens: on its first day
            if d > last:
                late += sign * v
            else:
                by_day[d] = by_day.get(d, 0.0) + sign * v
    total, top = 0.0, (0.0, None)
    for d in sorted(by_day):
        total += by_day[d]
        top = max(top, (total, d), key=lambda x: x[0])
    holds = F.holds(G.daily_ledger(call=Paid({d: v / 1e6 for d, v in by_day.items()})))
    print(f"seed {seed}: first hold {holds[0] if holds else None}; largest net shortfall ${top[0]:,.0f} on {top[1]}; net paid by the ledger's end "
          f"${total:,.0f}, after it ${late:,.0f}", flush=True)


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    if sys.argv[2:3] == ["net"]:
        for s in map(int, sys.argv[3:] or range(SEEDS)):
            net_line(s)
        sys.exit()
    if sys.argv[2:] == ["goods"]:
        goods_line()
        sys.exit()
    lag = 45 - EARLIER * KEHE
    jobs = [("signed", None), ("won", "weak"), ("won", "as built"), ("flow", FLOW), ("lag", lag), ("oversettle", None), ("recovery", 1.5), ("recovery", 2.0), ("recovery", 0.0)]
    jobs += [("lump", (k / 1000, d)) for d in (date(2023, 1, 1), date(2024, 1, 1), date(2024, 7, 1), date(2024, 11, 1)) for k in (2, 5, 7, 8, 9, 10, 15, 25)]
    with ProcessPoolExecutor(6, max_tasks_per_child=1) as pool:      # a job changes the ledger's inputs, so none shares a process
        for case, hold, note, eb in pool.map(run, jobs):
            print(f"{case[0]:9} {str(case[1]) if case[0] != 'lump' else f'${case[1][0] * 1000:.0f}K paid {case[1][1]}':28} hold {hold}"
                  + (f"  note ${note}  EBITDA {eb}" if note else ""), flush=True)
