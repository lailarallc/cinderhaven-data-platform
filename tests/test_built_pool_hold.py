"""docs/sizing/built_pool_hold.py: the level it reads and the rate it hands the ledger. No ledger is run."""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "docs" / "sizing"))
import built_pool_hold as m  # noqa: E402


def test_the_ledgers_two_copies_of_the_rate_are_the_built_share_of_the_signed_one(monkeypatch):
    G, F = SimpleNamespace(OPDED=[0.045, 0.0525, 0.06]), SimpleNamespace(OPDED=[0.045, 0.0525, 0.06], _CACHE={"old": 1})
    monkeypatch.setattr(m.promo_cash, "setup", lambda: (G, F))
    monkeypatch.setattr(m.price_inversion_hold, "case", lambda job: list(F.OPDED))
    assert m.at(None, ("x", (), {})) == ([4.5, 5.25, 6.0], [0.045, 0.0525, 0.06]) and F._CACHE
    rate, seen = m.at((0.5, 0.8, 1.0), ("x", (), {}))
    assert rate == [2.25, 4.2, 6.0] and seen == pytest.approx([0.0225, 0.042, 0.06]) and G.OPDED == F.OPDED and not F._CACHE
    G.OPDED = [0.045, 0.05, 0.06]
    with pytest.raises(RuntimeError, match="disagree"):
        m.at((0.5, 0.8, 1.0), ("x", (), {}))


@pytest.mark.parametrize("text", ["77,80", "77,80,0", "77,80,101", "77,80,80,80"])
def test_a_level_that_is_not_three_shares_of_the_signed_pool_stops_it(text):
    with pytest.raises(SystemExit):
        m.levels(text)
    assert m.levels("77.4,79.9,100") == pytest.approx((0.774, 0.799, 1.0))
