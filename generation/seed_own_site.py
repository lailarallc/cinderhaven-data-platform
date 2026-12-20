"""The own site's window (plan U10; G4): its orders, their lines and the subscriptions they ship on.

Counts by month and type are group 8's. The year's dollars, jars and sizes are group 9's: whole units of every size at its
own MSRP, dealt into baskets, then the codes and the few unit moves that land `subtotal` on A8.01's own-site dollars to
the cent (rulings 20261219-2240, -2241, -2242 and -2330). Customers live where A8.20 puts them, and a retailer's first doors
inside the window lift new customers in its states (A8.17; ruling 20261219-2350). seed_dtc.py reads the doors and writes the rows.
"""
from __future__ import annotations

import csv
import hashlib
from bisect import bisect_left
from calendar import monthrange
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from fractions import Fraction
from itertools import combinations
from pathlib import Path

from seed_config import ALL_SKUS, DTC_SHOPS, WINDOW_START, init_rng
from seed_ladder import CENTS, cents

OWN_SITE_SEED = 982
CODE_SEED = 981                          # who uses a code: its own stream, blind to the baskets
STATE_SEED = 987                         # where each customer lives
CENSUS = Path(__file__).resolve().parent / "reference" / "census_state_population_2024.csv"
HALO = 1.3                               # A8.20: the multiplier in states with authorized doors
LIFT = 0.12                              # A8.17: new customers in a new retailer's states
LIFT_SPAN = timedelta(weeks=8)           # A8.17
KINDS = ("one_time", "subscription")
MONTHS = range(1, 13)
YEAR = len(MONTHS)
MID_YEAR = (YEAR - 1) / 2                # between June and July, counting January as 0
HALF = CENTS // 2
FLIPS = range(4)                         # sizes whose rounding may turn to bring the list dollars nearest their target
# Two boxes' units of one size: the second pair pays a cent more than the first.
ROUNDS_LOW, ROUNDS_HIGH = (2, 3), (1, 4) # mirror-exempt: line quantities, a fact of rounding at 15% off
LAST_DAY = 28                            # a box's day of the month: every month has it
OPEN_FROM, OPEN_TO, LAST_MINUTE = 6, 23, 59      # the hours and minutes orders come in
FIRST_NUMBER = 1001                      # mirror-exempt: an order number, as the pipeline always began
GIFT_AOV = 60                            # A8.02: a gift set's realized dollars
FREE_SHIPPING = 5000                     # A3.18: the free-shipping threshold, cents
WELCOME = ("WELCOME15", 15)              # A8.16: first orders' code, percent off
WIN_BACK = ("COMEBACK10", 10)            # A8.16: repeat orders' code, percent off
WIN_BACK_USE = 0.08                      # A8.16: repeat one-time orders that use it
SUBSCRIBE_OFF = 15                       # A8.16: Subscribe & Save, percent off
CHURN = (0.18, 0.12, 0.09, 0.05)         # A8.06: cancelled in cycle 1, 2, 3, then every later cycle
INTERVAL_DAYS = 30
OLDEST_CYCLE = 36                        # the longest a subscription has run when the window opens
# Units of one size that go into a basket together; units in a subscriber's box, before the year's units close it.
CHUNKS = ((1, 2, 3), (50, 35, 15))       # mirror-exempt: one, two or three of a size
BOXES = ((3, 4, 5, 6), (25, 45, 25, 5))  # mirror-exempt: three to six units in a box
HELD = 2                                 # units of its own size in a subscriber's box; the rest of the box varies
BASKET_SPREAD = 0.45
TAX = (0.04, 0.10)                       # sales tax over the states
SUBSCRIPTION_COLUMNS = ["subscription_id", "email", "sku", "interval_days", "started_date", "status"]


def address(number: int, shop: str | None = None) -> str:
    """The customer's one address (ruling 20261219-2240): a hash of the customer number, at a reserved domain."""
    return f"{hashlib.sha256(f'CUST-{number:07d}'.encode()).hexdigest()[:12]}@{shop or 'mail'}.example"


def spread(total: int, weights: list[float]) -> list[int]:
    """`total` in whole parts on `weights`, the largest remainders rounded up."""
    exact = [total * w / sum(weights) for w in weights]
    out = [int(x) for x in exact]
    for i in sorted(range(len(out)), key=lambda i: (out[i] - exact[i], i))[:total - sum(out)]:
        out[i] += 1
    return out


