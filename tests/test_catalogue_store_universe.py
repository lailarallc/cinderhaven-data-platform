"""U9 origin-R5: the store universe is A7.04's door plan, authorized at A7.26's per-door counts (database tier).

Reads the harness's rebuilt world at run seed 0. The door plan and the counts are group 10's, read through the
bundle; every comparison is exact. The void seeder's planted authorizations (the Kroger cluster, the scatter) sit
on top of the plan: a banner's plan is its assortment, so a plant is a size outside it.
"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

pytestmark = pytest.mark.db

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))

import realism_bundle  # noqa: E402
import seed_config as c  # noqa: E402

B = realism_bundle.load()
DOORS = B.constant("group10_floors", "A704_DOORS")
AUTH = B.constant("group10_floors", "AUTH_ALL")
YEAR_END = [date(c.WINDOW_START.year + t, 12, 31) for t in range(3)]


@pytest.fixture
def cur(db):
    k = db.cursor()
    yield k
    db.rollback()
    k.close()


def _banner(retailer_id):
    return c.RETAILER_BANNER[retailer_id] if retailer_id else "independents"


def test_authorized_doors_by_banner_and_year_are_a704s_plan(cur):
    cur.execute("SELECT s.retailer_id, d.store_id, min(d.authorized_date) FROM raw.distribution_log d "
                "JOIN raw.stores s USING (store_id) GROUP BY 1, 2")
    got = {}
    for rid, _store, first in cur.fetchall():
        for t in range(3):
            if first <= YEAR_END[t]:
                got[(_banner(rid), t)] = got.get((_banner(rid), t), 0) + 1
    want = {(b, t): n for b, v in DOORS.items() for t, n in enumerate(v) if n}
    assert got == want


def test_every_store_is_one_of_a704s_doors(cur):
    cur.execute("SELECT retailer_id, count(*) FROM raw.stores GROUP BY 1")
    assert {_banner(r): n for r, n in cur.fetchall()} == {b: v[2] for b, v in DOORS.items()}


def test_a_distributor_served_door_carries_a_distributor_and_no_retailer(cur):
    cur.execute("SELECT count(*) FILTER (WHERE retailer_id IS NULL AND distributor_id IS NOT NULL), "
                "count(*) FILTER (WHERE retailer_id IS NOT NULL AND distributor_id IS NULL), count(*) "
                "FROM raw.stores")
    independents, banner, total = cur.fetchone()
    assert independents == DOORS["independents"][2]
    assert independents + banner == total


def test_authorized_skus_per_door_are_a726s_counts_at_each_year_end(cur):
    """A banner door's plan is its banner's assortment; the void seeder's plants are sizes outside it."""
    cur.execute("SELECT s.retailer_id, d.store_id, d.sku, d.authorized_date FROM raw.distribution_log d "
                "JOIN raw.stores s USING (store_id)")
    per = {}
    for rid, store, sku, when in cur.fetchall():
        b = _banner(rid)
        if b != "independents" and sku not in c.BANNER_ASSORTMENT[b]:
            continue
        per.setdefault((b, store), []).append(when)
    bad = []
    for (b, store), dates in per.items():
        for t in range(3):
            n = sum(1 for w in dates if w <= YEAR_END[t])
            if n and n != AUTH[b][t]:
                bad.append((b, store, t + 1, n, AUTH[b][t]))
    assert not bad, f"{len(bad)} door-years off A7.26, e.g. {bad[:5]}"


def test_a722s_east_share_by_year(cur):
    cur.execute("SELECT s.state, min(d.authorized_date) FROM raw.distribution_log d JOIN raw.stores s "
                "USING (store_id) GROUP BY d.store_id, s.state")
    rows = cur.fetchall()
    for t in range(3):
        live = [st for st, first in rows if first <= YEAR_END[t]]
        east = sum(1 for st in live if st not in c.WEST_OF_MISSISSIPPI)
        assert round(east / len(live), 2) == round(c.EAST_SHARE[t], 2), t + 1


def test_a703s_velocity_is_the_measured_mean_per_live_door_sku_week(cur):
    """Door Math's measure (c), read as A7.03 registers it (owner, 2026-12-05): units over MEASURED live
    door-SKU-weeks, Costco out and the independents at A7.28's 0.60 on both sides, so the per-door mean of the
    measured doors. Door Math's own divisor, selling pairs, leaves out the zero weeks and reads higher. Before the
    void re-plant the identity holds to the Poisson and week noise of a seed: within 2% a year."""
    ident = B.constant("group10_floors", "scan_identity")()
    w = B.constant("group10_floors", "A728_DISTRIBUTOR_REPORTING")
    cur.execute("SELECT extract(year FROM sd.week_ending)::int, s.retailer_id IS NULL, sum(sd.units_sold), count(*) "
                "FROM raw.scan_data sd JOIN raw.stores s USING (store_id) "
                "WHERE s.retailer_id IS DISTINCT FROM 'RET-COSTCO' GROUP BY 1, 2")
    acc = {}
    for year, indep, units, rows in cur.fetchall():
        k = w if indep else 1.0
        u, n = acc.get(year, (0.0, 0.0))
        acc[year] = (u + k * float(units), n + k * rows)
    for t in range(3):
        u, n = acc[c.WINDOW_START.year + t]
        assert abs(u / n / ident[t]["upw"] - 1) < 0.02, (t + 1, u / n, ident[t]["upw"])
