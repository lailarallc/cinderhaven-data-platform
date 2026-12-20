"""The own site's checks on a planted world (tests/own_site.py): an honest one passes, and each fault fails its own arm."""
from __future__ import annotations

import sys
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import own_site as site  # noqa: E402
import realism_bundle  # noqa: E402
from seed_config import ALL_SKUS  # noqa: E402

EACH = 800      # sauce jars a year, split between the two orders, so whole units can sit on the shares


@pytest.fixture(scope="module")
def honest():
    """Two orders a year, one of each type, holding the whole catalogue; the targets are read off the world itself, so the
    plants below are the only faults. The registry's own targets are judged on the built world."""
    reg = site.registry(realism_bundle.load(), ALL_SKUS)
    orders, lines = {}, []
    for y in site.YEARS:
        for k in site.KINDS:
            i, listed = f"{y}-{k}", 0
            for s, share in sorted(reg["shares"][y].items()):
                year = round(share * EACH * 100 * reg["sauce"] / reg["msrp"][s])
                q = year // 2 if k == "subscription" else year - year // 2
                lines.append((i, s, q, reg["msrp"][s], q * reg["msrp"][s]))
                listed += q * reg["msrp"][s]
            off = listed * 15 // 100 if k == "subscription" else 0
            orders[i] = (y, k, listed - off, 795, 100, listed - off + 895, off)
    w = {"orders": orders, "lines": lines}
    reg = {**reg, "dollars": {o[:2]: Fraction(o[2]) for o in orders.values()}}
    rows = site._rows(w, lambda o: o[:2])
    return w, {**reg, "jars": {k: site.sauce_units(reg, rows[2024, k].items()) for k in site.KINDS}}


def arms(w, reg, y=2024) -> set[str]:
    """The arms a fault trips. Jars are judged on one year: the planted world's other years hold another mix."""
    return {n for n, bad in (("dollars", site.dollar_problems(w, reg)), ("identity", site.identity_problems(w)),
                             ("price", site.price_problems(w, reg)), ("units", site.unit_problems(w, reg)),
                             ("jars", [b for b in site.jar_problems(w, reg) if b.startswith(str(y))])) if bad}


def swap(w, n, line):
    return {**w, "lines": [*w["lines"][:n], line, *w["lines"][n + 1:]]}


def first(w, sku=None):
    return next((n, r) for n, r in enumerate(w["lines"]) if r[0] == "2024-one_time" and sku in (None, r[1]))


def test_an_honest_world_passes_every_arm(honest):
    assert arms(*honest) == set()


def test_the_registrys_targets_are_a8_01s_dollars_and_every_size_is_in_the_shares():
    reg = site.registry(realism_bundle.load(), ALL_SKUS)
    g9 = lambda n: realism_bundle.load().constant("group9_ledger", n)  # noqa: E731
    for t, y in enumerate(site.YEARS):
        assert sum(reg["dollars"][y, k] for k in site.KINDS) == Fraction(str(g9("own_site_dollars")(t))) * 100
        assert set(reg["shares"][y]) == {p["sku"] for p in ALL_SKUS} and abs(sum(reg["shares"][y].values()) - 1) < 1e-9


@pytest.mark.parametrize("cents", [1, -1])
def test_a_cent_moved_in_a_years_dollars_fails(honest, cents):
    w, reg = honest
    y, k, subtotal, ship, tax, total, off = w["orders"]["2024-one_time"]
    moved = {**w, "orders": {**w["orders"], "2024-one_time": (y, k, subtotal + cents, ship, tax, total + cents, off - cents)}}
    assert "dollars" in arms(moved, reg)


def test_dollars_read_with_shipping_and_tax_in_or_before_the_code_fail(honest):
    w, reg = honest
    gross = {i: (*o[:2], o[5], *o[3:]) for i, o in w["orders"].items()}
    before = {i: (*o[:2], o[2] + o[6], *o[3:]) for i, o in w["orders"].items()}
    assert site.dollar_problems({**w, "orders": gross}, reg) and site.dollar_problems({**w, "orders": before}, reg)


def test_an_order_outside_the_window_fails(honest):
    w, reg = honest
    late = {"orders": {**w["orders"], "late": (2026, "one_time", 899, 0, 0, 899, 0)}, "lines": w["lines"]}
    assert site.dollar_problems(late, reg)


def test_a_discount_hidden_in_the_price_fails_the_price_arm(honest):
    w, reg = honest
    n, (i, s, q, p, _v) = first(w)
    y, k, subtotal, ship, tax, total, off = w["orders"][i]
    hidden = swap({**w, "orders": {**w["orders"], i: (y, k, subtotal - q * 10, ship, tax, total - q * 10, off)}},
                  n, (i, s, q, p - 10, q * (p - 10)))
    assert "price" in arms(hidden, reg) and "identity" not in arms(hidden, reg)


@pytest.mark.parametrize("field", [2, 3, 4, 5, 6])
def test_a_cent_off_in_any_money_column_fails_the_identity(honest, field):
    w, _ = honest
    o = list(w["orders"]["2023-subscription"])
    o[field] += 1
    assert site.identity_problems({**w, "orders": {**w["orders"], "2023-subscription": tuple(o)}})


def test_an_order_with_no_line_and_a_line_off_its_price_fail(honest):
    w, _ = honest
    n, (i, s, q, p, v) = first(w)
    assert site.identity_problems(swap(w, n, (i, s, q, p, v + 1)))
    assert site.identity_problems({**w, "lines": [r for r in w["lines"] if r[0] != i]})


def test_one_jar_too_many_in_a_year_fails_the_jars_arm(honest):
    w, reg = honest
    n, (i, s, q, p, _v) = first(w, "CHP-AS-001-S")
    assert "jars" in arms(swap(w, n, (i, s, q + 1, p, (q + 1) * p)), reg)


def test_raw_units_read_as_jars_fail(honest):
    w, reg = honest
    raw = {**reg, "msrp": {s: reg["sauce"] for s in reg["msrp"]}}
    assert [b for b in site.jar_problems(w, raw) if b.startswith("2024")]


def test_only_twelve_ounce_sauces_sold_passes_the_jars_and_fails_the_units(honest):
    w, reg = honest
    jars = {k: round(v) for k, v in reg["jars"].items()}
    lines = [(i, "CHP-AS-001-S", jars[o[1]], reg["sauce"], jars[o[1]] * reg["sauce"]) for i, o in w["orders"].items()]
    got = {**w, "lines": lines}
    assert [b for b in site.jar_problems(got, reg) if b.startswith("2024")] == [] and site.unit_problems(got, reg)


def test_a_size_missing_or_one_size_heavy_fails_the_units(honest):
    w, reg = honest
    n, (i, s, q, p, _v) = first(w)
    assert "units" in arms({**w, "lines": [r for r in w["lines"] if r[1] != s]}, reg)
    assert "units" in arms(swap(w, n, (i, s, q + 5, p, (q + 5) * p)), reg)


def test_an_empty_world_fails():
    reg = site.registry(realism_bundle.load(), ALL_SKUS)
    w = {"orders": {}, "lines": []}
    assert site.dollar_problems(w, reg) and site.identity_problems(w) and site.jar_problems(w, reg) and site.unit_problems(w, reg)
