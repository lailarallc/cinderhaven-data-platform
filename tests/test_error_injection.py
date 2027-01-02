"""The injection frame, without a database (plan U11 slice 2): what becomes of an injected error, the record it is written
as, and the switches that name the three worlds. tests/test_error_injection_db.py writes through it.

The errors here are invented for the test. None is planted, and no figure from truth appears."""
from __future__ import annotations

import sys
from dataclasses import replace
from collections import Counter
from datetime import date
from pathlib import Path
from random import Random
from statistics import median

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))
import realism_bundle  # noqa: E402
import seed_all  # noqa: E402
import seed_config as c  # noqa: E402
import seed_error_injection as inj  # noqa: E402

N = 3000


def error(i=0, **changes) -> inj.Error:
    base = dict(stream="test", occurred=date(2024, 3, 1), actor="cinderhaven_staff", error_type="short_ship",
                entity_type="order_line", entity_id=f"T-{i}", cost=100.0, deduction_type="short_ship", lag="short_ship",
                cost_borne_by="cinderhaven")
    return inj.Error(**{**base, **changes})


def many(n=N, **changes) -> list[inj.Error]:
    rng = Random(1)
    return [error(i, cost=round(rng.lognormvariate(6, 1), 2), **changes) for i in range(n)]


@pytest.fixture(autouse=True)
def a_stream(monkeypatch):
    monkeypatch.setattr(inj, "STREAMS", ("test", "other"))
    monkeypatch.delenv(inj.WORLD_VAR, raising=False)


@pytest.fixture(scope="module")
def drawn():
    kept, inj.STREAMS = inj.STREAMS, ("test", "other")
    try:
        errors = many()
        return errors, inj.draw(errors)
    finally:
        inj.STREAMS = kept


def share(hits, n) -> float:
    return sum(hits) / n


# ---------------------------------------------------------------- the draws
def test_the_streams_planted_are_these():
    from importlib import util
    spec = util.spec_from_file_location("frame_as_shipped", inj.__file__)
    shipped = util.module_from_spec(spec)
    sys.modules[spec.name] = shipped
    spec.loader.exec_module(shipped)
    assert shipped.STREAMS == ("item_setup", "stale_price_own_file", "over_ship", "late_load", "ship_notice", "partner_deduction",
                               "wrong_tier", "stale_price_retailer_file", "card_dispute", "price_inversion", "case_pack_keystroke",
                               "label_misprint")


def test_the_never_found_are_a6_07s_two_shares_in_expectation():
    errors = many()
    p = inj.hidden_chances(errors)
    kept = [e.cost * (25 * sum(w * inj.caught_ratio(k, "short_ship", "short_ship") for k, w in inj.controls(e).items())
                      / sum(inj.controls(e).values()) + 45) / 70 for e in errors]
    found = [inj.found_by_the_end(e) for e in errors]
    hidden = sum(p)
    assert hidden / (hidden + sum((1 - q) * f for q, f in zip(p, found))) == pytest.approx(0.30, abs=1e-6)
    dollars = sum(q * e.cost for q, e in zip(p, errors))
    assert dollars / (dollars + sum((1 - q) * f * k for q, f, k in zip(p, found, kept))) == pytest.approx(0.20, abs=1e-6)


def shares(errors, p=None) -> tuple[float, float]:
    """A6.07's two shares in expectation, by count and by dollars, over every error in the batch, off each one's chance (or `p`)."""
    p, seen = p or inj.hidden_chances(errors), [inj.found_by_the_end(e) for e in errors]
    kept = [e.cost * ((25 * sum(w * inj.caught_ratio(k, e.deduction_type, e.lag) for k, w in inj.controls(e).items())
                       / sum(inj.controls(e).values()) + 45) / 70 if inj.can_be_caught_first(e) else 1) for e in errors]
    lost = sum(q * e.cost for q, e in zip(p, errors))
    return (sum(p) / (sum(p) + sum((1 - q) * f for q, f in zip(p, seen))),
            lost / (lost + sum((1 - q) * f * k for q, f, k in zip(p, seen, kept))))


