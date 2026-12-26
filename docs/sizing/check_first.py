"""Does checking first beat disputing more? One clerk's hours replayed on built worlds, two ways (owner queue 20261224-2000; the registration in
DECISIONS, "The check-first test, registered before it runs").

- Dispute more: the largest open deduction first, 1.5 hours each, and it is filed.
- Check first: the same order, but the clerk reads the order, the ship notice and the delivery receipt first. If they show the deduction is owed, it
  stops there. The time to check comes out of the same hours.

Everything about a dispute but its filing day is the seeder's own: seed_disputes.plan is given this clerk in place of file_queue, and nothing in it is
edited. Every figure here comes from truth, because who was wrong sets every outcome. So the test runs in the private spec repository alone, once:

    python docs/sizing/check_first.py run --lanes FOLDER      seeds 0 to 29, held to the public close run's hashes (that repository's check-first.yml)
    python docs/sizing/check_first.py rehearse                two worlds nobody closes on. Prints pass, or where it failed, and no result

The registry has no time for a check. The 15, 30 and 60 minutes are assumed by the request, no source.
"""
from __future__ import annotations

import argparse
import heapq
import json
import math
import os
import pickle
import sys
from collections.abc import Callable, Iterable
from contextlib import contextmanager
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path
from statistics import mean, stdev

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]
import realism_bundle  # noqa: E402
import seed_case_pack  # noqa: E402
import seed_disputes as sd  # noqa: E402
import seed_trade_claims  # noqa: E402

PRIVATE_REPO = "lailarallc/cinderhaven-data-realism"
SEEDS = range(30)
REHEARSAL = (3090, 3091)                 # world seeds, on the seed table (docs/sizing/promo_slice9_plan.md). No figure of theirs is printed
YEARS = (2023, 2024, 2025)

#: Fixed before the run (DECISIONS). None of these moves after it.
CHECK_MINUTES = (15, 30, 60)             # assumed by the request, no source
LEVELS = (1, 1.25, 1.5, 2)               # times today's hours
MAIN_LEVEL, MAIN_MINUTES = 1.5, 30       # the main reading
WINS = 24                                # of the 30 worlds
T_95 = 2.045230                          # Student's t, 29 degrees of freedom, two-sided 95%
BREAK_EVEN = range(0, 91, 5)             # minutes
DESK_LIMITS = {**{f"disputes filed, {y}": 0.02 for y in YEARS}, "dollars disputed": 0.05, "dollars recovered": 0.10}      # check B, two-sided

DISPUTE, CHECK, PERFECT = "dispute more", "check first", "a perfect check"
MAIN, RIVAL = (CHECK, MAIN_LEVEL, MAIN_MINUTES), (DISPUTE, MAIN_LEVEL, 0)
CEILING = (PERFECT, MAIN_LEVEL, MAIN_MINUTES)
CASES = list(dict.fromkeys([(DISPUTE, x, 0) for x in LEVELS] + [(CHECK, x, m) for x in LEVELS for m in CHECK_MINUTES] + [CEILING]
                           + [(CHECK, MAIN_LEVEL, m) for m in BREAK_EVEN]))

SENTENCE = (
    "On Cinderhaven's data, with the order, the ship notice and the delivery receipt, the result is: {word}. Three limits. First, in this data a "
    "deduction that is owed with no event behind it and a deduction the partner took by mistake look the same on paper, because the data was built that "
    "way. A check of these papers cannot tell them apart and files both. Second, the papers can show at most about a fifth of the deducted dollars as "
    "owed, and a 30-minute check has to stop more than a third of what it opens to pay for itself. Arithmetic on the registered rates pointed to "
    "\"fails\" before the run. Third, it is not evidence about a real company's desk, where a clerk also holds the contract, the price list and the "
    "promotion agreement. The result takes the claim out of the post. It does not support the opposite claim.")
