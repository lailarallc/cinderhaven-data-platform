"""Door Math's measures (a) and (b) on the scan grid: A7.32's no-sales quarter share, A7.33's gap-free quarters.

Shared by the database tier (tests/test_door_math.py, run seed 0) and the 30-seed run (tests/seed_runs.py, A7.32 as a
17(a) mean gate per year, A7.33 a hard gate at every seed).

(a) A7.32, by window year: of the door-SKUs authorized by a calendar quarter's first day, the share that sold nothing
    in the quarter. A never-stocked void has no rows, so it reads as no sales. A pair that has rows before the
    quarter and none in it went dark before the quarter; A7.32 leaves those out, named, so the measure does too. Its
    centre is the row's own derivation, from the bundle and the void seeder's keyed rate: the void rate, plus the
    stocked pairs dark the whole 91-day quarter from one supplier-caused episode, episodes a day x E[(D - 91)+] for D
    log-normal at A7.14's median and the episodes' sigma.

(b) A7.33: the longest run of quarters with no planted supplier-caused episode (truth.outage_episodes). The row
    registers 0: every quarter has gaps.
"""
from __future__ import annotations

import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_GEN = str(ROOT / "generation")
if _GEN not in sys.path:  # seed_runs.py runs as a script, outside pytest's pythonpath
    sys.path.append(_GEN)

#: A7.32: the quarter a stocked pair must be dark through, in days
A732_QUARTER_DAYS = 91


def a732_centre() -> list[float]:
    """A7.32's no-sales quarter share by window year, derived as the row derives it (no free figure)."""
    import realism_bundle
    import seed_void_patterns
    F = lambda name: realism_bundle.load().constant("group10_floors", name)  # noqa: E731
    median = F("A714_EPISODE_DAYS")[0]
    v = seed_void_patterns.A714_VOID_RATE
    out = []
    for ep in F("void_episodes")():
        mu, s, k = math.log(median), ep["sigma"], A732_QUARTER_DAYS
        d2 = (mu - math.log(k)) / s
        phi = statistics.NormalDist().cdf
        tail = math.exp(mu + s * s / 2) * phi(d2 + s) - k * phi(d2)      # E[(D - k)+], D log-normal
        out.append(v + (1 - v) * ep["per_door_sku"] / 365 * tail)
    return out


NO_SALES_SQL = """
    with q as (select q0::date, (q0 + interval '3 months' - interval '1 day')::date as q1
               from generate_series(%(start)s::date, %(last)s::date, interval '3 months') q0),
    pairs as (select sku, store_id, min(authorized_date) as auth from raw.distribution_log group by 1, 2),
    sold as (select sd.sku, sd.store_id, q.q0, sum(sd.units_sold) as units
             from raw.scan_data sd join q on sd.week_ending between q.q0 and q.q1 group by 1, 2, 3),
    first_row as (select sku, store_id, min(week_ending) as f from raw.scan_data group by 1, 2)
    select extract(year from q.q0)::int as year,
           count(*) filter (where coalesce(s.units, 0) = 0) as no_sales, count(*) as pairs
    from q join pairs p on p.auth <= q.q0
    left join sold s on s.sku = p.sku and s.store_id = p.store_id and s.q0 = q.q0
    left join first_row f on f.sku = p.sku and f.store_id = p.store_id
    where not (s.sku is null and coalesce(f.f < q.q0, false))
    group by 1 order by 1"""

EPISODE_QUARTERS_SQL = """
    with q as (select q0::date, (q0 + interval '3 months' - interval '1 day')::date as q1
               from generate_series(%(start)s::date, %(last)s::date, interval '3 months') q0)
    select q.q0, count(e.*) from q
    left join truth.outage_episodes e on e.start_date <= q.q1 and e.end_date >= q.q0
    group by 1 order by 1"""


def _window():
    import seed_config as c
    return {"start": c.WINDOW_START, "last": c.WINDOW_START.replace(year=c.WINDOW_START.year + 2, month=10)}


def no_sales_share(cur) -> list[float]:
    """A7.32's measure on the instance `cur` reads, by window year."""
    cur.execute(NO_SALES_SQL, _window())
    return [no_sales / pairs for _year, no_sales, pairs in cur.fetchall()]


def longest_gap_free_run(cur) -> int:
    """A7.33's measure: the longest run of consecutive quarters with no planted episode. Reads truth."""
    cur.execute(EPISODE_QUARTERS_SQL, _window())
    run = longest = 0
    for _q0, n in cur.fetchall():
        run = run + 1 if n == 0 else 0
        longest = max(longest, run)
    return longest
