"""generation/deduction_solve.py's checks, each proven able to fail, on made-up events (plan U11, A6.22). No database."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import deduction_solve as ds  # noqa: E402
import realism_bundle  # noqa: E402
import seed_deductions as sd  # noqa: E402
from seed_config import A622_START  # noqa: E402

SIGNED = realism_bundle.load()
#: A4.32 as it stood before 2026-12-28, when every part carried dollars: the made-up weights that let each trigger be broken here. On the signed
#: weights pricing_error has no Cinderhaven-caused part (the last test).
B = SIGNED.patched(("constant", "group10_floors", "A432_WEIGHTS"), {
    "short_ship": (5, 45, 50), "late_otif": (3, 57, 40), "damaged_unsaleables": (8, 22, 70), "spoilage_shortdated": (5, 40, 55),
    "receiving_miscount": (40, 20, 40), "label_pallet_asn": (3, 67, 30), "pricing_error": (35, 40, 25), "post_audit": (25, 25, 50),
    "overage": (20, 60, 20), "other": (10, 15, 75)})
G10 = lambda n: B.constant("group10_floors", n)  # noqa: E731
INVOICED = [32_500_000.37, 40_624_999.91, 46_718_750.13]     # made up, near A1.03's gross on every channel, with cents
YEARS = (2023, 2024, 2025)


def pool_cents(t):
    """Buckets 1 and 2 of A4.01's pool in year t, worked here without the module, in whole hundredths of a percent."""
    points = sum(share * sum(G10("A432_WEIGHTS")[k][:2]) for k, share in G10("A405_SHARE").items())
    return round(INVOICED[t] * 100 * G10("OPDED")[t] * points / 10_000)


def at(move=0.0):
    """Events that make every trigger solve to its starting value plus `move`; a part's two triggers share it equally."""
    need, out = ds.needed(INVOICED, B), {}
    for part, triggers in ds.TRIGGERS.items():
        together = sum(A622_START[k] + move for k in triggers)
        for k in triggers:
            out[k] = [n[part] / 100 / G10("A1017_MEAN")[part[0]] / together for n in need]
    return out


def test_the_parts_close_to_the_pool_to_the_cent():
    for t, parts in enumerate(ds.needed(INVOICED, B)):
        assert sum(parts.values()) == pool_cents(t), YEARS[t]
        assert set(parts) == {(k, bucket) for k in G10("A405_SHARE") for bucket in (1, 2)}


def test_the_pool_moves_with_a4_01():
    more = B.patched(("constant", "group10_floors", "OPDED"), [r + 0.0001 for r in G10("OPDED")])
    assert all(sum(p.values()) != pool_cents(t) for t, p in enumerate(ds.needed(INVOICED, more)))


def test_probability_times_events_times_amount_is_the_dollars():
    for r in ds.solve(at(), INVOICED, B):
        if r.triggered:
            carried = sum(r.probability[k] * n for k, n in r.events.items()) * G10("A1017_MEAN")[r.kind]
            assert round(carried, 2) == round(r.dollars, 2), (r.kind, r.year)


def test_events_at_the_starting_values_solve_to_them():
    rows = ds.solve(at(), INVOICED, B)
    got = {(k, r.year): p for r in rows for k, p in r.probability.items()}
    assert got == {(k, y): pytest.approx(A622_START[k]) for ks in ds.TRIGGERS.values() for k in ks for y in YEARS}


@pytest.mark.parametrize("move", [-0.149, 0.049])            # 0.95 + 0.049 is still a probability
def test_a_move_inside_the_bound_solves(move):
    assert ds.solve(at(move), INVOICED, B)


@pytest.mark.parametrize("part, trigger", [(p, k) for p, ks in ds.TRIGGERS.items() for k in ks])
@pytest.mark.parametrize("times", [0.2, 5])
def test_an_event_rate_outside_the_bound_stops_with_its_type_and_year_named(part, trigger, times):
    events = at()
    for k in ds.TRIGGERS[part]:
        events[k][1] *= times
    with pytest.raises(ds.OutsideBound) as stop:
        ds.solve(events, INVOICED, B)
    assert len(stop.value.problems) == 1
    assert stop.value.problems[0].startswith(f"{part[0]} (bucket {part[1]}) 2024: ") and trigger in str(stop.value)


def test_every_type_and_year_outside_is_named_not_just_the_first():
    events = {k: [n * 5 for n in v] for k, v in at().items()}
    with pytest.raises(ds.OutsideBound) as stop:
        ds.solve(events, INVOICED, B)
    assert len(stop.value.problems) == len(ds.TRIGGERS) * len(YEARS)


def test_a_value_above_one_is_no_probability_though_the_bound_reaches_it():
    events = at()
    events["late_shipment"] = [n * 0.95 / 1.02 for n in events["late_shipment"]]    # 1.02, within 0.15 of 0.95
    with pytest.raises(ds.OutsideBound, match="late_shipment solves to 1.020, allowed 0.80 to 1.00"):
        ds.solve(events, INVOICED, B)


def test_a_type_with_no_event_stops():
    events = at()
    del events["miscount"]
    with pytest.raises(ds.OutsideBound, match="receiving_miscount .bucket 1. 2023: .* no trigger event"):
        ds.solve(events, INVOICED, B)


def test_the_plants_short_ships_are_held_not_solved_twice():
    """seed_deductions.in_pool already carries bucket 2's short_ship part, to the cent; the solve refuses its events."""
    rows = [(date(y, 6, 1), 100.0 + i) for y in YEARS for i in range(5)]
    carried = sd.in_pool(rows, dict(zip(YEARS, INVOICED)), B)
    for r in ds.solve(at(), INVOICED, B):
        if (r.kind, r.bucket) in ds.HELD:
            plant = sum(v for (d, _), v in zip(rows, carried) if d.year == r.year)
            assert r.dollars == pytest.approx(plant, abs=0.011) and not r.probability
    with pytest.raises(KeyError, match="short_line"):
        ds.solve(at() | {"short_line": [1, 1, 1]}, INVOICED, B)


def test_parts_with_no_trigger_come_back_with_their_dollars():
    left = {(r.kind, r.bucket) for r in ds.solve(at(), INVOICED, B) if not r.triggered and (r.kind, r.bucket) not in ds.HELD}
    assert {k for k, _ in left} >= {"spoilage_shortdated", "post_audit", "overage", "other"}
    assert ("receiving_miscount", 2) in left and ("pricing_error", 1) in left
    assert all(r.dollars > 0 for r in ds.solve(at(), INVOICED, B))


def test_on_the_signed_weights_a_part_with_no_dollars_solves_nothing_and_stops_nothing():
    """A4.32 as signed 2026-12-29: no pricing_error dollar is Cinderhaven's, so its trigger is left with no event to carry; the others still solve."""
    weights = SIGNED.constant("group10_floors", "A432_WEIGHTS")
    empty = {part for part in ds.TRIGGERS if not weights[part[0]][part[1] - 1]}
    assert empty == {("pricing_error", 2)}
    events = {}
    for part, triggers in ds.TRIGGERS.items():
        for k in triggers:
            events[k] = [n[part] / 100 / SIGNED.constant("group10_floors", "A1017_MEAN")[part[0]] / sum(A622_START[x] for x in triggers)
                         for n in ds.needed(INVOICED, SIGNED)]
    rows = ds.solve(events, INVOICED, SIGNED)
    assert all(r.dollars == 0 and not r.probability for r in rows if (r.kind, r.bucket) in empty)
    assert all(r.dollars > 0 and r.probability for r in rows if r.triggered and (r.kind, r.bucket) not in empty)