def on_target(want: dict[str, float], price: dict[str, int], target: Fraction) -> dict[str, int]:
    """Each size's units rounded, then up to three of them rounded the other way, so the list dollars come nearest `target`
    cents. No size ends a whole unit from what it wants."""
    units = {s: round(w) for s, w in want.items()}
    flip = {s: (1 if want[s] > units[s] else -1) for s in want}
    off = target - sum(units[s] * price[s] for s in units)
    best = min((c for n in FLIPS for c in combinations(sorted(want), n)),
               key=lambda c: (abs(off - sum(flip[s] * price[s] for s in c)), len(c), c))
    for s in best:
        units[s] += flip[s]
    return units


def year_units(b, t: int, orders: dict[str, int]) -> dict[str, dict[str, int]]:
    """{kind: {sku: units}}: the fixture's dollar shares at each size's MSRP, on A8.02's jars an order."""
    g9 = lambda n: b.constant("group9_ledger", n)  # noqa: E731
    price = {p["sku"]: cents(p["msrp"]) for p in ALL_SKUS}
    sauce = next(cents(p["msrp"]) for p in ALL_SKUS if (p["kind"], p["size_index"]) == ("sauce", 0))
    share = defaultdict(float)
    for key, w in g9("REAL_UNITS")["amazon_slots"].items():
        year, slot = key.split("|")
        if int(year) == t:
            made = slot.removeprefix("launch_")
            to = [p["sku"] for p in ALL_SKUS if p["mode"] == made] if made != slot else [ALL_SKUS[int(slot)]["sku"]]
            for s in to:
                share[s] += w / len(to)
    jar = {"one_time": g9("JAR_ONE_TIME"), "subscription": g9("JAR_SS")}
    listed = {k: orders[k] * Fraction(str(g9("AOV")[k])) / Fraction(str(jar[k])) * sauce for k in KINDS}
    total = sum(listed.values())
    both = on_target({s: w * float(total) / price[s] for s, w in share.items()}, price, total)
    part = float(listed["subscription"] / total)
    sub = on_target({s: u * part for s, u in both.items()}, price, listed["subscription"])
    return {"subscription": sub, "one_time": {s: both[s] - sub[s] for s in both}}


def deal(rng, units: dict[str, int], sizes: list[int]) -> list[Counter]:
    """`units` dealt into baskets of `sizes` units, a few of one size at a time."""
    bag = []
    for s in sorted(units):
        left = units[s]
        while left:
            n = min(left, rng.choices(*CHUNKS)[0])
            bag.append((s, n))
            left -= n
    rng.shuffle(bag)
    out = []
    for size in sizes:
        basket = Counter()
        while size:
            s, n = bag.pop()
            take = min(n, size)
            basket[s] += take
            size -= take
            if n > take:
                bag.append((s, n - take))
        out.append(basket)
    if bag:
        raise ValueError(f"{len(bag)} lots of units fit no basket")
    return out


def resize(rng, sizes: list[int], total: int, least: int) -> list[int]:
    """Move random baskets by a unit until they hold `total`; none goes under `least`."""
    sizes, step = list(sizes), 1 if sum(sizes) < total else -1
    for _ in range(abs(total - sum(sizes))):
        i = rng.randrange(len(sizes))
        while sizes[i] + step < least:
            i = rng.randrange(len(sizes))
        sizes[i] += step
    return sizes


def paid(q: int, price: int, off: int) -> int:
    """A line's cents after `off` percent, rounded on the line as the checkout rounds it."""
    return (q * price * (CENTS - off) + HALF) // CENTS


def listed(basket, price) -> int:
    return sum(q * price[s] for s, q in basket.items())


def net(basket, price, off) -> int:
    return sum(paid(q, price[s], off) for s, q in basket.items())


def close_boxes(rng, boxes: list[Counter], price: dict[str, int], target: int) -> None:
    """Move single units of one size between two boxes, each move a cent of rounding, until the boxes pay `target`."""
    short = target - sum(net(x, price, SUBSCRIBE_OFF) for x in boxes)
    up, want = short > 0, ROUNDS_LOW if short > 0 else ROUNDS_HIGH
    at = defaultdict(list)
    for i, box in enumerate(boxes):
        for s, q in box.items():
            if q in want:
                at[s, q].append(i)
    for s, q in sorted(at):
        rng.shuffle(at[s, q])
    sizes = sorted({s for s, _ in at})
    while short:
        sizes = [s for s in sizes if at[s, want[0]] and at[s, want[1]]]
        if not sizes:
            raise ValueError(f"subscription boxes end {short} cents off")
        s = rng.choice(sizes)
        low, high = at[s, want[0]].pop(), at[s, want[1]].pop()
        before = sum(paid(boxes[i][s], price[s], SUBSCRIBE_OFF) for i in (low, high))
        step = -1 if up else 1
        boxes[low][s] += step
        boxes[high][s] -= step
        short -= sum(paid(boxes[i][s], price[s], SUBSCRIBE_OFF) for i in (low, high)) - before


