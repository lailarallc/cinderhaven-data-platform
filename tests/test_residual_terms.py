"""The residual's checks (tests/residual_terms.py) on made-up payments, each with a planted fault. PYTEST_DONT_REWRITE"""
from __future__ import annotations

from dataclasses import replace
from fractions import Fraction

import pytest

import residual_terms as rt

BAND = rt.band()


def pay(i, residual, operational=4000, gross=100_000) -> rt.Payment:
    return rt.Payment(f"R-{i}", *(Fraction(str(x)) for x in (gross, operational, residual)))


def floored(i, residual, untyped, **k) -> rt.Payment:
    return replace(pay(i, residual, **k), untyped=Fraction(str(untyped)))


GOOD = [pay(1, 1500), pay(2, 2400), pay(3, 2500), pay(4, 2100, 2100), pay(5, 900, 900), pay(6, 0, 0), pay(7, 2400)]


def faults(payments) -> set[str]:
    return set(rt.problems(payments, BAND))


def test_the_band_is_the_rows():
    assert BAND == (Fraction(15, 1000), Fraction(25, 1000))


def test_both_ends_and_a_payment_with_too_few_dollars_pass():
    assert faults(GOOD) == set()


@pytest.mark.parametrize("at, change, said", [
    (0, {"residual": Fraction(1499)}, "R-1: under the band, with the dollars to reach it"),
    (2, {"residual": Fraction(2501)}, "R-3: over the band"),
    (3, {"residual": Fraction(2101)}, "R-4: more residual than its operational dollars"),
    (4, {"residual": Fraction(901)}, "R-5: more residual than its operational dollars"),
    (5, {"residual": Fraction(1, 100)}, "R-6: more residual than its operational dollars"),
    (4, {"residual": Fraction(-1)}, "R-5: a residual under nothing"),
])
def test_a_payment_with_one_fault_fails_for_it_alone(at, change, said):
    assert faults([replace(p, **change) if i == at else p for i, p in enumerate(GOOD)]) == {said}


def test_the_untyped_lines_are_a_floor_and_the_only_way_over_the_band():
    others = [pay(i, 1600) for i in range(4, 9)]
    assert faults([floored(1, 3000, 3000), floored(2, 2000, 1999), *others]) == set()
    assert faults([floored(1, 2999, 3000), *others]) == {"R-1: less than its lines that arrived with no type"}
    assert faults([floored(1, 3001, 3000), *others]) == {"R-1: over the band"}


def test_a_stored_cent_is_no_fault_at_either_end():
    gross = Fraction("33333.33")            # 1.5% is 499.99995 and 2.5% is 833.33325
    assert faults([pay(1, "500.00", gross=gross), pay(2, "833.33", gross=gross)]) == set()
    assert faults([pay(1, "499.99", gross=gross), pay(2, "833.33", gross=gross)]) == {"R-1: under the band, with the dollars to reach it"}
    assert faults([pay(1, "500.00", gross=gross), pay(2, "833.34", gross=gross)]) == {"R-2: over the band"}


def test_a_shortfall_made_up_on_another_payment_fails():
    short = pay(1, 500, 500)
    assert faults([short, pay(2, 2000), pay(3, 2500)]) == set()
    assert faults([short, pay(2, 3500), pay(3, 2500)]) == {"R-2: over the band"}


def test_too_many_small_payments_leave_the_whole_outside_the_band():
    small = [pay(i, 300, 300) for i in range(3)]
    assert faults([*small, pay(9, 2000)]) == {"all payments together: outside the band"}


def test_the_old_draw_on_the_known_lines_fails():
    """r / (1 - r) of trade and operational lines, r at 2%: about a third of a point of gross."""
    old = [pay(i, round((14_000 + 4_000) * .02 / .98, 2)) for i in range(4)]
    assert faults(old) == {*(f"R-{i}: under the band, with the dollars to reach it" for i in range(4)), "all payments together: outside the band"}


def test_nothing_read_is_a_fault_and_no_message_gives_dollars():
    assert faults([]) == {"no payment was read"}
    wrong = [replace(p, residual=Fraction("7361.92")) for p in GOOD]
    assert faults(wrong) and not any("7361" in b or "$" in b for b in faults(wrong))
