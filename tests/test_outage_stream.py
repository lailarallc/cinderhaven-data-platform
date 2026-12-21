"""A7.14's outages sit on their own stream keyed by door-SKU (principle 11, U10): a pair's draws do not depend on which
other pairs exist, or on the scan stream."""
import random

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


def test_a_poisson_draw_takes_one_uniform_at_any_rate():
    after = set()
    for lam in (0.0, 0.3, 12.0, 29.9, 30.0, 400.0):
        rng = random.Random(3)
        s.poisson(rng, lam)
        after.add(rng.random())
    assert len(after) == 1