TITLES = "If the word is \"fails\" or \"not settled\", or there is no word because the queue could not be replayed, locked titles 9 and 10 go back to the owner."
HOLDS = "The word is \"holds\", against the arithmetic: it goes back to the reviewer before it goes anywhere."
BESIDE = (
    "Hours: A9.06's disputes a year at A4.12's 1.5 hours, by A4.11's months. The request names A4.06, which is the filing rate that comes out of them.",
    "The time to check, 15, 30 or 60 minutes: assumed by the request, no source.",
    "The pricing rule compares the two prices on the order's own line. The invoice is not a fourth paper.",
    "A retailer paying off last year's price list reads as owed: only the price list would show it.",
    "A smaller deduction is taken to win as often as a larger one on the same evidence: A4.07 gives no odds by size.",
)
CLAIMS_NOTE = "The trade claims' switch is on: the right claims are left out of both plans' pile, as the seeder leaves them out."
DISASTER_NOTE = (
    "Disaster 1 is on. Its one deduction is in both plans' pile and ready on the script's day. The papers show it as owed, and it is, so check first stops it "
    "and dispute more files it. It is the same scripted row in every world that has it, so on that one row those worlds are not fully independent.")
NOT_REPLAYED = "THE QUEUE COULD NOT BE REPLAYED. No plan was computed and there is no word."

# ── The papers ──────────────────────────────────────────────────────

#: deduction type -> the paper that shows it is owed. A type that is not here is covered by none of the three, and is filed.
SHOWN_BY = {"short_ship": "short", "receiving_miscount": "short", "overage": "over", "pricing_error": "price", "late_otif": "late",
            "label_pallet_asn": "notice", "damaged_unsaleables": "damage"}
_LINES = """
        select o.order_id, bool_or(coalesce(sl.units_shipped, 0) < ol.units_ordered) as short, bool_or(sl.units_shipped > ol.units_ordered) as over{more}
        from raw.{channel}_orders o
        join raw.{channel}_shipments s using (order_id)
        join raw.{channel}_order_lines ol on ol.order_id = o.order_id and not ol.is_cancelled
        left join raw.{channel}_shipment_lines sl on sl.shipment_id = s.shipment_id and sl.sku = ol.sku
        group by 1"""
#: Read as the role the database refuses truth to. No dispute, no evidence, no outcome: the evidence tier follows from who was wrong.
PAPERS = {
    "retailer": f"""
        select d.deduction_id, d.deduction_type as type, l.short, l.over, l.price, s.ship_date > o.requested_ship_date as late,
               not s.asn_sent or s.asn_sent_late as notice, coalesce(r.damage, false) as damage
        from raw.retailer_deductions d
        join raw.retailer_orders o using (order_id)
        join raw.retailer_shipments s using (order_id)
        join ({_LINES.format(channel="retailer", more=", bool_or(ol.po_unit_price < ol.unit_price) as price")}) l using (order_id)
        left join (select shipment_id, bool_or(discrepancy_reason = 'carrier_damage') as damage from raw.retailer_receipt_lines group by 1) r
          on r.shipment_id = s.shipment_id
        where d.deduction_type <> 'slotting'""",
    # a distributor sends no receipt, gets no ship notice, and its order carries no second price
    "distributor": f"""
        select d.deduction_id, d.deduction_type as type, l.short, l.over, s.ship_date > o.requested_ship_date as late
        from raw.distributor_deductions d
        join raw.distributor_orders o using (order_id)
        join raw.distributor_shipments s using (order_id)
        join ({_LINES.format(channel="distributor", more="")}) l using (order_id)
        where d.deduction_type <> 'slotting'""",
}


def owed(paper: dict) -> bool:
    """Whether the three papers show the deduction is owed. A paper that is not there shows nothing."""
    return bool(paper.get(SHOWN_BY.get(paper["type"])))


def by_papers(world: dict) -> Callable[[str], bool]:
    """The clerk's check: a deduction's id in, stop or not out. It is handed the papers and nothing else of the world."""
    papers = world["papers"]
    return lambda i: owed(papers[i])


def by_the_answer(world: dict) -> Callable[[str], bool]:
    """The perfect check, a ceiling only: it reads who was wrong."""
    valid = {d["id"]: not d["invalid"] for d in rows_of(world)}
    return valid.__getitem__


# ── The clerk ───────────────────────────────────────────────────────

def hours_by_day(capacity: dict[tuple[int, int], int], level: float, each: Fraction) -> dict[date, Fraction]:
    """A month's disputes in hours, times `level`, even over its weekdays. Fractions, so a day's end falls where it should."""
    out = {}
    for (year, month), disputes in capacity.items():
        first = date(year, month, 1)
        days = [d for n in range(31) if (d := first + timedelta(days=n)).month == month and d.weekday() < 5]
        out.update({d: disputes * each * Fraction(level) / len(days) for d in days})
    return out