def always(n, cost):
    return [error(i, stream="other", cost=cost, always_hidden=True) for i in range(n)]


def test_errors_always_hidden_count_in_both_shares_and_the_rest_make_room():
    rest = many(400)
    dollars = sum(e.cost for e in rest)
    errors = rest + always(9, round(dollars * 0.08 / 9, 2))
    p = inj.hidden_chances(errors)
    assert p[400:] == [1.0] * 9 and sum(p[:400]) < sum(inj.hidden_chances(rest))
    assert shares(errors) == pytest.approx((0.30, 0.20), abs=1e-6)
    got = inj.draw(errors)[400:]
    assert all(f.never_detected and f.resolution == "undetected" and not f.detected for f in got)


@pytest.mark.parametrize("n, part", [(9, 0.30), (200, 0.01)])
def test_a_batch_whose_always_hidden_errors_pass_a_share_is_refused(n, part):
    """By dollars, then by count."""
    rest = many(400)
    with pytest.raises(ValueError, match="always hidden pass the row's share"):
        inj.draw(rest + always(n, round(part * sum(e.cost for e in rest) / n, 2)))
    with pytest.raises(ValueError, match="always hidden pass the row's share"):
        inj.draw(always(n, 100.0))


def test_small_errors_hide_more_than_large_ones():
    errors = sorted(many(200), key=lambda e: e.cost)
    p = inj.hidden_chances(errors)
    assert p == sorted(p, reverse=True) and p[0] > p[-1]


def test_errors_not_found_yet_leave_both_of_a6_07s_shares():
    late = [replace(e, occurred=date(2025, 10, 1), lag="post_audit") for e in many(1500)]
    errors = many(1500, error_type="other_type") + late
    fates = inj.draw(errors)
    assert sum(f.resolution is None for f in fates) > 500
    counted = [f for f in fates if f.resolution is not None]
    assert share((f.never_detected for f in counted), len(counted)) == pytest.approx(0.30, abs=0.03)


FOUND = date(2024, 3, 6)


def with_loads(n=300, cost=900.0) -> list[inj.Error]:
    """A batch in which `n` errors are always found on their day."""
    return many() + [error(i, error_type="load", cost=cost + i, always_found=FOUND) for i in range(n)]


def test_errors_always_found_stay_in_a6_07s_two_totals_and_are_never_hidden():
    """Owner queue 20261223-1500. Left out of the batch, the two shares hold on the rest and fall short of the whole."""
    errors = with_loads()
    p = inj.hidden_chances(errors)
    assert shares(errors, p) == pytest.approx((0.30, 0.20), abs=1e-6)
    assert set(p[N:]) == {0.0} and min(p[:N]) > 0
    left_out = inj.hidden_chances(errors[:N]) + [0.0] * 300
    assert shares(errors, left_out) != pytest.approx((0.30, 0.20), abs=1e-3)
    own_batch = inj.hidden_chances([replace(e, always_found=None) for e in errors])
    assert min(own_batch[N:]) > 0, "without the mark they hide like any other"


def test_one_batch_with_both_kinds_holds_both_shares_on_the_rest():
    """Always found and always hidden together: each keeps its own chance, and the rest make room for both."""
    rest = many()
    found = [error(i, error_type="load", cost=500.0 + i, always_found=FOUND) for i in range(200)]
    hidden = always(20, round(sum(e.cost for e in rest) * 0.05 / 20, 2))
    errors = hidden[:10] + rest + found + hidden[10:]
    p = inj.hidden_chances(errors)
    assert shares(errors, p) == pytest.approx((0.30, 0.20), abs=1e-6)
    assert {q for q, e in zip(p, errors) if e.always_found} == {0.0} and {q for q, e in zip(p, errors) if e.always_hidden} == {1.0}
    assert 0 < min(p[10:10 + N]) and min(p[10:10 + N]) < 1
    fates = inj.draw(errors)
    assert all(f.never_detected for f, e in zip(fates, errors) if e.always_hidden)
    assert {f.detected for f, e in zip(fates, errors) if e.always_found} == {FOUND}


