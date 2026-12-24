"""generation/seed_map_policy.py: A3.12's policy by size, and the own-site lines under it. No database."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generation"))
import seed_all  # noqa: E402
import seed_config as c  # noqa: E402
import seed_map_policy as m  # noqa: E402
import seed_own_site as own  # noqa: E402
from seed_ladder import cents  # noqa: E402

SIZES = [*c.ALL_SKUS, *c.LAUNCH_SKUS]
ROWS = m.policy()
JAR = next(p["sku"] for p in SIZES if (p["kind"], p["size_index"]) == ("sauce", 0))
PROMO = 674  # contract: A3.18's promo price in cents, planted here as the breach


def test_the_registered_jar_is_the_rows_own_price():
    assert next(price for sku, _, price in ROWS if sku == JAR) == 7.49       # contract: A3.12's printed price


def test_every_size_has_one_price_under_its_msrp_and_over_no_code():
    assert len({r[0] for r in ROWS}) == len(ROWS) == len(SIZES)
    for p, (sku, since, price) in zip(SIZES, ROWS):
        msrp = cents(p["msrp"])
        assert 0 < cents(price) < msrp and cents(price) % 100 == m.ENDING, sku
        assert since >= max(m.STARTS, p["available_from"]), sku
        for off in (own.WELCOME[1], own.WIN_BACK[1], own.SUBSCRIBE_OFF):
            assert own.paid(1, msrp, off) >= cents(price), f"{sku}: an ordinary code goes under the policy"


def test_a_promo_line_is_flagged_and_every_flag_has_its_order():
    lines = [("SO-1", JAR, date(2025, 4, 14), PROMO), ("SO-2", JAR, date(2025, 4, 14), PROMO), ("SO-3", JAR, date(2025, 4, 15), PROMO)]
    readings, violations = m.breaches(lines, ROWS)
    assert [(r[2], r[4], r[5], r[8]) for r in readings] == [(date(2025, 4, 14), 6.74, 7.49, True), (date(2025, 4, 15), 6.74, 7.49, True)]
    assert [(v[1], v[2]) for v in violations] == [("MPR-00001", "SO-1"), ("MPR-00001", "SO-2"), ("MPR-00002", "SO-3")]
    assert {len(r) for r in readings} == {len(m.READING_COLUMNS)} and {len(v) for v in violations} == {len(m.VIOLATION_COLUMNS)}


@pytest.mark.parametrize("day, paid", [(date(2024, 12, 31), PROMO), (date(2025, 4, 14), 749), (date(2025, 4, 14), 764)])
def test_nothing_is_flagged_before_the_policy_or_at_its_price(day, paid):
    assert m.breaches([("SO-1", JAR, day, paid)], ROWS) == ([], [])


def test_the_flags_still_wait_for_their_writer_and_the_policy_does_not():
    assert {"raw.map_policy", "raw.map_price_monitor", "raw.map_violations"} & set(seed_all.AWAITING_WRITER) == {"raw.map_price_monitor", "raw.map_violations"}


def test_a_promos_readings_are_numbered_among_the_listings_and_its_flags_follow():
    from decimal import Decimal
    others = [(f"MPR-{i:05d}", JAR, day, "3p_vs_dtc", Decimal("7.60"), Decimal("8.99"), f"LST-{i}", None, True)      # as the database gives them back
              for i, day in enumerate((date(2025, 4, 12), date(2025, 4, 19)), 1)]
    lines = [("SO-1", JAR, date(2025, 4, 14), PROMO), ("SO-2", JAR, date(2025, 4, 21), PROMO)]
    rows, flags = m.together(others, *m.breaches(lines, ROWS))
    assert [r[0] for r in rows] == [f"MPR-{i:05d}" for i in range(1, 5)] and [r[3] for r in rows] == ["3p_vs_dtc", "dtc_vs_map"] * 2
    assert [(v[0], v[1], v[2]) for v in flags] == [("MPV-00001", "MPR-00002", "SO-1"), ("MPV-00002", "MPR-00004", "SO-2")]


@pytest.mark.db
def test_the_built_policy_is_the_registered_one(db):
    with db.cursor() as cur:
        cur.execute("SELECT sku, effective_date, map_price::float FROM raw.map_policy ORDER BY 1")
        got = cur.fetchall()
    db.rollback()
    assert got == sorted(ROWS)