def too_old(day: date, today: date) -> bool:
    """Not started by the end of March after its year: dropped, in that year and in any after it."""
    return day.year < today.year - 1 or day.year < today.year and today.month > sd.FILING_BACKLOG_CLEARS


def work(pile: Iterable[tuple], hours: dict[date, Fraction], each: Fraction, minutes: int = 0, stop: Callable[[str], bool] | None = None) -> dict:
    """The days of one clerk. `pile` is (id, key, day, dollars, ready) and no more: nothing here says who was wrong. `stop` is the check, or None to
    file without one. A deduction not started by the end of March after its year is dropped, as in the seeder. A late one is still filed."""
    to_come = sorted(pile, key=lambda d: (d[4], d[1]), reverse=True)
    open_, job, filed, checked, idle = [], None, [], {}, Fraction(0)
    for today, left in sorted(hours.items()):
        while to_come and to_come[-1][4] <= today:
            i, key, day, dollars, _ = to_come.pop()
            heapq.heappush(open_, (-dollars, key, day, i))
        while left > 0:
            if job is None:
                while open_ and too_old(open_[0][2], today):
                    heapq.heappop(open_)
                if not open_:
                    idle += left
                    break
                i = heapq.heappop(open_)[3]
                job = [i, "check", Fraction(minutes, 60)] if stop else [i, "file", each]
            i, stage, rest = job
            done = min(left, rest)
            left, job[2] = left - done, rest - done
            if job[2]:
                break                                  # goes on the next weekday
            if stage == "file":
                filed.append((i, today))
                job = None
            else:
                checked[i] = stop(i)
                job = None if checked[i] else [i, "file", each]
    return {"filed": filed, "checked": checked, "hours": sum(hours.values()) - idle}


# ── The seeder's own code, with another clerk ───────────────────────

def rows_of(world: dict) -> list[dict]:
    return [*world["retailer"], *world["distributor"]]


@contextmanager
def _clerk(f):
    seeders, sd.file_queue = sd.file_queue, f
    try:
        yield
    finally:
        sd.file_queue = seeders


def filings(world: dict, clerk: Callable) -> dict[str, tuple]:
    """{deduction id: (filed, tier, outcome, recovered, late, disputed)} from seed_disputes.plan, the filing days being `clerk`'s."""
    with _clerk(clerk):
        tables = sd.plan(world["retailer"], world["distributor"], realism_bundle.load())
    out = {}
    for table in ("raw.retailer_disputes", "raw.distributor_disputes"):
        at = [sd.COLUMNS[table].index(c) for c in ("deduction_id", "filed_date", "evidence_quality", "outcome", "recovered_amount", "filed_late",
                                                   "disputed_amount")]
        out.update({r[at[0]]: tuple(r[i] for i in at[1:]) for r in tables[table]})
    return out


def replay(world: dict, level: float, minutes: int = 0, check: Callable[[dict], Callable] | None = None) -> tuple[dict, dict]:
    """(filings, the clerk's own days) of one plan at `level` times today's hours."""
    days = {}

    def clerk(queue, capacity):
        each = Fraction(str(realism_bundle.load().constant("group9_ledger", "DISPUTE_HOURS")))
        by_id = {d["id"]: d for d in queue}
        if len(by_id) != len(queue):
            raise RuntimeError("two deductions with one id")
        days.update(work([(d["id"], d["key"], d["day"], d["amount"], d["ready"]) for d in queue], hours_by_day(capacity, level, each), each, minutes,
                         check and check(world)))
        return [(by_id[i], day) for i, day in days["filed"]]
    return filings(world, clerk), days


def _cents(row: tuple) -> tuple:
    filed, tier, outcome, recovered, late, disputed = row
    return tier, outcome, None if recovered is None else round(float(recovered) * 100), late, round(float(disputed) * 100)


def same_as_written(world: dict) -> bool:
    """Check A: given the filing days written, the seeder's code gives back every written dispute's evidence, outcome and dollars, to the cent."""
    written = world["written"]
    got = filings(world, lambda queue, _: [(d, written[d["id"]][0]) for d in queue if d["id"] in written])
    return got.keys() == written.keys() and all(_cents(got[i]) == _cents(written[i]) for i in written)