def test_an_error_marked_always_found_and_always_hidden_is_refused():
    with pytest.raises(ValueError, match="always found and always hidden"):
        inj.draw(many(400) + [error(error_type="load", always_found=FOUND, always_hidden=True)])


def test_an_error_always_found_is_found_on_its_day_and_moves_no_other_errors_draws():
    errors = with_loads()
    fates = inj.draw(errors)
    assert {f.detected for f in fates[N:]} == {FOUND} and not any(f.never_detected for f in fates[N:])
    before = inj.draw([replace(e, always_found=None) for e in errors])
    both = [(a, b) for a, b in zip(before[:N], fates[:N]) if a.detected and b.detected]
    assert both and all(a == b for a, b in both)


def test_an_error_always_found_after_the_ledger_ends_is_not_found_yet():
    late = error(error_type="load", occurred=date(2025, 12, 30), always_found=date(2026, 1, 2))
    assert inj.found_by_the_end(late) == 0
    f = inj.draw(many() + [late])[-1]
    assert (f.never_detected, f.detected, f.resolution) == (False, None, None)


@pytest.mark.parametrize("n,cost", [(300, 9000.0), (9000, 1.0)])
def test_a_batch_the_always_found_carry_too_much_of_is_refused(n, cost):
    """Too many of its dollars, then too many of its errors."""
    with pytest.raises(ValueError, match="always found carry too much"):
        inj.hidden_chances(with_loads(n, cost))


def test_costs_too_alike_for_a6_07_are_refused():
    with pytest.raises(ValueError, match="too alike"):
        inj.draw([error(i) for i in range(50)])


def test_the_resolution_mix_is_a6_09s(drawn):
    """25 / 45 / 30 on errors that can be caught before they cost anything (ruling 20261223-0040, part 1)."""
    errors, fates = drawn
    assert all(map(inj.can_be_caught_first, errors))
    for resolution, want in c.A609_RESOLUTION.items():
        assert share((f.resolution == resolution for f in fates), N) == pytest.approx(want / 100, abs=0.03), resolution


NOT_FIRST = [{"stream": "item_setup"}, {"stream": "over_ship"}, *({"actor": a} for a in inj.PARTNER_ERRORS)]


@pytest.mark.parametrize("changes", NOT_FIRST)
def test_an_error_nobody_can_catch_first_is_never_corrected_first(monkeypatch, changes):
    """An item-setup error's first sign is its first charge, a partner's own error's the deduction. The rest of A6.09 stands: 30% are
    never found, and what would have been corrected in time is corrected after."""
    monkeypatch.setattr(inj, "STREAMS", ("item_setup", "over_ship", "test"))
    errors = many(**changes)
    seen = Counter(f.resolution for f in inj.draw(errors))
    assert set(seen) - {None} == {"corrected_after_consequence", "undetected"}        # None: not found by the window's end
    assert seen["undetected"] / N == pytest.approx(c.A609_RESOLUTION["undetected"] / 100, abs=0.03)
    monkeypatch.setattr(inj, "can_be_caught_first", lambda _e: True)             # the frame before the ruling
    assert "corrected" in {f.resolution for f in inj.draw(errors)}


def test_a_record_that_says_such_an_error_was_corrected_first_is_refused(monkeypatch):
    monkeypatch.setattr(inj, "STREAMS", ("item_setup", "over_ship", "test"))
    corrected = fate(resolution="corrected", cost_if_caught=0.40)
    inj.check_planted(error(), corrected, [])
    for changes in NOT_FIRST:
        with pytest.raises(ValueError, match="cannot be caught before"):
            inj.check_planted(error(**changes), corrected, [])


