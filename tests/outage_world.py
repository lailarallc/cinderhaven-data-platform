"""One replayed world's outages against the truth rows it writes and A7.14's steady state (ruling 20261221-1055, condition 3).

    python tests/outage_world.py        # prints {check: passed}, nothing else: the episodes never leave the process

Checks, and the planted failures that must fail them:
  rows_cover_the_dark    every darkened week is what the shelf's truth rows say. Plant: the carried-in rows not written.
  january_is_warm        window-start shelves are dark in January at y1's steady share, within 4 se. Plant: none carried in.
  the_windows_own_stand  a pair's episodes that start in the window are the same with and without the carried-in ones.
"""
from __future__ import annotations

import contextlib
import io
import json
import math
import statistics
import sys
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "generation", ROOT / "tests"):
    if str(p) not in sys.path:
        sys.path.append(str(p))
SIGMAS = 4  # contract: not a registry value -- the band around the expected share
DAYS = 31  # contract: not a registry value -- January


class _Stop(Exception):
    """Pass 1 is done: the shelves' spans are all drawn."""


def world() -> tuple[dict, dict, dict]:
    """({pair: (its spans, its dark shares, its weeks)}, {pair: its truth rows}, {pair: its spans when none is carried in})."""
    import season_expectation
    import seed_scan_data as g
    pairs, drawn, truth = [], {}, defaultdict(list)
    keyed, days_out, carried_in, count = g.outage_rng, g.days_out, g.carried_in, g.went_dark_count

    def outage_rng(store, sku):
        pairs.append((store, sku))
        return keyed(store, sku)

    def watched(spans, weeks, first, last):
        out = days_out(spans, weeks, first, last)
        drawn[pairs[-1]] = list(spans), out, weeks, first, last
        return out

    def keep(_conn, table, _cols, rows):
        assert table == "outage_episodes"
        for store, sku, start, end, _cause in rows:
            truth[store, sku].append((start, end))
    g.outage_rng, g.days_out = outage_rng, watched
    with contextlib.redirect_stdout(io.StringIO()):
        season_expectation._replay(truth=keep)
        warm, drawn = drawn, {}

        def stop(*_a):
            raise _Stop
        g.carried_in, g.went_dark_count = (lambda *_a: []), stop
        with contextlib.suppress(_Stop):
            season_expectation._replay()
    g.carried_in, g.went_dark_count = carried_in, count
    return warm, truth, {pair: d[0] for pair, d in drawn.items()}


def rows_cover_the_dark(drawn: dict, truth: dict) -> bool:
    for pair, (_spans, out, weeks, first, last) in drawn.items():
        want = {}
        for start, end in truth.get(pair, ()):
            for d in range((end - start).days + 1):
                i = -(-(start + timedelta(days=d) - weeks[0]).days // 7)
                if first <= i < last:
                    want[i] = want.get(i, 0) + 1
        if set(want) != set(out) or any(abs(min(1.0, n / 7) - out[i]) > 1e-9 for i, n in want.items()):
            return False
    return True


def january_is_warm(spans: dict) -> bool:
    """`spans` of the shelves stocked before the window, the launches out: the mean share of January's days dark."""
    import realism_bundle
    import seed_config as c
    import seed_scan_data as g
    y1 = realism_bundle.load().constant("group10_floors", "void_episodes")()[0]
    lasts = lambda k: statistics.NormalDist().cdf(-math.log((k + 0.5) / g.A714_MEDIAN_DAYS) / y1["sigma"]) if k else 1.0  # noqa: E731
    want = 1 - math.exp(-y1["per_door_sku"] / 364 * sum(lasts(k) for k in range(20000)))
    dark = []
    for own in spans.values():
        dark.append(len({d for start, end in own for d in range(max(0, (start - c.WINDOW_START).days),
                                                               min(DAYS, (end - c.WINDOW_START).days + 1))}) / DAYS)
    se = statistics.stdev(dark) / math.sqrt(len(dark))
    return abs(statistics.fmean(dark) - want) <= SIGMAS * se


def main() -> None:
    import seed_config as c
    drawn, truth, cold = world()
    launches = {p["sku"] for p in c.LAUNCH_SKUS}
    in_window = lambda spans: [s for s in spans if s[0] >= c.WINDOW_START]  # noqa: E731
    stocked = {pair: d[0] for pair, d in drawn.items() if d[3] == 0 and d[4] * 7 >= DAYS and pair[1] not in launches}
    unwritten = {pair: in_window(rows) for pair, rows in truth.items()}
    print(json.dumps({
        "rows_cover_the_dark": rows_cover_the_dark(drawn, truth),
        "rows_cover_the_dark, carried-in rows not written": rows_cover_the_dark(drawn, unwritten),
        "january_is_warm": january_is_warm(stocked),
        "january_is_warm, none carried in": january_is_warm({pair: cold[pair] for pair in stocked}),
        "the_windows_own_stand": cold == {pair: in_window(d[0]) for pair, d in drawn.items()}}))


if __name__ == "__main__":
    main()