def desk(found: dict[str, tuple]) -> dict[str, float]:
    """The figures check B reads."""
    return {**{f"disputes filed, {y}": sum(r[0].year == y for r in found.values()) for y in YEARS},
            "dollars disputed": sum(float(r[5]) for r in found.values()), "dollars recovered": sum(float(r[3] or 0) for r in found.values())}


def four_rows(world: dict) -> list[list[float]]:
    """The post's rows, on the disputes as written: [disputes, dollars disputed, won, won or part won, dollars recovered]."""
    wrong, out = {d["id"] for d in rows_of(world) if d["invalid"]}, []
    kept = [(i, r) for i, r in world["written"].items() if r[0].year in YEARS]
    for keep in (lambda i, r: True, lambda i, r: i in wrong, lambda i, r: not r[4], lambda i, r: r[1] != "weak"):
        kept = [(i, r) for i, r in kept if keep(i, r)]      # each row is part of the one above it
        out.append([len(kept), sum(float(r[5]) for _, r in kept), sum(r[2] == "won" for _, r in kept), sum(r[2] in ("won", "partial") for _, r in kept),
                    sum(float(r[3] or 0) for _, r in kept)])
    return out


FOUR = ("as filed", "not owed", "not owed, filed inside the window", "of those, strong or moderate evidence")


def before_the_plans(world: dict) -> dict:
    """What says whether the queue can be replayed: checks A and B, one world's part."""
    now, _ = replay(world, 1)
    world["now"] = now                             # plans_of holds its own replay to it
    written = world["written"]
    dollars = {d["id"]: d["amount"] for d in rows_of(world)}
    return {"shown": sum(v for i, v in dollars.items() if owed(world["papers"][i])) / max(sum(dollars.values()), 1), "check_a": same_as_written(world), "written": desk(written), "replayed": desk(now),
            "same": len(now.keys() & written.keys()) / max(len(written), 1), "four": four_rows(world)}


def case(world: dict, plan: str, level: float, minutes: int) -> dict[str, float]:
    found, days = replay(world, level, minutes, {DISPUTE: None, CHECK: by_papers, PERFECT: by_the_answer}[plan])
    wrong = {d["id"]: d["invalid"] for d in rows_of(world)}
    stops = [i for i, stopped in days["checked"].items() if stopped]
    passed = [i for i, stopped in days["checked"].items() if not stopped]
    return {"checked": len(days["checked"]), "filed": len(found), "hours": float(days["hours"]), "recovered": desk(found)["dollars recovered"],
            "stopped": len(stops), "stopped wrongly": sum(wrong[i] for i in stops), "passed": len(passed),
            "passed though owed": sum(not wrong[i] for i in passed)}


# ── Reading it ──────────────────────────────────────────────────────

def desk_gaps(worlds: list[dict]) -> dict[str, float]:
    """Check B: how far the replay's mean of the worlds is from the written one's."""
    return {k: mean(w["replayed"][k] for w in worlds) / mean(w["written"][k] for w in worlds) - 1 for k in DESK_LIMITS}


def spread(diffs: list[float]) -> tuple[float, float, float]:
    """The mean of the paired differences and its 95% range."""
    if len(diffs) != len(SEEDS):
        raise ValueError("the range is Student's t on 30 worlds")
    m, half = mean(diffs), T_95 * stdev(diffs) / math.sqrt(len(diffs))
    return m, m - half, m + half


def the_word(diffs: list[float]) -> str:
    """`diffs`: dollars check first recovered less dollars dispute more did, a world each, at the main reading."""
    _, low, high = spread(diffs)
    if sum(d > 0 for d in diffs) >= WINS and low > 0:
        return "holds"
    return "fails" if sum(d < 0 for d in diffs) >= WINS and high < 0 else "not settled"


def ties(means: list[float]) -> list[float]:
    """The minutes at which the two plans tie, on straight lines between BREAK_EVEN's points."""
    at, out = list(BREAK_EVEN), []
    for (m, a), (n, b) in zip(zip(at, means), zip(at[1:], means[1:])):
        if a == 0:
            out.append(float(m))
        elif a * b < 0:
            out.append(m + (n - m) * a / (a - b))
    return out + [float(at[-1])] * (means[-1] == 0)


def _range(values: Iterable[float], spec: str = ",.0f") -> str:
    v = list(values)
    return f"{mean(v):{spec}} ({min(v):{spec}} to {max(v):{spec}})"