@pytest.mark.parametrize("kind", sorted(c.A610_LAG_DAYS))
def test_the_lag_has_a6_10s_median(kind):
    rng = Random(2)
    assert median(inj.lag_days(kind, rng.random()) for _ in range(20001)) == pytest.approx(c.A610_LAG_DAYS[kind], rel=0.06)


def test_the_lags_spread_is_a6_01s():
    # a median of 90 days with that spread leaves 20% past a year
    z = inj.NormalDist().cdf(inj.log(365 / 90) / inj.lag_spread())
    assert 1 - z == pytest.approx(0.20)


def test_who_finds_it_is_a6_30s_mix(drawn):
    found = [f.detected_by for f in drawn[1] if f.detected]
    for who, want in c.A630_DETECTED_BY.items():
        assert share((w == who for w in found), len(found)) == pytest.approx(want / 100, abs=0.03), who


def test_a_defect_comes_back_at_a6_17s_rate_inside_90_days(drawn):
    errors, fates = drawn
    could = [f for f in fates if f.detected and f.resolution != "corrected"]
    assert share((f.recurs_on is not None for f in could), len(could)) == pytest.approx(0.45, abs=0.04)
    assert all(1 <= (f.recurs_on - f.detected).days <= 90 for f in could if f.recurs_on)
    assert not any(f.recurs_on for f in fates if f not in could)


def test_nothing_is_found_or_comes_back_after_the_window():
    fates = inj.draw(many(occurred=date(2025, 12, 1)))
    assert all(d <= date(2025, 12, 31) for f in fates for d in (f.detected, f.recurs_on) if d)
    open_ones = [f for f in fates if f.resolution is None]
    assert open_ones and not any(f.never_detected or f.detected or f.detected_by for f in open_ones)


def test_keyed_quantities_are_a6_19s():
    rng = Random(3)
    got = [inj.keyed_quantity(1000, rng) for _ in range(6000)]
    for value, want in ((10000, 0.55), (2000, 0.25)):
        assert share((g == value for g in got), 6000) == pytest.approx(want, abs=0.02)
    assert share((g in (999, 1001) for g in got), 6000) == pytest.approx(0.20, abs=0.02)
    assert inj.cases_as_eaches(7, 6) == 42 and inj.cases_as_eaches(7, 24) == 168


def test_keyed_prices_are_a6_19s():
    rng = Random(4)
    got = [inj.keyed_price(4.0, 3.5, rng) for _ in range(6000)]
    assert share((slip == "decimal_shift" for slip, _ in got), 6000) == pytest.approx(0.30, abs=0.02)
    assert {p for slip, p in got if slip == "decimal_shift"} == {40.0, 0.4}
    assert {p for slip, p in got if slip == "tier_confusion"} == {3.5}


# ---------------------------------------------------------------- determinism
def test_the_same_errors_draw_the_same_fates(drawn):
    errors, fates = drawn
    assert inj.draw(errors) == fates


def test_an_errors_draws_do_not_depend_on_its_place(drawn):
    errors, fates = drawn
    assert inj.draw(errors[::-1])[::-1] == fates


def test_another_stream_draws_apart(drawn):
    errors, fates = drawn
    assert [f.detected for f in inj.draw([replace(e, stream="other") for e in errors])] != [f.detected for f in fates]


def test_the_run_seed_moves_the_draws(drawn, monkeypatch):
    errors, fates = drawn
    monkeypatch.setattr(c, "RUN_SEED", 1)
    assert inj.draw(errors) != fates


def test_the_draw_leaves_the_shared_random_stream_alone():
    import random
    random.seed(5)
    before = random.getstate()
    inj.draw(many(100))
    assert random.getstate() == before


def test_two_errors_that_would_share_a_fate_are_refused():
    with pytest.raises(ValueError, match="same fate"):
        inj.draw([error(1, cost=1), error(1, cost=900)])


