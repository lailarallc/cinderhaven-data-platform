"""FREIGHT_BASE_RATE_PER_CWT is freight's shape only (owner, 2026-12-16: exempt): build_product_costs rescales the
weight-derived freight to A3.01's share of the cost sold, so the rate cancels out of every SKU's freight."""
from decimal import Decimal

import pytest

import seed_costing as sc

PRODUCTS = {
    "A": dict(case_pack_qty=12, case_weight_lbs=Decimal("18.0"), case_length_in=Decimal("12"), case_width_in=Decimal("9"),
              case_height_in=Decimal("6"), cogs_per_unit=Decimal("2.10"), landed_cost_per_unit=Decimal("2.40")),
    "B": dict(case_pack_qty=6, case_weight_lbs=Decimal("22.0"), case_length_in=Decimal("16"), case_width_in=Decimal("11"),
              case_height_in=Decimal("10"), cogs_per_unit=Decimal("3.30"), landed_cost_per_unit=Decimal("3.80")),
    "C": dict(case_pack_qty=12, case_weight_lbs=None, case_length_in=None, case_width_in=None, case_height_in=None,
              cogs_per_unit=Decimal("1.70"), landed_cost_per_unit=Decimal("1.95")),
}
SHIPPED = {"A": 9000, "B": 4000, "C": 2500}


def _freight(monkeypatch, rate):
    monkeypatch.setattr(sc, "FREIGHT_BASE_RATE_PER_CWT", rate)
    months = sc.window_months()
    cogs = {(s, m): p["cogs_per_unit"] for s, p in PRODUCTS.items() for m in months}
    ubm = {s: {m: n // len(months) for m in months} for s, n in SHIPPED.items()}
    _rows, _months, _units, freight = sc.build_product_costs(PRODUCTS, SHIPPED, ubm, [1.0, 1.0, 1.0], (0.07, 0.17), cogs)   # contract: not a registry value -- any layers
    return {(s, k): v[k] for s, v in freight.items() for k in ("per_unit", "penalty")}


@pytest.mark.parametrize("rate", [1.0, 50.0])   # contract: not a registry value -- any two rates
def test_the_freight_base_rate_cancels_out_of_every_skus_freight(monkeypatch, rate):
    base = _freight(monkeypatch, sc.FREIGHT_BASE_RATE_PER_CWT)
    other = _freight(monkeypatch, rate)
    assert other == pytest.approx(base, rel=1e-12), f"freight moved with the base rate: {base} -> {other}"


def test_overhead_is_a3_01s_share_of_each_sizes_own_cost_whatever_it_sells():
    """A slow size absorbed several times its own cost when overhead was spread inversely to volume."""
    months = sc.window_months()
    cogs = {(s, m): p["cogs_per_unit"] for s, p in PRODUCTS.items() for m in months}
    shipped = {"A": 90000, "B": 40, "C": 2500}
    ubm = {s: {m: n // len(months) for m in months} for s, n in shipped.items()}
    rows, *_ = sc.build_product_costs(PRODUCTS, shipped, ubm, [1.0, 1.0, 1.0], (0.07, 0.17), cogs)   # contract: not a registry value -- any layers
    assert {(r[0], r[8]) for r in rows} == {(s, round(float(p["cogs_per_unit"]) * 0.17, 4)) for s, p in PRODUCTS.items()}   # contract: not a registry value -- the layer above
