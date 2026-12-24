"""docs/sizing/receiving_split.py on made-up orders, and its figures against A6.21's words. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace as Made

import pytest
import yaml

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / d) for d in ("generation", "docs/sizing")]
import realism_bundle  # noqa: E402
import receiving_split as sized  # noqa: E402
import seed_assessment  # noqa: E402
import seed_plant_stockouts  # noqa: E402


def test_the_split_is_the_rows_and_its_miscount_is_a6_04s():
    rows = yaml.safe_load((realism_bundle.VENDOR / "anchors.yml").read_text(encoding="utf-8"))
    said = next(" ".join(r["value"].split()) for r in rows if r["anchor_id"] == "A6.21")
    a = sized.A621
    for words in (f"{100 * a['any']}% of receipts differ", f"retailer miscount {100 * a['miscount']:.0f}%", f"genuine short {100 * a['short']:.0f}%",
                  f"over-ship {100 * a['over']:.0f}%"):
        assert words in said
    assert a["miscount"] + a["short"] + a["over"] == pytest.approx(1)            # so it has no share for a line refused on quality
    assert a["any"] * a["miscount"] == pytest.approx(seed_assessment.A604_MISCOUNT["retailer"])


def test_a_line_is_priced_at_its_own_rate_and_a_cancelled_or_distributor_line_is_not(monkeypatch):
    monkeypatch.setattr(seed_plant_stockouts, "out", lambda sku, day: False)
    ln = lambda cancelled=False: Made(sku="A", planned=100, price=500, cancelled=cancelled)  # noqa: E731
    po = lambda *lines: Made(day=date(2024, 3, 1), arrives=date(2024, 3, 9), cancel=None, lines=list(lines))  # noqa: E731
    got = sized.expected([("Walmart", True, po(ln(), ln(True))), ("UNFI", False, po(ln()))])
    assert got["lines received"] == [0, 1, 0]
    assert got["lines refused"][1] == pytest.approx(.006 * .20)
    assert got["units refused"][1] == pytest.approx(.006 * .20 * 25.5, rel=.03)     # 10 to 40% of 100, rounded up
    assert got["fines, $"][1] == pytest.approx(.006 * .20 * .26 * 1.2 * 5 * 25.5, rel=.03)
