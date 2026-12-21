"""What late shipments cost on the built world, beside A10.11 (ruling 20261221-1500, conditions 11 and 12, for owner review).
PYTEST_DONT_REWRITE

On-time now runs at A5.11's, so late shipments are as many as the registry says, while what each costs is still the typed
assessment constants. A10.11 derives the late and OTIF fines at the registered schedules. U11 replaces the constants with
A6.22's; until then the overshoot is named here and printed in the slice table, and the constants are not tuned to it.
"""
from __future__ import annotations

MILLION = 1_000_000
Y3 = 2  # contract: not a registry value -- the window's last year, counted from 0
#: by calendar year: the late chargebacks and the late deductions, both wholesale channels
SQL = """
    select y, sum(chargebacks) as chargebacks, sum(deductions) as deductions from (
        select extract(year from month)::int as y, amount as chargebacks, 0 as deductions
        from raw.retailer_chargebacks where reason = 'late_delivery'
        union all select extract(year from month)::int, amount, 0 from raw.distributor_chargebacks where reason = 'late_delivery'
        union all select extract(year from deduction_date)::int, 0, amount
        from raw.retailer_deductions where deduction_type = 'late_otif'
        union all select extract(year from deduction_date)::int, 0, amount
        from raw.distributor_deductions where deduction_type = 'late_otif') x
    group by 1 order by 1"""


def registered(bundle, t: int) -> float:
    """A10.11's late and OTIF fines in window year t, $, summed over its accounts. It prints y3."""
    return sum(bundle.constant("group10_floors", "fines")(t).values()) * MILLION


def __getattr__(name: str):
    if name == "OWED":                          # tests/acceptance/test_expected_red.py reads every suite's list by name
        import realism_bundle
        return ("U11: A6.22's fines for late shipments. The typed late constants, at A5.11's on-time, charge more than A10.11's "
                f"${registered(realism_bundle.load(), Y3):,.0f} of y3",)
    raise AttributeError(name)
