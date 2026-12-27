"""Bucket 3's deductions against their rows (ruling 20261220-0030). PYTEST_DONT_REWRITE

Dollars by type on group 10's b3 mix of A4.01's pool, amounts at A10.17's means and widths, January and February at
A7.19's multiple, and no order deducted past its value. Planted failures: tests/test_bucket3.py.

An error's deduction has the same types (a partner's own mistake, a miscount, damage, an overbill, the retailer's stale file), so bucket
3's rows are read by taking out each deduction truth.deduction_errors names (structural_rows). What is left is a truth-derived figure: a
problem says the type, the year and what is wrong, never a dollar or a count.
"""
from __future__ import annotations

import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import realism_bundle  # noqa: E402
import seed_assessment  # noqa: E402
import seed_deductions  # noqa: E402
import seed_trade_claims  # noqa: E402
from company_character import CHANNELS, WINDOW as YEARS  # noqa: E402

SIGMAS = 4  # contract: not a registry value -- the width of the mean and spread tests
SPIKE_TOLERANCE = 0.10  # contract: not a registry value -- on both channels' rows of both years together. Set before any build
#                         for "about 1,500 rows a year" in one reading; a distributor year has 456 to 638, so one channel's
#                         year moved by that much on chance alone (corrected, ruling 20261220-1230, for owner review)
SPIKE_MONTHS, SPIKE_YEARS = (1, 2), (2024, 2025)  # 2023's January follows orders the data does not hold
CARRIERS = ("retailer", "distributor")  # who carries A4.01's pool: small accounts, own site and Amazon take no deduction


def carried(by_channel: dict) -> dict:
    """{carrier: {year: dollars}}: A4.01's base is gross invoiced on every channel (A1.03), and the retailers and distributors
    carry all of it in proportion to what each is invoiced (ruling 20261223-0015). `by_channel` {channel: {year: dollars}},
    every channel's, as built."""
    if missing := {*CHANNELS} - {c for c, v in by_channel.items() if all(v.get(y) for y in YEARS)}:
        raise ValueError(f"no dollars in some year on {sorted(missing)}: the pool's base is every channel's")
    gross = {y: sum(v[y] for v in by_channel.values()) for y in YEARS}
    ours = {y: sum(by_channel[c][y] for c in CARRIERS) for y in YEARS}
    return {c: {y: gross[y] * by_channel[c][y] / ours[y] for y in YEARS} for c in CARRIERS}


def want(bundle, gross: dict, own=()) -> dict:
    """{(year, type): dollars} for a channel's {year: dollars it carries}, carried()'s. In a world with errors in it, `own` names the
    types whose bucket-1 dollars, the partner's own errors, sit in the same rows (seed_assessment.own_errors). A type real events carry whole
    (seed_deductions.EVENTS_ONLY) has none."""
    g10 = lambda n: bundle.constant("group10_floors", n)  # noqa: E731
    mix, part = g10("within_bucket_mix")()["mix"], g10("bucket_split")()["operational"]
    return {(2023 + t, k): 0.0 if k in seed_deductions.EVENTS_ONLY else gross[2023 + t] * rate * (part[2] * m + (part[0] * mix["b1"][k] if k in own else 0)) / 10_000
            for t, rate in enumerate(g10("OPDED")) for k, m in mix["b3"].items()}


def mix_problems(bundle, gross, rows, own=()) -> list[str]:
    """`rows` [(type, dollars, day)]: each type's dollars within one deduction of its own, and not one row of a type that has none."""
    got = defaultdict(list)
    for kind, amount, day in rows:
        got[day.year, kind].append(float(amount))
    return [f"{k}: not its dollars" for k, v in want(bundle, gross, own).items()
            if abs(sum(got[k]) - v) > (max(got[k], default=0) if v else 0)]


def amount_problems(bundle, rows) -> list[str]:
    g10 = lambda n: bundle.constant("group10_floors", n)  # noqa: E731
    got = defaultdict(list)
    for kind, amount, _ in rows:
        got[kind].append(float(amount))
    bad = []
    for kind, mean in g10("A1017_MEAN").items():
        if kind in seed_deductions.EVENTS_ONLY:
            continue
        x, (lo, hi) = got[kind], g10("A1017_BAND")[kind]
        if len(x) < 2:
            bad.append(f"{kind}: too few rows")
            continue
        sigma = math.log(hi / lo) / g10("P10_P90_Z")
        se = mean * math.sqrt((math.exp(sigma ** 2) - 1) / len(x))
        if abs(sum(x) / len(x) - mean) > SIGMAS * se:
            bad.append(f"{kind}: not A10.17's mean")
        logs = [math.log(v) for v in x]
        mid = sum(logs) / len(x)
        sd = math.sqrt(sum((v - mid) ** 2 for v in logs) / (len(x) - 1))
        if abs(sd - sigma) > SIGMAS * sigma / math.sqrt(2 * (len(x) - 1)):
            bad.append(f"{kind}: not A10.17's width")
    return bad


def calendar_rows(bundle, rows, events=None) -> list:
    """The rows of the types not in `events`, by default every type an event is charged as (seed_assessment.event_types). The seed runs' gates
    read raw alone, so what they read is bucket 3 WITH the partners' own errors: both are dated by seed_deductions.bucket_rows."""
    events = seed_assessment.event_types() if events is None else events
    return [r for r in rows if r[0] in bundle.constant("group10_floors", "A1017_MEAN") and r[0] not in events]


