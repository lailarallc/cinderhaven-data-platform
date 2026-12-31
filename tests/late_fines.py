"""What late shipments cost on the built world, beside A10.11 (ruling 20261221-1500, conditions 11 and 12, for owner review).
PYTEST_DONT_REWRITE

A late load is fined on its account's published schedule (generation/seed_assessment.py; the owner, 2026-12-22: "schedules set the
dollars"): Walmart and Kroger at A6.22's 0.95, Regional's flat fee every time. So is a short load at Walmart, Costco, UNFI and KeHE, on what
did not ship. A6.22 names no chance for the last two, so they run at A10.11's own reading, every event (owner queue 20261223-1456).
"""
from __future__ import annotations

MILLION = 1_000_000
Y3 = 2  # contract: not a registry value -- the window's last year, counted from 0
#: by calendar year: the fines and the late deductions, both wholesale channels
SQL = """
    select y, sum(chargebacks) as chargebacks, sum(deductions) as deductions from (
        select extract(year from month)::int as y, amount as chargebacks, 0 as deductions
        from raw.retailer_chargebacks where reason in ('late_delivery', 'late_fee', 'short_case_fine')
        union all select extract(year from month)::int, amount, 0 from raw.distributor_chargebacks where reason = 'short_case_fine'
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
        return ("U11: a chance in A6.22 for the short-case fines and Regional's late fee, inside A10.11's "
                f"${registered(realism_bundle.load(), Y3):,.0f} of y3. Charged every time until a row names one (the close table)",)
    raise AttributeError(name)
