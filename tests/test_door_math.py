"""U9 R5 part 2: Door Math's measures (a) and (b), and the void re-plant they rest on (database tier, run seed 0).

A7.32 is tested as a cross-seed mean per year under 17(a) in the 30-seed run (tests/seed_runs.py); at one seed the
database tier holds the void rate exactly and the share within a seed's own spread. A7.33 is a count, tested hard
at every seed. The measures are tests/door_math.py's.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.db

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))
sys.path.insert(0, str(ROOT / "tests"))

import door_math  # noqa: E402
import seed_config as c  # noqa: E402
import seed_void_patterns as v  # noqa: E402
from seed_scan_data import get_week_endings  # noqa: E402

#: one seed's A7.32 share against the row's centre: the episode part's binomial spread over a year's quarters is
#: under 0.0005 a year at seed 0; a seed further off than 0.003 is a mechanism off the row, not a draw
SEED_TOLERANCE = 0.003


@pytest.fixture
def cur(db):
    k = db.cursor()
    yield k
    db.rollback()
    k.close()


@pytest.fixture
def never(cur):
    return v.never_stocked(*v.authorized_pairs(cur))


def test_never_stocked_pairs_are_a714s_void_rate_in_every_years_cohort_and_have_no_scan_rows(cur, never):
    pairs, _stores = v.authorized_pairs(cur)
    cohort = {}
    for sku, store, first, gone in pairs:
        cohort.setdefault((first.year, gone and gone.year), []).append((sku, store))
    for years, members in cohort.items():
        assert sum(1 for p in members if p in never) == round(v.A714_VOID_RATE * len(members)), years
    cur.execute("SELECT DISTINCT sku, store_id FROM raw.scan_data")
    scanned = set(cur.fetchall())
    # a door that opened days before the size left its shelf has no week ending to report (the trial's exits)
    cur.execute("SELECT sku, store_id, min(authorized_date), max(deauthorized_date) FROM raw.distribution_log GROUP BY 1, 2 "
                "HAVING max(deauthorized_date) IS NOT NULL")
    ends = get_week_endings(c.WINDOW_START, c.WINDOW_END)
    no_week = {(k, s) for k, s, since, gone in cur.fetchall() if not any(since <= w < gone for w in ends)}
    assert not scanned & set(never), "a never-stocked pair has scan rows"
    assert {(k, s) for k, s, *_ in pairs} - scanned - no_week == set(never) - no_week, "an authorized pair with no rows that is not a void"


def test_the_never_stocked_split_is_a715s_cluster_and_scatter_to_a_cluster_cell(cur, never):
    """The cluster is whole DC cells, so it lands within one cell of A7.15's share of the never-stocked pairs in
    each year's cohort, and so within a cell of it over the window."""
    cluster = [p for p, kind in never.items() if kind == "cluster"]
    want = len(never) * v.A715_MIX["cluster"] / (v.A715_MIX["cluster"] + v.A715_MIX["scatter"])
    cur.execute("SELECT store_id, retailer_id, region, state FROM raw.stores")
    cell = {s: (r, g, st) for s, r, g, st in cur.fetchall()}
    sizes = {}
    for sku, store in cluster:
        sizes[(cell[store], sku)] = sizes.get((cell[store], sku), 0) + 1
    cohorts = {v.cohort(first, gone) for _k, _s, first, gone in v.authorized_pairs(cur)[0]}
    assert abs(len(cluster) - want) <= 0.5 * len(cohorts) * max(sizes.values()), (len(cluster), want)   # half a cell each
    assert any(k[0][:2] == (v.CLUSTER_RETAILER, v.CLUSTER_REGION) for k in sizes), "no story cell in the cluster"


def test_went_dark_pairs_are_a715s_share_against_the_never_stocked(cur, never):
    """A went-dark pair is still on its shelf's list and has rows, then none from its cutoff to the window's end. A retailer's budget may leave the
    count short of A7.15's share, never over it; the shortfall passes to the retailers with budget left."""
    cur.execute("SELECT sku, store_id, max(week_ending) FROM raw.scan_data GROUP BY 1, 2")
    last = max(w for *_k, w in cur.fetchall())
    cur.execute("SELECT count(*) FROM (SELECT sku, store_id FROM raw.scan_data GROUP BY 1, 2 "
                "HAVING max(week_ending) < %s) d JOIN raw.distribution_log l USING (sku, store_id) "
                "WHERE l.deauthorized_date IS NULL", (last,))
    dark = cur.fetchone()[0]
    listed = {(k, s) for k, s, _f, gone in v.authorized_pairs(cur)[0] if gone is None}
    want = v.went_dark_count(len(listed & set(never)))
    assert 0.9 * want <= dark <= want, (dark, want)


def test_no_void_falls_on_a_size_its_retailers_risk_lists_curate(cur, never):
    cur.execute("SELECT store_id, retailer_id FROM raw.stores")
    rid = dict(cur.fetchall())
    bad = [(k, s) for k, s in never if k in c.VOID_CURATED_SKUS.get(rid[s], ())]
    assert not bad, f"{len(bad)} voids on curated sizes, e.g. {bad[:5]}"


@pytest.mark.xfail(strict=True, reason="A7.32 restated with its chance and partial-quarter terms (owner, 2026-12-10, 12-11); one seed's "
                   "spread across seeds is wider than this seed tolerance, and the row is judged at 30 seeds")
def test_a732s_no_sales_quarter_share_at_this_seed(cur):
    got, want = door_math.no_sales_share(cur), door_math.a732_centre()
    off = [(t + 1, round(g, 5), round(w, 5)) for t, (g, w) in enumerate(zip(got, want))
           if abs(g - w) > SEED_TOLERANCE]
    assert len(got) == 3 and not off, f"A7.32 off its row (year, measured, centre): {off or got}"


def test_a733s_longest_gap_free_run_is_zero(cur):
    assert door_math.longest_gap_free_run(cur) == 0