def codes(rng, baskets, first: set[int], price, target: int) -> dict[int, tuple[str, int]]:
    """{basket: (code, cents off)}. Win-back at A8.16's use; the welcome code on as many first orders as A8.02's dollars leave
    room for. Who uses one is drawn blind to the basket, and the cents left over go a cent at a time onto orders whose
    discount stays within a cent of its rate."""
    whole = [listed(x, price) for x in baskets]
    cut = lambda i, pct: (whole[i] * pct + HALF) // CENTS  # noqa: E731
    repeat = [i for i in range(len(baskets)) if i not in first]
    out = {i: (WIN_BACK, cut(i, WIN_BACK[1])) for i in rng.sample(repeat, round(WIN_BACK_USE * len(repeat)))}
    room = sum(whole) - target - sum(c for _, c in out.values())
    for i in rng.sample(sorted(first), len(first)):
        c = cut(i, WELCOME[1])
        if room < c - room:                       # the next order's discount would miss by more than stopping here
            break
        out[i] = (WELCOME, c)
        room -= c
    step = 1 if room > 0 else -1
    for i in rng.sample(sorted(out), len(out)):
        if not room:
            break
        code, c = out[i]
        if abs((c + step) * CENTS - whole[i] * code[1]) <= CENTS:
            out[i] = (code, c + step)
            room -= step
    if room:
        raise ValueError(f"the year's codes end {room} cents off")
    return {i: (code[0], c) for i, (code, c) in out.items()}


def state_shares(doors) -> dict[str, float]:
    """A8.20: the Census count, times the halo where the brand has doors. Shares of the whole."""
    open_in = {s for _r, s, _d in doors}
    rows = csv.DictReader(x for x in CENSUS.read_text(encoding="utf-8").splitlines() if not x.startswith("#"))
    weight = {r["state"]: int(r["population"]) * (HALO if r["state"] in open_in else 1) for r in rows}
    return {s: w / sum(weight.values()) for s, w in weight.items()}


def events(doors) -> list[tuple[date, set[str]]]:
    """(first day, states) for each retailer whose first doors open inside the window: the states where it has a door open
    within the lift's span. `doors` is (retailer or None, state, first day)."""
    by = defaultdict(list)
    for r, s, d in doors:
        if r:
            by[r].append((d, s))
    out = []
    for _r, rows in sorted(by.items()):
        first = min(d for d, _s in rows)
        if first > WINDOW_START + LIFT_SPAN:
            out.append((first, {s for d, s in rows if d < first + LIFT_SPAN}))
    return out


def newcomers(rng, days: list[date], count: int, share: dict[str, float], lifts) -> dict[int, str | None]:
    """{order: None, or which side of an event's states its customer lives on}: `count` first orders among the year's one-time
    orders. The year's count stays; inside an event's weeks its states send LIFT more than the year's own rate."""
    groups, rest = [], set(range(len(days)))
    for k, (first, states) in enumerate(lifts):
        mine = [i for i in sorted(rest) if first <= days[i] < first + LIFT_SPAN]
        rest -= set(mine)
        groups.append((k, mine, sum(share[s] for s in states)))
    rate = count / (len(rest) + sum(len(m) * (1 + LIFT * part) for _k, m, part in groups))
    out = {}
    for k, mine, part in groups:
        near, far = round(rate * len(mine) * part * (1 + LIFT)), round(rate * len(mine) * (1 - part))
        picked = rng.sample(mine, near + far)
        out.update({i: (k, n < near) for n, i in enumerate(picked)})
    out.update(dict.fromkeys(rng.sample(sorted(rest), count - len(out))))
    return out


def active_by_month(b) -> list[int]:
    """A8.06's active base, one order a month each: the year's level at mid-year, on a straight line between."""
    level = [b.constant("group8_dtc", "active_subscribers")(t) for t in range(len(b.constant("group8_dtc", "YEARS")))]
    out = []
    for m in range(len(level) * YEAR):
        x = (m - MID_YEAR) / YEAR
        i = min(max(int(x), 0), len(level[:-1]) - 1)
        out.append(round(level[i] + (level[i + 1] - level[i]) * (x - i)))
    return out


