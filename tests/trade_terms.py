"""A4.14's 14% of all gross, across seeds (owner, 2026-12-21: a 17(a) cross-seed gate on the share). PYTEST_DONT_REWRITE

The share is recorded trade over all gross, over the whole window, both read as tests/trade_share.py reads them. Trade is
A11.29's card on what each account's orders invoiced, as those orders accrued it, paid or not (what is taken above it is A4.15's, tests/trade_share.py), and gross is what shipped, so which accounts' lines short at the
plant moves the share a little in every world. No one world can be held to the cent, which is why the share is judged
here; the card itself stays exact, row by row, in tests/acceptance/test_trade_on_the_card.py.

THE TOLERANCE RULE, written before any world was read with it: 17(a)'s, as invoiced_terms, plant_terms and po_terms. One
seed's share is recorded and never failed. The mean over a run's seeds sits within z sd / sqrt(n) of A4.14's registered
rate, two-sided at 0.05. The gate is a family of its own, so it widens no gate registered before it. No band is typed and
no factor is fitted: the width is the seeds' own spread. A share that misses is a finding, explained by
trade_share.terms, never a reason to move the centre.
"""
from __future__ import annotations

import trade_share

GATE = "a414_recorded_trade_share"
FAMILY = "trade"


def centres(bundle) -> dict[str, float]:
    return {GATE: float(trade_share.registry(bundle)["trade"])}


def share(w: dict) -> float:
    return float(trade_share.recorded(w) / trade_share.gross(w))


def measure(cur) -> dict[str, float]:
    """{gate: this world's share}. A world with no wholesale orders or no remittance is an error, never a pass."""
    def query(sql: str) -> list:
        cur.execute(sql)
        return cur.fetchall()
    w = trade_share.read(query)
    if not w["orders"] or not w["remittances"]:
        raise RuntimeError("A4.14's share needs wholesale orders and their remittances; this world has none")
    return {GATE: share(w)}
