"""docs/sizing/recovery_together.py on one made-up window: the three pieces do what they are named for, and the ledger's functions read them."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "docs" / "sizing")]
import promo_claims
import realism_bundle
import recovery_together as r


SIGNED = realism_bundle.load()
#: Every restated constant `tally` reads, and A4.08's rate that `basis` checks, as they stood when the run was made (spec 122f144). A mix of old and new
#: is no world anybody signed.
WAS = {
    "A434_DATA": [63.7, 34.6, 1.7], "B2_SETTLE": 0.15, "OPDED": [0.045, 0.0525, 0.060],
    "A405_SHARE": {"short_ship": 26, "late_otif": 5, "damaged_unsaleables": 15, "spoilage_shortdated": 9, "receiving_miscount": 8, "label_pallet_asn": 10,
                   "pricing_error": 11, "post_audit": 6, "overage": 1, "other": 9},
    "A432_WEIGHTS": {"short_ship": (5, 45, 50), "late_otif": (3, 57, 40), "damaged_unsaleables": (8, 22, 70), "spoilage_shortdated": (5, 40, 55),
                     "receiving_miscount": (40, 20, 40), "label_pallet_asn": (3, 67, 30), "pricing_error": (35, 40, 25), "post_audit": (25, 25, 50),
                     "overage": (20, 60, 20), "other": (10, 15, 75)},
    "A1017_BAND": SIGNED.constant("group10_floors", "A1017_BAND") | {"late_otif": (400, 2500)},
    "A1017_MEAN": SIGNED.constant("group10_floors", "A1017_MEAN") | {"late_otif": 1291.2388442586182}}       # that band's log-normal mean
BEFORE = SIGNED
for _name, _value in WAS.items():
    BEFORE = BEFORE.patched(("constant", "group10_floors", _name), _value)


@pytest.fixture(scope="module")
def window():
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(realism_bundle, "load", lambda *_a: BEFORE)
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


def test_the_run_is_of_the_rows_before_its_own_result_was_signed():
    r.basis(BEFORE)
    one = lambda name: BEFORE.patched(("constant", "group10_floors", name), SIGNED.constant("group10_floors", name))  # noqa: E731
    for signed_since in (SIGNED, one("A434_DATA"), one("B2_SETTLE")):
        with pytest.raises(SystemExit, match="nothing is run"):
            r.basis(signed_since)