def test_an_error_on_a_deduction_is_drawn_on_what_the_deduction_is_and_never_on_its_id():
    on = lambda i, **k: error(i, entity_type="deduction", actor="retailer", lag="duplicate_deduction", **k)  # noqa: E731
    assert inj.draw(many(50) + [on(1, drawn_on="what it is")])[-1] == inj.draw(many(50) + [on(2, drawn_on="what it is")])[-1]
    with pytest.raises(ValueError, match="never on its id"):
        inj.draw(many(50) + [on(1)])
    with pytest.raises(ValueError, match="same fate"):
        inj.draw(many(50) + [on(1, drawn_on="what it is"), on(2, drawn_on="what it is")])


# ---------------------------------------------------------------- the counterfactual columns
def test_every_fate_carries_the_three_columns_from_their_rows(drawn):
    rates = realism_bundle.load().constant("group10_floors", "A613_RATE")
    for f in drawn[1]:
        assert (f.preventable_by, f.cost_if_caught) in (("po_acknowledgment", 0.40), ("none", 1.0))
        assert f.benchmark_detection_rate == rates[f.preventable_by]
    assert share((f.preventable_by == "none" for f in drawn[1]), N) == pytest.approx(0.70, abs=0.03)   # A6.26's map


@pytest.mark.parametrize("actor,want", [("retailer", {"deduction_validation": 1}), ("distributor", {"deduction_validation": 1}),
                                        ("dtc_customer", {"none": 1})])
def test_the_bucket_picks_the_control(actor, want):
    assert inj.controls(error(actor=actor)) == want


@pytest.mark.parametrize("actor", ["cinderhaven_staff", "system", "supplier", "carrier"])
def test_the_companys_own_bucket_reads_a6_26s_map(actor):
    assert inj.controls(error(actor=actor)) == {"po_acknowledgment": 30, "none": 70}


def test_an_event_may_name_its_control():
    f = inj.draw([replace(e, control="item_setup_preflight") for e in many(50)])[0]
    assert (f.preventable_by, f.cost_if_caught, f.benchmark_detection_rate) == ("item_setup_preflight", 0.10, 0.90)


def test_a_partners_error_reads_a6_13s_deduction_validation_rate():
    f = inj.draw(many(50, actor="retailer", lag="duplicate_deduction"))[0]
    assert (f.preventable_by, f.cost_if_caught, f.benchmark_detection_rate) == ("deduction_validation", 0.15, 0.90)


#: Every pair of A6.26's map that A6.12 registers no ratio for. A stream that plants one stops until the row is ruled.
NO_RATIO = {("damaged_unsaleables", "receiving_audit"), ("spoilage_shortdated", "receiving_audit")}


def test_the_pairs_with_no_registered_ratio_are_refused_and_are_these():
    refused = set()
    for kind, weights in realism_bundle.load().constant("group10_floors", "A626_MAP").items():
        for control in weights:
            try:
                assert inj.caught_ratio(control, kind, "short_ship") >= 0.02
            except ValueError:
                refused.add((kind, control))
    assert refused == NO_RATIO


def test_a_caught_overage_costs_one_disputes_labor_but_for_units_keyed_as_cases():
    b = realism_bundle.load()
    want = b.constant("group9_ledger", "DISPUTE_HOURS") * b.constant("group11_compliance", "LOADED_HOURLY") / inj.floors("A1017_MEAN")["overage"]
    assert {inj.caught_ratio(c, "overage", "short_ship") for c in ("receiving_audit", "po_acknowledgment")} == {want}
    for kind, control in (("late_otif", "po_acknowledgment"), ("receiving_miscount", "receiving_audit")):
        assert inj.caught_ratio(control, kind, "asn_label") == pytest.approx(want * inj.floors("A1017_MEAN")["overage"] / inj.floors("A1017_MEAN")[kind])
    assert inj.caught_ratio("po_acknowledgment", "overage", "uom_keying") == inj.A612_CAUGHT["uom_at_acknowledgment"]