def disaster_beside(plans: list[dict]) -> list[str]:
    """Disaster 1's note, and the main reading with its deduction out of both piles."""
    diffs = [a - b for a, b in (p["apart"] for p in plans)]
    return [DISASTER_NOTE, f"CANNOT CHANGE THE WORD: the main reading with that deduction out of both piles is {mean(diffs):+,.0f} on average, check first ahead in "
                           f"{sum(d > 0 for d in diffs)} worlds."]


def report(firsts: list[dict], plans: list[dict] | None) -> tuple[str | None, str]:
    """(the word, the private table). `plans` is None when check A or B failed."""
    gaps = desk_gaps(firsts)
    say = ["CHECK A, the written disputes from the written filing days: " + ("every one, to the cent" if all(w["check_a"] for w in firsts)
           else f"NOT the same in {sum(not w['check_a'] for w in firsts)} worlds"),
           "", "CHECK B, today's hours, no checking, against the disputes written: mean of the worlds", "| | written | replayed | gap | limit | worst world |",
           "|---|---|---|---|---|---|"]
    for k, limit in DESK_LIMITS.items():
        a, b = ([w[side][k] for w in firsts] for side in ("written", "replayed"))
        worst = max((y / x - 1 if x else math.inf for x, y in zip(a, b)), key=abs)
        say.append(f"| {k} | {mean(a):,.0f} | {mean(b):,.0f} | {gaps[k]:+.1%} | {limit:.0%} | {worst:+.1%} |")
    say.append(f"The same deductions filed: {_range((w['same'] for w in firsts), '.0%')}")
    say.append(f"Of the pile's dollars, the papers show as owed: {_range((w['shown'] for w in firsts), '.1%')}. The sentence says at most about a fifth. "
               "If this is far from it, the result goes to the reviewer before the sentence goes anywhere.")
    if plans is None:
        return None, "\n".join([*say, "", NOT_REPLAYED, "The seeder's clerk ranks a whole month at once. This one sees no day ahead.", TITLES])

    got = lambda c, k: [p[str(c)][k] for p in plans]  # noqa: E731
    versus = lambda c: [a - b for a, b in zip(got(c, "recovered"), got((DISPUTE, c[1], 0), "recovered"))]  # noqa: E731
    say += ["", "THE PLANS: mean of the worlds (lowest to highest)",
            "| plan | hours | check | checked | filed | hours worked | recovered, $ | $ an hour | less dispute more, $ | 95% range | worlds ahead |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for c in CASES:
        if c[0] == CHECK and c[2] not in CHECK_MINUTES:
            continue
        an_hour = [r / h for r, h in zip(got(c, "recovered"), got(c, "hours"))]
        beside = "| | | "
        if c[0] != DISPUTE:
            m, low, high = spread(versus(c))
            beside = f"| {m:+,.0f} | {low:+,.0f} to {high:+,.0f} | {sum(d > 0 for d in versus(c))} "
        say.append(f"| {c[0]}{' (a ceiling only)' if c[0] == PERFECT else ''} | x{c[1]} | {f'{c[2]} min' if c[0] != DISPUTE else ''} | "
                   f"{_range(got(c, 'checked'))} | {_range(got(c, 'filed'))} | {_range(got(c, 'hours'))} | {_range(got(c, 'recovered'))} | "
                   f"{_range(an_hour, ',.2f')} {beside}|")
    say += ["", "HOW OFTEN THE CHECK WAS WRONG, all worlds", "| hours | check | stopped | of them the partner's mistake | filed after a check | of them owed |",
            "|---|---|---|---|---|---|"]
    for c in CASES:
        if c[0] == CHECK and c[2] in CHECK_MINUTES:
            n = {k: sum(got(c, k)) for k in ("stopped", "stopped wrongly", "passed", "passed though owed")}
            say.append(f"| x{c[1]} | {c[2]} min | {n['stopped']:,} | {n['stopped wrongly'] / max(n['stopped'], 1):.1%} | {n['passed']:,} | "
                       f"{n['passed though owed'] / max(n['passed'], 1):.1%} |")
    means = [mean(versus((CHECK, MAIN_LEVEL, m))) for m in BREAK_EVEN]
    tie = ties(means)
    say += ["", f"BREAK-EVEN at x{MAIN_LEVEL} hours: " + (", ".join(f"{t:.0f} minutes" for t in tie) if tie else
            f"none up to {BREAK_EVEN[-1]} minutes; {CHECK if means[0] > 0 else DISPUTE} is ahead at every one"),
            "Mean difference, $, by minutes: " + ", ".join(f"{m}: {d:+,.0f}" for m, d in zip(BREAK_EVEN, means)),
            "", "THE POST'S FOUR ROWS, on the disputes as written, 2023 to 2025: a world's mean, and the shares over all worlds",
            "| | disputes | disputed, $ | won | won or part won | recovered per $ disputed |", "|---|---|---|---|---|---|"]
    for i, name in enumerate(FOUR):
        n, dollars, won, some, back = (sum(w["four"][i][k] for w in firsts) for k in range(5))
        say.append(f"| {name} | {n / len(firsts):,.0f} | {dollars / len(firsts):,.0f} | {won / max(n, 1):.1%} | {some / max(n, 1):.1%} | {back / max(dollars, 1):.3f} |")
    word = the_word(versus(MAIN))
    say += ["", *BESIDE, *([CLAIMS_NOTE] if seed_trade_claims.CLAIMS_ON else []),
            *(disaster_beside(plans) if seed_case_pack.CASE_PACK_ON else []),
            "", f"THE MAIN READING (x{MAIN_LEVEL} hours, a {MAIN_MINUTES}-minute check): {word.upper()}", *([HOLDS] if word == "holds" else []),
            "", "For check-first-result.md, and beside the word wherever it goes:", SENTENCE.format(word=word), TITLES]
    return word, "\n".join(say)


# ── The worlds ──────────────────────────────────────────────────────

#: What is held to the close run's hashes: every raw table the replay reads, and the disputes.
READ = tuple(f"raw.{c}_{t}" for c in ("retailer", "distributor") for t in ("deductions", "orders", "order_lines", "shipments", "shipment_lines", "disputes")
             ) + ("raw.retailer_receipt_lines", "raw.retailer_pack_records", "raw.retailer_dispute_evidence", "raw.product_master")
WRITTEN = """select deduction_id, filed_date, evidence_quality, outcome, recovered_amount::float, filed_late, disputed_amount::float
             from raw.{}_disputes"""


def kept(seed: int) -> Path:
    import ci_seeds
    return ci_seeds.PRIVATE / f"check-first-{seed}.pickle"


def read_papers(cur) -> dict[str, dict]:
    out = {}
    for sql in PAPERS.values():
        cur.execute(sql)
        names = [c[0] for c in cur.description]
        out.update({r[0]: dict(zip(names[1:], r[1:])) for r in cur.fetchall()})
    return out


def build(seed: int) -> dict:
    """One world down to its disputes, kept on the runner, and what checks A and B read of it."""
    import ci_seeds
    import seed_runs
    ci_seeds._build_scan_world((*ci_seeds.TRUTH_STEPS, "seed_disputes"), keys=False)
    with seed_runs._reader_conn() as conn, conn.cursor() as cur:         # the role that cannot read truth
        world = {"papers": read_papers(cur), "written": {}, "scripted": seed_case_pack._DEDUCTION}
        for channel in ("retailer", "distributor"):
            cur.execute(WRITTEN.format(channel))
            world["written"].update({r[0]: r[1:] for r in cur.fetchall()})
    with seed_runs._validator_conn() as conn, conn.cursor() as cur:
        for channel in ("retailer", "distributor"):
            world[channel] = sd.read(cur, channel, realism_bundle.load())
    if missing := {d["id"] for d in rows_of(world)} - world["papers"].keys():
        raise RuntimeError(f"{len(missing)} deductions with no papers read")
    first = before_the_plans(world)
    kept(seed).write_bytes(pickle.dumps(world))
    hashes = ci_seeds.public_world(seed_runs._hash_world())
    return {"world": {t: hashes[t] for t in READ}, **first}


def hand_back(world: dict) -> None:
    """The plans run in a process of their own, where no seeder has said which deduction is disaster 1's. Stops, before any plan, if the desk here is not
    the one checks A and B read (ruling 20261226-1530)."""
    if world["scripted"]:
        seed_case_pack.took_as(world["scripted"])
    if replay(world, 1)[0] != world["now"]:
        raise RuntimeError("the plans' process does not replay the desk the checks read: no plan is computed")


def apart(world: dict) -> list[float]:
    """What the main reading's two plans recover with disaster 1's deduction out of both piles."""
    rest = {**world, **{c: [d for d in world[c] if d["id"] != world["scripted"]] for c in ("retailer", "distributor")}}
    return [case(rest, *c)["recovered"] for c in (MAIN, RIVAL)]


def plans_of(seed: int) -> dict:
    world = pickle.loads(kept(seed).read_bytes())
    hand_back(world)
    return {**{str(c): case(world, *c) for c in CASES}, "apart": apart(world)}


def other_worlds(built: dict[int, dict], close: dict[int, dict], commit: str) -> list[str]:
    """Where a world here is not the close run's. Empty: they are the same worlds."""
    out = []
    for seed, w in built.items():
        theirs = close.get(seed, {})
        if theirs.get("commit") != commit:
            out.append(f"seed {seed}: the close run has it at another commit, or not at all")
        elif "world" not in theirs:
            out.append(f"seed {seed}: the close run did not build it")
        else:
            out += [f"seed {seed}: {t} differs" for t in READ if theirs["world"].get(t) != w["world"][t]]
    return out


def each(seeds: Iterable[int], what: str, workers: int) -> dict[int, dict]:
    import ci_seeds
    got = ci_seeds._each_world(list(seeds), lambda i: [what], f"{what} done", workers=workers, script=Path(__file__).resolve())
    if got is None:
        raise SystemExit("a world could not be read: see the line above")
    return got


def refuse_elsewhere() -> None:
    """Every figure is truth's: the test itself starts in the private repository alone, not on the public one's runners and not on a PC."""
    if os.environ.get("GITHUB_REPOSITORY") != PRIVATE_REPO:
        raise SystemExit(f"refusing: the check-first test prints figures from truth. It runs in {PRIVATE_REPO} alone, by its check-first.yml")


def run(lanes: Path, workers: int) -> int:
    refuse_elsewhere()
    import ci_seeds
    import seed_runs
    close, _ = ci_seeds.read_lanes("close", lanes)
    built = {}
    for seeds in ([SEEDS[0]], SEEDS[1:]):            # the first alone: a wrong commit stops here, not 29 worlds later
        now = each(seeds, "build", workers)
        if problems := other_worlds(now, close, seed_runs._commit()):
            print("NOT THE CLOSE RUN'S WORLDS. No plan was computed.\n" + "\n".join(problems))
            return 1
        built.update(now)
    firsts = [built[s] for s in SEEDS]
    sound = all(w["check_a"] for w in firsts) and all(abs(gap) <= DESK_LIMITS[k] for k, gap in desk_gaps(firsts).items())
    plans = [p for _, p in sorted(each(SEEDS, "plans", workers).items())] if sound else None
    print(report(firsts, plans)[1])
    return 0


def rehearse() -> int:
    """The whole path on two worlds nobody closes on, but the close run's hashes. Neither check B nor the word is told: they would be a trial."""
    built, plans = each(REHEARSAL, "build", 1), each(REHEARSAL, "plans", 1)
    times = len(SEEDS) // len(REHEARSAL)
    word, text = report([*built.values()] * times, [*plans.values()] * times)
    passed = all(w["check_a"] for w in built.values()) and word is not None and "THE MAIN READING" in text
    print(f"rehearsal: {'pass' if passed else 'fail, check A'}", flush=True)
    return 0 if passed else 1


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="do", required=True)
    q = sub.add_parser("run")
    q.add_argument("--lanes", type=Path, required=True)
    q.add_argument("--workers", type=int, default=2)             # a private runner has two cores
    sub.add_parser("rehearse")
    for name in ("build", "plans"):                              # one world, on this process's database and run seed
        q = sub.add_parser(name)
        q.add_argument("--seed", type=int, required=True)
        q.add_argument("--out", type=Path, required=True)
    a = p.parse_args(argv)
    if a.do == "run":
        return run(a.lanes, a.workers)
    if a.do == "rehearse":
        return rehearse()
    if a.seed not in REHEARSAL:
        refuse_elsewhere()
    a.out.write_text(json.dumps({"build": build, "plans": plans_of}[a.do](a.seed)), encoding="utf-8")
    return 0


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    sys.exit(main(sys.argv[1:]))
