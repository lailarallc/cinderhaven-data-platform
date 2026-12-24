"""docs/sizing/recovery_together.py on one made-up window: the three pieces do what they are named for, and the ledger's functions read them."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "docs" / "sizing")]
import promo_claims
import realism_bundle
import recovery_together as r


@pytest.fixture(scope="module")
def window():
    return r.tally(0, (promo_claims.FLOW, promo_claims.EVENTS))


def rate(window, case, what):
    return window[case]["back", what] / window[case]["$", what]


def test_validity_lowers_the_deserved_and_not_the_partners(window):
    before, after = (False, False, False), (True, False, False)
    weak = realism_bundle.load().constant("group10_floors", "A407_WEIGHTS")["weak"]
    assert rate(window, after, "deserved") <= (weak[0] + weak[1] / 2) / 100 < rate(window, before, "deserved")
    assert rate(window, after, r.PARTNER) > rate(window, before, r.PARTNER)


def test_the_score_moves_no_deserved_deduction_once_validity_rules(window):
    off, on = (True, False, False), (True, True, False)
    assert rate(window, on, "deserved") == pytest.approx(rate(window, off, "deserved"))
    assert rate(window, on, r.PARTNER) > rate(window, off, r.PARTNER)


def test_claims_add_partners_errors_and_nothing_deserved_to_the_pool(window):
    off, on = window[True, True, False], window[True, True, True]
    assert ("$", "claims") not in off and on["$", "claims"] > 0
    assert sum(on["pool", y] for y in r.dv.YEARS) > sum(off["pool", y] for y in r.dv.YEARS)


def test_no_queue_recovers_more_than_the_clerk_on_the_same_papers(window):
    assert all(rate(window, k, "no queue") > rate(window, k, r.PARTNER) for k in window if k != r.SETTLED)


def test_the_marks_change_no_dollar_and_name_only_structural_rows():
    b = realism_bundle.load()
    parts = r.dv.pools(b)["the registry's whole pool"]
    marked, weight = r.marked(parts), b.constant("group10_floors", "A432_WEIGHTS")
    assert [(bool(x[2]), *x[3:]) for x in marked] == [(x[2], *x[3:]) for x in parts]
    third = sum(x[3] for x in marked if x[2] is None) / sum(x[3] for x in marked)
    share = b.constant("group10_floors", "A405_SHARE")
    assert third == pytest.approx(sum(share[k] * weight[k][2] for k in share) / sum(share[k] * sum(weight[k]) for k in share))


def test_the_settled_reading_moves_the_deserved_and_nothing_else(window):
    weak, other = window[r.ALL], window[r.SETTLED]
    for k in ("$", "back"):
        assert other[k, "lost", r.PARTNER] == pytest.approx(weak[k, r.PARTNER])
    assert other["$", "lost", "all"] == pytest.approx(weak["$", "all"])
    deserved = other["back", "lost", "all"] - other["back", "lost", r.PARTNER]
    assert 0 < deserved < r.SETTLES * weak["$", "deserved"]


def test_not_filing_structural_ones_gives_the_clerks_time_to_the_rest(window):
    other = window[r.SETTLED]
    assert other["n structural", "lost"] > 0 == other["n structural", "not filed"]
    assert other["$", "not filed", r.PARTNER] > other["$", "lost", r.PARTNER]


def test_the_settlement_is_the_one_a408_is_signed_on():
    import re
    source = (ROOT / "vendor" / "realism" / "group10_floors.py").read_text(encoding="utf-8")
    assert re.search(rf"0\.35 \* d \* {r.SETTLES} for d in by_dollar", source)