@pytest.mark.parametrize("hours", (0.0, 1000.0))
def test_a_labor_ratio_outside_a6_12s_floor_and_one_is_refused(monkeypatch, hours):
    b = realism_bundle.load().patched(("constant", "group9_ledger", "DISPUTE_HOURS"), hours)
    monkeypatch.setattr(inj.realism_bundle, "load", lambda: b)
    with pytest.raises(ValueError, match="outside A6.12's floor and 1"):
        inj.caught_ratio("receiving_audit", "overage", "short_ship")


def test_a_type_with_an_unregistered_ratio_is_refused_whatever_it_would_draw():
    with pytest.raises(ValueError, match="A6.12 registers no cost_if_caught"):
        inj.draw(many(20, deduction_type="damaged_unsaleables"))


# ---------------------------------------------------------------- the record
def fate(**changes) -> inj.Fate:
    base = dict(never_detected=False, detected=date(2024, 3, 11), detected_by="retailer",
                resolution="corrected_after_consequence", preventable_by="none", cost_if_caught=1.0,
                benchmark_detection_rate=0.0, recurs_on=None)
    return inj.Fate(**{**base, **changes})


HIDDEN = dict(never_detected=True, detected=None, detected_by=None, resolution="undetected")
OPEN = dict(detected=None, detected_by=None, resolution=None)
FULL = [inj.Consequence("raw.retailer_deductions", {"deduction_id": "D"}, 60.0),
        inj.Consequence("raw.retailer_chargebacks", {"chargeback_id": "C"}, 40.0)]


@pytest.mark.parametrize("changes", [{}, HIDDEN, OPEN, {"resolution": "disputed_lost"}, {"resolution": "written_off"},
                                     {"resolution": None}])
def test_a_consistent_record_passes(changes):
    inj.check_planted(error(), fate(**changes), FULL)


@pytest.mark.parametrize("changes,why", [
    ({"resolution": "undetected"}, "do not agree"),
    ({**HIDDEN, "resolution": None}, "do not agree"),
    ({**OPEN, "resolution": "written_off"}, "do not agree"),
    ({"never_detected": True}, "do not agree"),
    ({"detected": date(2024, 2, 1)}, "do not agree"),
    ({"detected": date(2026, 1, 1)}, "do not agree"),
    ({"detected_by": "nobody"}, "do not agree"),
    ({"preventable_by": None}, "all three"), ({"cost_if_caught": None}, "all three"),
    ({"benchmark_detection_rate": None}, "all three"),
])
def test_an_inconsistent_record_is_refused(changes, why):
    with pytest.raises(ValueError, match=why):
        inj.check_planted(error(), fate(**changes), FULL)


def test_consequences_add_up_to_the_cost_or_the_record_is_refused():
    with pytest.raises(ValueError, match="do not add up"):
        inj.check_planted(error(), fate(), FULL[:1])
    with pytest.raises(ValueError, match="orphan"):
        inj.check_planted(error(), fate(), [])


def test_an_error_corrected_in_time_costs_only_the_labor_of_catching_it():
    corrected = fate(resolution="corrected", cost_if_caught=0.40)
    assert inj.expected_cost(error(), corrected) == 40.0
    inj.check_planted(error(), corrected, [])
    with pytest.raises(ValueError, match="do not add up"):
        inj.check_planted(error(), corrected, FULL)


@pytest.mark.parametrize("changes", [{"stream": "nameless"}, {"actor": "nobody"}, {"cost_borne_by": "us"}, {"lag": "soon"},
                                     {"occurred": date(2026, 1, 1)}, {"cost": 0.0},
                                     {"always_found": date(2024, 2, 29)}])
def test_an_error_outside_the_frame_is_refused(changes):
    with pytest.raises(ValueError):
        inj.check_error(error(**changes))


