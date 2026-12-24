"""A4.19's remittance residual on payments in hand (plan U11 slice 10). PYTEST_DONT_REWRITE

The row: 2% of remittance gross, +/-0.5 points; the owner put it inside A4.01's pool (spec DECISIONS, 2026-11-30). So, each payment on its own:
- its residual is no less than nothing and never more than its own operational dollars, the lines it is a part of;
- it is no less than its lines that arrived with no type, `other` among them (owner queue 20261224-1230): the three stages nest;
- it is no more than the top of the band on the payment's gross, unless those lines alone come to more, and then it is they; and no less than the
  bottom, unless the payment has too few operational dollars to reach it. Nothing is owed by another payment for it.
And all payments together sit inside the band. An allowance is the half cent a stored figure rounds to, and no more.

tests/test_remittance_residual.py holds the seeders to it. A message names the payment and the fault, never dollars.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction

import yaml

import realism_bundle

HALF_CENT = Fraction(1, 200)  # contract: not a registry value -- a dollar figure stored to the cent


@dataclass(frozen=True)
class Payment:
    """`operational`: the $ of its lines inside A4.01's pool, the residual's part of them included."""
    id: str
    gross: Fraction
    operational: Fraction
    residual: Fraction
    untyped: Fraction = Fraction(0)     # of `operational`: the lines that arrived with no type


def band() -> tuple[Fraction, Fraction]:
    """The row's own words, as shares of gross: (bottom, top)."""
    rows = yaml.safe_load((realism_bundle.VENDOR / "anchors.yml").read_text(encoding="utf-8"))
    said = next(" ".join(r["value"].split()) for r in rows if r["anchor_id"] == "A4.19")
    middle, room = re.match(r"Remittance residual target ([\d.]+)% of REMITTANCE GROSS AMOUNT .*?tolerance \+/-([\d.]+) pts", said).groups()
    return (Fraction(middle) - Fraction(room)) / 100, (Fraction(middle) + Fraction(room)) / 100


def problems(payments: Iterable[Payment], ends: tuple[Fraction, Fraction]) -> list[str]:
    payments, (low, high) = list(payments), ends
    if not payments:
        return ["no payment was read"]
    bad = []
    for p in payments:
        if p.residual < 0:
            bad.append(f"{p.id}: a residual under nothing")
        if p.residual > p.operational:
            bad.append(f"{p.id}: more residual than its operational dollars")
        if 0 <= p.residual < p.untyped:
            bad.append(f"{p.id}: less than its lines that arrived with no type")
        if p.residual > high * p.gross + HALF_CENT and p.residual > p.untyped:
            bad.append(f"{p.id}: over the band")
        if p.residual < low * p.gross - HALF_CENT and p.operational >= low * p.gross:
            bad.append(f"{p.id}: under the band, with the dollars to reach it")
    total, gross = sum(p.residual for p in payments), sum(p.gross for p in payments)
    if not low * gross <= total <= high * gross:
        bad.append("all payments together: outside the band")
    return bad
