"""Late filings on the built world, and the planted ones that must fail (tests/late_filings.py). PYTEST_DONT_REWRITE"""
from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

import late_filings as lf

ANCHORS = Path(__file__).resolve().parents[2] / "vendor" / "realism" / "anchors.yml"


@pytest.fixture(scope="module")
def window():
    rows = yaml.safe_load(ANCHORS.read_text(encoding="utf-8"))
    return lf.windows(next(r["value"] for r in rows if r["anchor_id"] == "A4.10"))


def _row(acct, days, late, outcome="lost", recovered=0, hours=1.5):
    d = date(2024, 3, 1)
    return ("D1", acct, d + timedelta(days=days), d, late, outcome, recovered, hours, 100, "weak")


def test_the_rows_windows_are_the_ones_the_generator_files_by(window):
    import seed_config
    assert window == seed_config.DISPUTE_WINDOW_DAYS


def test_an_honest_world_passes_and_one_with_no_late_filing_fails(window):
    good = [_row("RET-WALMART", window["RET-WALMART"], False, "won", 100), _row("RET-WALMART", window["RET-WALMART"] + 1, True),
            _row("RET-COSTCO", 500, False, "won", 100)]
    assert lf.problems(good, window) == []
    assert lf.problems(good[:1], window) == ["no filing ran late in this world"]


@pytest.mark.parametrize("planted", [
    ("past", True, "lost", 1, 1.5), ("past", True, "won", 0, 1.5), ("past", True, "lost", 0, 0),
    ("inside", True, "lost", 0, 1.5), ("past", False, "lost", 0, 1.5)],
    ids=["recovers a dollar", "won", "no labor", "in time but flagged late", "late but not flagged"])
def test_a_planted_filing_fails(window, planted):
    where, *rest = planted
    days = window["RET-WALMART"] + (1 if where == "past" else 0)
    honest = _row("RET-WALMART", window["RET-WALMART"] + 1, True)
    assert lf.problems([honest], window) == [] != lf.problems([honest, _row("RET-WALMART", days, *rest)], window)


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_every_late_filing_is_late_by_its_dates_and_is_lost(db, window):
    with db.cursor() as cur:
        cur.execute(lf.SQL)
        bad = lf.problems(cur.fetchall(), window)
    assert bad == [], f"{len(bad)}; first: " + "; ".join(bad[:3])


@pytest.mark.db
@pytest.mark.world("pre_injection")
def test_a_retailer_deductions_deadline_is_its_accounts_window(db, window):
    with db.cursor() as cur:
        cur.execute("select retailer_id, dispute_deadline - deduction_date, count(*) from raw.retailer_deductions "
                    "where deduction_type <> 'slotting' group by 1, 2")
        rows = cur.fetchall()
    assert rows and {(a, d) for a, d, _ in rows} == {(a, window.get(a)) for a, _, _ in rows}