def subscriptions(b, rng, weights: dict[str, float]) -> list[dict]:
    """Each subscription: its size, box, day, first month (negative before the window) and the month it ends, if it does."""
    skus, chance = sorted(weights), [weights[s] for s in sorted(weights)]
    lasts = [1.0]                                             # still running at cycle 1, 2, 3 ...
    while len(lasts) < OLDEST_CYCLE:
        lasts.append(lasts[-1] * (1 - CHURN[min(len(lasts), len(CHURN)) - 1]))
    new = lambda first: dict(sku=rng.choices(skus, chance)[0], box=rng.choices(*BOXES)[0],  # noqa: E731
                             day=rng.randint(1, LAST_DAY), first=first, end=None)
    base = active_by_month(b)
    running = [new(-age) for age in rng.choices(range(1, OLDEST_CYCLE + 1), lasts, k=base[0])]
    out = list(running)
    for m, level in enumerate(base):
        if m:
            stay = []
            for s in running:
                if rng.random() < CHURN[min(m - s["first"], len(CHURN)) - 1]:
                    s["end"] = m
                else:
                    stay.append(s)
            running = stay
            joined = [new(m) for _ in range(level - len(running))]
            running += joined
            out += joined
    return out


def shipped(rng, subs: list[dict], m: int, count: int) -> list[tuple[dict, int]]:
    """(subscription, day) for the month's `count` orders: a new subscription ships at once, the rest share what is left,
    and a gifting month ships some twice or more."""
    live = [s for s in subs if s["first"] <= m and (s["end"] is None or m < s["end"])]
    new = [s for s in live if s["first"] == m]
    each, extra = divmod(count, len(live))
    if each:
        ships = live * each + rng.sample(live, extra)
    else:
        old = [s for s in live if s["first"] != m]
        ships = new + rng.sample(old, count - len(new))
    seen, out = Counter(), []
    last = monthrange(WINDOW_START.year + m // YEAR, m % YEAR + 1)[1]
    for s in ships:
        out.append((s, s["day"] if not seen[id(s)] else rng.randint(s["day"] if s["first"] == m else 1, last)))
        seen[id(s)] += 1
    return out


def one_time_year(b, rng, t: int, months: list[int], units: dict[str, int]) -> list[Counter]:
    """The year's one-time baskets, in `months` order. A gift month's basket averages A8.02's gift set."""
    aov = b.constant("group9_ledger", "AOV")["one_time"]
    gifting = b.constant("group8_dtc", "PEAK_MONTHS")                        # A8.17
    gift = sum(m in gifting for m in months) / len(months)
    plain = (aov - gift * GIFT_AOV) / (1 - gift)
    raw = [(GIFT_AOV if m in gifting else plain) * rng.lognormvariate(0, BASKET_SPREAD) for m in months]
    scale = sum(units.values()) / sum(raw)
    return deal(rng, units, resize(rng, [max(1, round(x * scale)) for x in raw], sum(units.values()), 1))


def plan(b, doors) -> dict:
    """orders: dicts in time order, with their lines; subscriptions: rows for raw.shopify_subscriptions. `doors`: (retailer or
    None, state, first authorized day)."""
    share, lifts = state_shares(doors), events(doors)
    rng, code_rng = init_rng(OWN_SITE_SEED), init_rng(CODE_SEED)
    g8, g9 = (lambda n: b.constant("group8_dtc", n)), (lambda n: b.constant("group9_ledger", n))
    price = {p["sku"]: cents(p["msrp"]) for p in ALL_SKUS}
    charge, years = cents(g8("SHIP_CHARGE")), g8("YEARS")
    by_month = b.series("monthly_orders")
    made, units = [], []
    for t, y in enumerate(years):
        n = {k: round(g8("orders")(t)[k]) for k in KINDS}
        units.append((n, year_units(b, t, n)))
    subs = subscriptions(b, rng, {s: float(sum(u["subscription"][s] for _, u in units)) for s in price})

    for t, y in enumerate(years):
        n, u = units[t]
        site = Fraction(str(g9("own_site_dollars")(t))) * CENTS
        part = Fraction(str(g9("SS_SHARE")[t]))
        dollars = {"subscription": round(site * part), "one_time": round(site * (1 - part))}
        counts = {k: spread(n[k], [by_month[k][f"{y}-{m:02d}"] for m in MONTHS]) for k in KINDS}

        months = [m for m in MONTHS for _ in range(counts["one_time"][m - 1])]
        baskets = one_time_year(b, rng, t, months, u["one_time"])
        days = [date(y, m, rng.randint(1, monthrange(y, m)[1])) for m in months]
        first = newcomers(rng, days, round(g8("new_customers")(t)), share, lifts)
        code = codes(code_rng, baskets, set(first), price, dollars["one_time"])
        for i, (day, basket) in enumerate(zip(days, baskets)):
            name, off = code.get(i, (None, 0))
            made.append(dict(day=day, basket=basket, code=name, first=i in first, side=first.get(i),
                             sub=None, net=listed(basket, price) - off))

        ships = [(s, date(y, m, d)) for m in MONTHS for s, d in shipped(rng, subs, t * YEAR + m - 1, counts["subscription"][m - 1])]
        held = Counter()
        for s, _ in ships:
            held[s["sku"]] += HELD
        rest = {s: q - held[s] for s, q in u["subscription"].items()}
        if min(rest.values()) < 0:
            raise ValueError(f"{y}: subscribers hold more of a size than the year sells")
        add = resize(rng, [s["box"] - HELD for s, _ in ships], sum(rest.values()), 0)
        boxes = deal(rng, rest, add)
        for (s, _), box in zip(ships, boxes):
            box[s["sku"]] += HELD
        close_boxes(rng, boxes, price, dollars["subscription"])
        made += [dict(day=d, basket=box, code=None, first=False, sub=s, net=net(box, price, SUBSCRIBE_OFF))
                 for (s, d), box in zip(ships, boxes)]

    for o in made:
        o["at"] = datetime(o["day"].year, o["day"].month, o["day"].day, rng.randint(OPEN_FROM, OPEN_TO), rng.randint(0, LAST_MINUTE))
    made.sort(key=lambda o: o["at"])
    customers(b, rng, made, subs, share, lifts)
    started = []
    for num, s in enumerate(sorted(subs, key=lambda s: (s["started"], s["customer"])), 1):
        s["id"] = f"SUB-{num:06d}"
        started.append((s["id"], address(s["customer"], s["shop"]), s["sku"], INTERVAL_DAYS, str(s["started"]),
                        "active" if s["end"] is None else "cancelled"))
    orders = []
    for num, o in enumerate(made, FIRST_NUMBER):
        ship = 0 if o["sub"] or o["net"] >= FREE_SHIPPING else charge
        tax = round(o["net"] * rng.uniform(*TAX))
        orders.append(dict(order_id=f"SO-{num:07d}", number=num, at=o["at"], email=address(o["customer"], o["shop"]), state=o["state"],
                           subtotal=o["net"], shipping=ship, tax=tax, total=o["net"] + ship + tax, code=o["code"],
                           discount=listed(o["basket"], price) - o["net"], first=o["first"],
                           subscription=o["sub"]["id"] if o["sub"] else None,
                           lines=[(s, q, price[s]) for s, q in sorted(o["basket"].items()) if q]))
    return {"orders": orders, "subscriptions": started}


def customers(b, rng, made: list[dict], subs: list[dict], share, lifts) -> None:
    """Number everyone. A first order makes a customer; a repeat comes from anyone already here, the people who bought before
    the window (one year of them, at year 1's count) included. A subscriber is a customer with no other box running."""
    before = round(b.constant("group8_dtc", "new_customers")(0))
    known = list(range(1, before + 1))
    state_rng, every = init_rng(STATE_SEED), list(share)
    home = dict(zip(known, state_rng.choices(every, list(share.values()), k=before)))
    shops = dict(zip(rng.sample(known, len(DTC_SHOPS)), DTC_SHOPS))
    joined = [WINDOW_START - timedelta(days=1)] * before                    # known[i]'s first day, in order
    for o in made:
        if o["sub"]:
            continue
        if o["first"]:
            known.append(len(known) + 1)
            joined.append(o["day"])
            o["customer"] = known[-1]
            pool = every if o["side"] is None else [s for s in every if (s in lifts[o["side"][0]][1]) == o["side"][1]]
            home[known[-1]] = state_rng.choices(pool, [share[s] for s in pool])[0]
        else:
            o["customer"] = rng.choice(known)
    busy = {}                                                               # customer -> the month their box ends
    for s in sorted(subs, key=lambda s: (s["first"], s["day"])):
        y, m = divmod(WINDOW_START.year * YEAR + s["first"], YEAR)
        s["started"] = date(y, m + 1, s["day"])
        upto = before if s["first"] <= 0 else bisect_left(joined, s["started"])
        who = rng.randint(1, upto)
        while busy.get(who, s["first"]) > s["first"]:
            who = rng.randint(1, upto)
        busy[who] = YEAR * OLDEST_CYCLE if s["end"] is None else s["end"]
        s["customer"], s["shop"] = who, shops.get(who)
    for o in made:
        if o["sub"]:
            o["customer"] = o["sub"]["customer"]
        o["shop"], o["state"] = shops.get(o["customer"]), home[o["customer"]]
    if len({address(n) for n in known}) != len(known):
        raise ValueError("two customers share an address")