# ---------------------------------------------------------------- the three worlds
@pytest.mark.parametrize("argv,world", [([], "final"), (["--skip-r7b"], "pre_corruption"),
                                        (["--skip-r7a", "--skip-r7b"], "pre_injection"),
                                        (["--skip-r7b", "--skip-r7a"], "pre_injection")])
def test_the_switches_name_the_world(argv, world):
    assert seed_all.world_from(argv) == world


def test_skipping_r7a_alone_is_refused_and_says_what_to_do(capsys):
    with pytest.raises(SystemExit) as stop:
        seed_all.world_from(["--skip-r7a"])
    assert stop.value.code == 2 and "Add --skip-r7b" in capsys.readouterr().err


def test_the_refusal_comes_before_anything_runs():
    import subprocess
    r = subprocess.run([sys.executable, "generation/seed_all.py", "--skip-r7a"], cwd=ROOT, capture_output=True, text=True,
                       env={**__import__("os").environ, "GITHUB_ACTIONS": "true",      # past pc_guard, to the switches' own refusal; no database there
                            "DATABASE_URL": "host=127.0.0.1 port=1 dbname=none user=none"})
    assert r.returncode == 2 and "Add --skip-r7b" in r.stderr and "Step" not in r.stdout


def test_the_harness_passes_the_same_switches():
    import harness
    assert {name: seed_all.world_from(argv) for name, argv in harness.WORLDS.items()} == {n: n for n in harness.WORLDS}


def test_the_pre_injection_world_refuses_a_planted_error(monkeypatch):
    assert inj.injecting()
    monkeypatch.setenv(inj.WORLD_VAR, "pre_corruption")
    assert inj.injecting()
    monkeypatch.setenv(inj.WORLD_VAR, "pre_injection")
    assert not inj.injecting()
    with pytest.raises(RuntimeError, match="plants no error"):
        inj.write(None, [(error(), fate(), FULL)])


def test_seed_all_names_the_world_before_it_does_anything(monkeypatch):
    import os
    monkeypatch.setenv(inj.WORLD_VAR, "final")
    seen = []

    def stop():
        seen.append(os.environ[inj.WORLD_VAR])
        raise seed_all.SeedError("stop")
    monkeypatch.setattr(seed_all, "coverage_gate", stop)
    with pytest.raises(seed_all.SeedError):
        seed_all.main("pre_injection")
    assert seen == ["pre_injection"]


def test_error_events_may_be_empty_only_until_the_last_step_is_on_or_in_a_world_with_no_errors(monkeypatch):
    assert inj.LEDGER_ON and not seed_all.world_leaves_empty("raw.error_events")
    monkeypatch.setattr(inj, "LEDGER_ON", False)
    assert seed_all.world_leaves_empty("raw.error_events")
    monkeypatch.setattr(inj, "LEDGER_ON", True)
    assert not seed_all.world_leaves_empty("raw.error_events")
    monkeypatch.setenv(inj.WORLD_VAR, "pre_injection")
    assert seed_all.world_leaves_empty("raw.error_events") and not seed_all.world_leaves_empty("raw.stores")
    assert "raw.error_events" not in seed_all.AWAITING_WRITER


# ---------------------------------------------------------------- the comparison of worlds
def test_the_world_comparison_names_what_differs():
    import three_worlds as w
    ab, abc = ("a", "b"), ("a", "b", "c")
    assert w.differences({"t": {ab: "1"}}, {"t": {ab: "1"}}) == []
    assert w.differences({"t": {ab: "1"}}, {"t": {ab: "2"}}) == ["t: rows differ"]
    assert w.differences({"t": {ab: "1"}}, {"t": {ab: "1", abc: "9"}}) == []       # a column was added
    assert w.differences({"t": {ab: "1", abc: "8"}}, {"t": {ab: "1", abc: "9"}}) == ["t: rows differ"]
    assert w.differences({"t": {ab: "1"}}, {}) == ["t: only in one world"]