def spike(rows, years=SPIKE_YEARS) -> tuple[float, int]:
    """(January and February over the average month, rows) in `years`."""
    months = [day.month for _, _, day in rows if day.year in years]
    return (sum(m in SPIKE_MONTHS for m in months) / len(months) * 12 / len(SPIKE_MONTHS) if months else 0.0), len(months)


def spike_problems(bundle, by_channel: dict) -> list[str]:
    """{channel: its own rows}. Both channels and both years together within SPIKE_TOLERANCE of A7.19's multiple; each
    channel's two years together within SIGMAS of what so many rows can scatter. A channel's single year is judged across
    the seeds (seed_runs' bucket3_spike gates)."""
    want, bad = bundle.constant("group10_floors", "A719_SPIKE"), []
    share = want * len(SPIKE_MONTHS) / 12
    for name, rows in [("both channels", [r for v in by_channel.values() for r in v]), *sorted(by_channel.items())]:
        got, n = spike(rows)
        wide = SPIKE_TOLERANCE * want
        if name in by_channel and n:
            wide = SIGMAS * want * math.sqrt((1 - share) / (share * n))
        if not n or abs(got - want) > wide:
            bad.append(f"{name}: January and February are not at A7.19's multiple")
    return bad


def read_rows(cur, channel: str) -> list[tuple]:
    """[(type, dollars, day)] of a channel's deductions in the built world."""
    cur.execute(f"select deduction_type, amount::float, deduction_date from raw.{channel}_deductions order by deduction_id")
    return cur.fetchall()


def less_named(rows, named) -> list[tuple]:
    """`rows` [(deduction id, type, dollars, day)] without the ids in `named`, as read_rows gives them."""
    return [r[1:] for r in rows if r[0] not in named]


def structural_with_ids(cur, channel: str) -> list[tuple]:
    """[(deduction id, type, dollars, day)]: every deduction less every deduction an error stands behind, and less the plant's short-pays: bucket 3's, and promotions and slotting. A
    short-pay sits on an order with a line shipped short, and bucket 3 puts no short_ship there (seed_assessment.happened; tests/test_assessment.py
    proves both on the seeders' own rows)."""
    cur.execute("select deduction_id from truth.deduction_errors")
    named = {i for i, in cur.fetchall()}
    cur.execute(f"select deduction_id from raw.{channel}_deductions where deduction_type = '{seed_assessment.SHORT}' and order_id in (select s.order_id "
                f"from raw.{channel}_shipments s join raw.{channel}_shipment_lines l using (shipment_id) where l.units_shipped < l.units_ordered)")
    named |= {i for i, in cur.fetchall()}
    cur.execute(f"select deduction_id, deduction_type, amount::float, deduction_date from raw.{channel}_deductions order by deduction_id")
    return [r for r in cur.fetchall() if r[0] not in named]


def structural_rows(cur, channel: str) -> list[tuple]:
    """structural_with_ids, as read_rows gives them."""
    return less_named(structural_with_ids(cur, channel), ())


#: The truth-side spikes: {what it reads: the types}
ALONE = {"bucket3_alone_spike": lambda kind: True, "bucket3_alone_spike_event_types": lambda kind: kind in seed_assessment.event_types()}


def alone_spikes(bundle, by_channel: dict) -> dict[str, float]:
    """{gate: one seed's reading} from each channel's structural_rows: bucket 3 without the partners' own errors, on every type and on those
    the runs' public gates must leave out (calendar_rows). A right world's is not A7.19's bare multiple: tests/spike_expectation.py has what is."""
    return {f"{name}[{c} {y}]": spike([r for r in calendar_rows(bundle, rows, ()) if of(r[0])], (y,))[0]
            for name, of in ALONE.items() for c, rows in by_channel.items() for y in SPIKE_YEARS}


def trade_claims(cur) -> dict[int, list[float]]:
    """{year: [dollars]} of what should not have been taken in each wrong trade claim (seed_trade_claims.parts), both carriers' together."""
    out, over = {y: [] for y in YEARS}, seed_trade_claims.overbilled(realism_bundle.load())
    for c in CARRIERS:
        cur.execute(f"select extract(year from min(d.deduction_date))::int, min(d.amount)::float, array_agg(e.error_type) from raw.{c}_deductions d"
                    " join truth.deduction_errors e using (deduction_id) where e.error_type = any(%s) group by deduction_id",
                    (list(seed_trade_claims.REASONS),))
        for y, v, errors in cur.fetchall():
            out[y].append(sum(seed_trade_claims.parts(v, errors, over).values()))
    return out


def trade_claim_problems(bundle, claims: dict, gross: dict) -> list[str]:
    """A4.31's dollars: its share of gross, by the 9% flow, inside SIGMAS of what so few claims can scatter. Never a dollar or a count."""
    share = bundle.constant("group10_floors", "INVALID_TRADE")
    return [f"y{t}" for t, y in enumerate(YEARS, 1)
            if not claims[y] or abs(sum(claims[y]) - share * gross[y]) > SIGMAS * math.sqrt(sum(v * v for v in claims[y]))]


def value_problems(rows) -> list[str]:
    """`rows` [(order, its dollars, deducted)]."""
    return [f"{o}: ${d:,.2f} deducted from a ${v:,.2f} order" for o, v, d in rows if float(d) > float(v) + 0.005]
