"""A7.14's outages sit on their own stream keyed by door-SKU (principle 11, U10): a pair's draws do not depend on which
other pairs exist, or on the scan stream."""
import json
import math
import random
import statistics
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import seed_scan_data as s


def test_a_pairs_outage_draws_are_its_own():
    a = [s.outage_rng("ST-0001", "CHP-AS-001-S").random() for _ in range(2)]
    assert a[0] == a[1]                                  # the same pair, the same draws, however many pairs came before
    assert s.outage_rng("ST-0001", "CHP-AS-001-S").random() != s.outage_rng("ST-0002", "CHP-AS-001-S").random()
    assert s.outage_rng("ST-0001", "CHP-AS-001-S").random() != s.outage_rng("ST-0001", "CHP-AS-001-L").random()


def test_the_scan_stream_never_draws_an_outage():
    import inspect
    src = inspect.getsource(s)
    block = src[src.index("A7.15's planted episodes"):src.index("A7.08's ramp is a new authorization's")]
    assert "rng." not in block.replace("erng.", "") and "poisson(rng" not in block


def test_the_outages_under_way_follow_the_steady_state_exactly():
    """Poisson(rate a day x E[K - 1]) of them, each K drawn (K - 1) times as often and its age uniform below K: checked
    against the sums over whole-day lengths, on a rate far above A7.15's so the draw is large."""
    rng, sigma, rate, n = random.Random(7), 0.9, 0.5, 20000
    cdf = lambda k: statistics.NormalDist().cdf(math.log((k + 0.5) / s.A714_MEDIAN_DAYS) / sigma)  # noqa: E731
    p = {k: cdf(k) - (cdf(k - 1) if k > 1 else 0) for k in range(1, 2000)}
    over = sum((k - 1) * x for k, x in p.items())
    got = [e for _ in range(n) for e in s.carried_in(rng, rate, sigma)]
    assert abs(len(got) - n * rate * over) < 4 * math.sqrt(n * rate * over)
    assert all(1 <= ran < days for ran, days in got)
    for of, want in ((lambda e: e[1], sum(k * (k - 1) * x for k, x in p.items()) / over),
                     (lambda e: e[0], sum(k * (k - 1) / 2 * x for k, x in p.items()) / over)):
        xs = [of(e) for e in got]
        assert abs(statistics.fmean(xs) - want) < 4 * statistics.stdev(xs) / math.sqrt(len(xs))


def test_a_poisson_draw_takes_one_uniform_at_any_rate():
    after = set()
    for lam in (0.0, 0.3, 12.0, 29.9, 30.0, 400.0):
        rng = random.Random(3)
        s.poisson(rng, lam)
        after.add(rng.random())
    assert len(after) == 1


def test_a_week_is_dark_only_for_its_own_shelfs_days():
    weeks = s.get_week_endings(date(2023, 1, 1), date(2023, 3, 1))
    day = lambda n: date(2023, 1, 1) + timedelta(days=n)  # noqa: E731
    assert s.days_out([(day(-40), day(8))], weeks, 0, 4) == {0: 1.0, 1: 2 / 7}      # under way before the window
    assert s.days_out([(day(-40), day(8))], weeks, 1, 4) == {1: 2 / 7}
    assert s.days_out([(day(-9), day(-1))], weeks, 0, 4) == {}


def test_a_replayed_worlds_outages_are_its_truth_rows_and_open_warm():
    """Ruling 20261221-1055, condition 3; the two planted failures must fail (tests/outage_world.py)."""
    r = subprocess.run([sys.executable, str(Path(__file__).with_name("outage_world.py"))], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    checks = json.loads(r.stdout.splitlines()[-1])
    planted = {k for k in checks if "," in k}
    assert len(planted) == 2 and len(checks) == 5
    assert checks == {k: k not in planted for k in checks}
