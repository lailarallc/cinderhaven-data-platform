"""Seed void patterns for Void Finder (tool #5).

Three patterns, mirroring how voids happen in the wild:

1. NEVER-SCANNED CLUSTER — the "aha": a mid-2025 planogram reset at
   one retailer+region authorized a product line's star items in
   stores that didn't previously carry them, and the shelf set never
   happened. Implemented as INSERTs into raw.distribution_log for
   (sku, store) pairs that were NOT previously authorized. No scan
   rows exist for those pairs, so nothing is deleted and the locked
   canonical revenue figures cannot move.

1b. NEVER-SCANNED SCATTER — isolated new-item setup failures happen at
   every banner, not just the cluster retailer. A handful of stores
   (1-3 per non-cluster banner) were authorized for a healthy item and
   the shelf set never happened. Same INSERT-only mechanism as the
   cluster (no scans, no revenue movement), sized so each banner shows
   a small nonzero never-scanned bar while the cluster stays dominant.

2. WENT-DARK SCATTER — items that were selling and quietly stopped:
   a deterministic sample of healthy (sku, store) pairs across all
   retailers loses its scan rows after a cutoff week. Deletions are
   guarded: the script aborts if any retailer loses more than 1% of
   its trailing-52-week scan revenue (canonical tolerance is 2%).

Also creates the voidfinder schema (copack pattern — survives raw
reseeds) with deterministic broker-facing store addresses.

Runs AFTER seed_scan_data. Deterministic: isolated RNG streams
(seed=700 for went-dark, seed=710 for addresses); the cluster is
rule-based (no randomness).

Usage:
    python generation/seed_void_patterns.py
"""
from __future__ import annotations

from datetime import date, timedelta

import psycopg2

from seed_config import (
    DATABASE_URL, VOID_CLUSTER_SKUS, VOID_CURATED_SKUS, VOID_NEVER_SCATTER_ASSIGNMENTS, WINDOW_END, init_rng,
)

# ── FROZEN void-pattern constants (cinderhaven-data-v2 addendum) ──
VOID_SEED = 700
ADDRESS_SEED = 710

# Never-scanned cluster: the botched mod reset.
CLUSTER_RETAILER = "RET-KROGER"
CLUSTER_REGION = "Southeast"
CLUSTER_SKUS = VOID_CLUSTER_SKUS
MOD_RESET_AUTH_DATE = date(2025, 6, 30)

# Never-scanned SCATTER — isolated new-item setup failures at the five
# non-cluster banners. One healthy, uncurated item per banner (Dried
# Goods / Snack Bites lines — no other tool curates their velocity, and
# each scans at every banner so the void gets clean tier+region
# comparables). Authorized in a recent reset with no scan rows, so each
# banner shows a small nonzero never-scanned bar while the Kroger-SE
# cluster stays the dominant story. INSERT-only: canonical revenue can't
# move. Recent auth dates keep void_weeks (hence dollars) small.
NEVER_SCATTER_SEED = 720
NEVER_SCATTER_MIN_STORES = 1
NEVER_SCATTER_MAX_STORES = 3
NEVER_SCATTER_ASSIGNMENTS = VOID_NEVER_SCATTER_ASSIGNMENTS

# Went-dark scatter — realistic background voids at every banner. Real
# CPG brands carry ~1-3% of item-store combos dark at any time, skewed
# but never zero. We sample a share of each retailer's currently-
# scanning pairs (with a floor so the small banners still show), so all
# six retailers and all five regions carry nonzero background voids
# while the Kroger-SE never-scanned cluster stays the dominant story.
WENT_DARK_TARGET_RATE = 0.022      # ~2.2% of each retailer's live pairs
WENT_DARK_MIN_PER_RETAILER = 12    # floor so small banners aren't ~zero
WENT_DARK_MIN_WEEKS = 6            # dark at least this many weeks by WINDOW_END
WENT_DARK_MAX_WEEKS = 40           # varied staleness
# Never touch SKUs whose velocity patterns other tools curate.
CURATED_SKUS = VOID_CURATED_SKUS

# Deletion guard: abort if any retailer loses more than this share of
# its trailing-52-week scan revenue (locked canonical tolerance is 2%).
MAX_RETAILER_REVENUE_DELETION = 0.015
# U9 R5: the went-dark pick's own ceiling, a third under the guard's limit, so the guard never trips on a draw
WENT_DARK_REVENUE_BUDGET = 0.010

_CITIES = {
    "NY": ["Albany", "Buffalo", "Rochester"], "NJ": ["Newark", "Trenton"],
    "PA": ["Pittsburgh", "Allentown"], "CT": ["Hartford", "Stamford"],
    "MA": ["Worcester", "Springfield"], "NH": ["Manchester", "Nashua"],
    "VT": ["Burlington", "Rutland"], "ME": ["Portland", "Bangor"],
    "RI": ["Providence", "Warwick"], "FL": ["Orlando", "Tampa", "Jacksonville"],
    "GA": ["Atlanta", "Savannah", "Macon"], "NC": ["Charlotte", "Raleigh"],
    "SC": ["Columbia", "Greenville"], "VA": ["Richmond", "Norfolk"],
    "TN": ["Nashville", "Memphis"], "AL": ["Birmingham", "Huntsville"],
    "MS": ["Jackson", "Gulfport"], "LA": ["Baton Rouge", "Shreveport"],
    "IL": ["Springfield", "Peoria", "Rockford"], "OH": ["Columbus", "Dayton"],
    "MI": ["Grand Rapids", "Lansing"], "IN": ["Indianapolis", "Fort Wayne"],
    "WI": ["Madison", "Green Bay"], "MN": ["St. Paul", "Duluth"],
    "IA": ["Des Moines", "Cedar Rapids"], "MO": ["Kansas City", "Springfield"],
    "KS": ["Wichita", "Topeka"], "CA": ["Fresno", "Sacramento", "Bakersfield"],
    "WA": ["Spokane", "Tacoma"], "OR": ["Salem", "Eugene"],
    "CO": ["Denver", "Colorado Springs"], "AZ": ["Phoenix", "Tucson"],
    "NV": ["Reno", "Henderson"], "UT": ["Salt Lake City", "Provo"],
    "HI": ["Honolulu", "Hilo"], "TX": ["Austin", "Fort Worth", "El Paso"],
    "NM": ["Albuquerque", "Santa Fe"], "OK": ["Oklahoma City", "Tulsa"],
    "AR": ["Little Rock", "Fayetteville"],
}
_STREETS = [
    "Main St", "Oak Ave", "Maple Dr", "Cedar Ln", "Elm St", "Pine Rd",
    "Washington Blvd", "Lake Ave", "Hill St", "River Rd", "Park Ave",
    "Market St", "Union Ave", "Highland Dr", "Sunset Blvd",
]


def seed_cluster(cur) -> int:
    """Authorize the cluster SKUs across every cluster store that
    doesn't already carry them. Returns pairs inserted."""
    cur.execute(
        "SELECT store_id FROM raw.stores WHERE retailer_id = %s AND region = %s "
        "ORDER BY store_id",
        (CLUSTER_RETAILER, CLUSTER_REGION),
    )
    cluster_stores = [r[0] for r in cur.fetchall()]

    inserted_pairs = []
    for sku in CLUSTER_SKUS:
        cur.execute(
            "SELECT store_id FROM raw.distribution_log WHERE sku = %s",
            (sku,),
        )
        already = {r[0] for r in cur.fetchall()}
        for store_id in cluster_stores:
            if store_id in already:
                continue
            cur.execute(
                "INSERT INTO raw.distribution_log "
                "(sku, store_id, authorized_date, deauthorized_date) "
                "VALUES (%s, %s, %s, NULL)",
                (sku, store_id, MOD_RESET_AUTH_DATE),
            )
            inserted_pairs.append((sku, store_id))

    # Defensive: a reseeded scan table generated after these auths could
    # carry scans for the NEWLY-authorized pairs — the mod reset means
    # their shelf set never happened, so those rows must not exist. Only
    # the inserted pairs are cleared; pre-existing pairs that already
    # carried a cluster SKU keep scanning, so we never manufacture
    # spurious went-dark voids at the cluster retailer.
    for sku, store_id in inserted_pairs:
        cur.execute(
            "DELETE FROM raw.scan_data WHERE sku = %s AND store_id = %s "
            "AND week_ending >= %s",
            (sku, store_id, MOD_RESET_AUTH_DATE),
        )
    return len(inserted_pairs)


def seed_never_scanned_scatter(cur) -> int:
    """Authorize a small, unclustered set of never-scanned voids across
    the five non-cluster banners. One healthy uncurated item per banner,
    1-3 stores that don't already carry it, authorized recently with no
    scans. Returns pairs inserted. INSERT-only, like the cluster: no scan
    rows exist for these pairs, so locked canonical revenue cannot move."""
    rng = init_rng(seed=NEVER_SCATTER_SEED)
    inserted_pairs = []
    for retailer_id, sku, auth_date in NEVER_SCATTER_ASSIGNMENTS:
        cur.execute(
            "SELECT store_id FROM raw.distribution_log WHERE sku = %s",
            (sku,),
        )
        already = {r[0] for r in cur.fetchall()}
        cur.execute(
            "SELECT store_id FROM raw.stores WHERE retailer_id = %s ORDER BY store_id",
            (retailer_id,),
        )
        candidates = [r[0] for r in cur.fetchall() if r[0] not in already]
        if not candidates:
            continue
        k = min(
            rng.randint(NEVER_SCATTER_MIN_STORES, NEVER_SCATTER_MAX_STORES),
            len(candidates),
        )
        for store_id in rng.sample(candidates, k):
            cur.execute(
                "INSERT INTO raw.distribution_log "
                "(sku, store_id, authorized_date, deauthorized_date) "
                "VALUES (%s, %s, %s, NULL)",
                (sku, store_id, auth_date),
            )
            inserted_pairs.append((sku, store_id, auth_date))

    # Defensive (mirrors the cluster): a scan table regenerated after
    # these auths must not carry scans for the never-scanned pairs.
    for sku, store_id, auth_date in inserted_pairs:
        cur.execute(
            "DELETE FROM raw.scan_data WHERE sku = %s AND store_id = %s "
            "AND week_ending >= %s",
            (sku, store_id, auth_date),
        )
    return len(inserted_pairs)


def pick_went_dark_pairs(cur):
    """Deterministic, retailer-stratified sample of healthy, currently-
    scanning pairs. Each retailer contributes a share of its own live
    pairs (with a floor), so background voids scatter across all six
    banners and all five regions instead of piling onto one. The
    Kroger-SE cluster cell is reserved for the never-scanned story."""
    rng = init_rng(seed=VOID_SEED)
    recent_cutoff = WINDOW_END - timedelta(weeks=4)
    cur.execute(
        """
        SELECT s.retailer_id, sd.sku, sd.store_id
        FROM raw.scan_data sd
        JOIN raw.stores s ON s.store_id = sd.store_id
        WHERE sd.week_ending >= %s AND sd.units_sold > 0 AND s.retailer_id IS NOT NULL
          AND NOT (s.retailer_id = %s AND s.region = %s)
        GROUP BY s.retailer_id, sd.sku, sd.store_id
        ORDER BY s.retailer_id, sd.sku, sd.store_id
        """,
        (recent_cutoff, CLUSTER_RETAILER, CLUSTER_REGION),
    )
    by_retailer: dict[str, list] = {}
    for retailer_id, sku, store_id in cur.fetchall():
        if sku in CURATED_SKUS:
            continue
        by_retailer.setdefault(retailer_id, []).append((sku, store_id))

    # U9 R5 (every run seed builds): a pair's cutoff is drawn when it is considered, and the pair is taken only while
    # its retailer's trailing-52w deletions stay inside WENT_DARK_REVENUE_BUDGET, below the guard's limit. The
    # target count is what the retailer reaches inside its budget; the guard below stays as the backstop.
    trailing_start = WINDOW_END - timedelta(weeks=52)
    earliest = WINDOW_END - timedelta(weeks=WENT_DARK_MAX_WEEKS)
    cur.execute(
        "SELECT s.retailer_id, SUM(sd.dollars_sold) FROM raw.scan_data sd "
        "JOIN raw.stores s ON s.store_id = sd.store_id WHERE sd.week_ending >= %s GROUP BY 1",
        (trailing_start,))
    trailing = {r: float(d) for r, d in cur.fetchall()}
    cur.execute(
        "SELECT sku, store_id, week_ending, dollars_sold FROM raw.scan_data "
        "WHERE week_ending > %s AND week_ending >= %s ORDER BY sku, store_id, week_ending",
        (earliest, trailing_start))
    weeks: dict[tuple, list] = {}
    for sku, store_id, week, dollars in cur.fetchall():
        weeks.setdefault((sku, store_id), []).append((week, float(dollars)))

    cutoffs = {}
    for retailer_id, candidates in sorted(by_retailer.items()):
        k = max(
            WENT_DARK_MIN_PER_RETAILER,
            round(len(candidates) * WENT_DARK_TARGET_RATE),
        )
        budget = WENT_DARK_REVENUE_BUDGET * trailing.get(retailer_id, 0.0)
        spent, taken = 0.0, 0
        for pair in rng.sample(candidates, len(candidates)):
            if taken == k:
                break
            cutoff = WINDOW_END - timedelta(weeks=rng.randint(WENT_DARK_MIN_WEEKS, WENT_DARK_MAX_WEEKS))
            cost = sum(d for w, d in weeks.get(pair, ()) if w > cutoff)
            if spent + cost > budget:
                continue
            cutoffs[pair] = cutoff
            spent += cost
            taken += 1
    return cutoffs


def apply_went_dark(cur, cutoffs) -> dict:
    """Delete scans after each pair's cutoff. Returns deleted dollars
    per retailer for the guard check."""
    deleted_by_retailer: dict[str, float] = {}
    trailing_start = WINDOW_END - timedelta(weeks=52)
    for (sku, store_id), cutoff in sorted(cutoffs.items()):
        cur.execute(
            "SELECT s.retailer_id, COALESCE(SUM(sd.dollars_sold), 0) "
            "FROM raw.scan_data sd JOIN raw.stores s ON s.store_id = sd.store_id "
            "WHERE sd.sku = %s AND sd.store_id = %s AND sd.week_ending > %s "
            "AND sd.week_ending >= %s "
            "GROUP BY s.retailer_id",
            (sku, store_id, cutoff, trailing_start),
        )
        for retailer_id, dollars in cur.fetchall():
            deleted_by_retailer[retailer_id] = (
                deleted_by_retailer.get(retailer_id, 0.0) + float(dollars)
            )
        cur.execute(
            "DELETE FROM raw.scan_data WHERE sku = %s AND store_id = %s "
            "AND week_ending > %s",
            (sku, store_id, cutoff),
        )
    return deleted_by_retailer


class DeletionGuardTripped(RuntimeError):
    """The guard's refusal, with what tripped it, so a harness run can record it
    as that run seed's result (plan U2, owner 2026-11-14). Behaviour unchanged:
    it is still the RuntimeError that stops the run."""

    def __init__(self, retailer_id: str, share: float, limit: float):
        self.retailer_id, self.share, self.limit = retailer_id, share, limit
        super().__init__(f"Deletion guard tripped: {retailer_id} would lose {share:.2%} of trailing-52w "
                         f"revenue (limit {limit:.1%}). Shrink WENT_DARK_PAIRS or the week range.")


def check_deletion_guard(cur, deleted_by_retailer):
    """Abort (raise) if any retailer's trailing-52w revenue drops more
    than MAX_RETAILER_REVENUE_DELETION."""
    trailing_start = WINDOW_END - timedelta(weeks=52)
    cur.execute(
        "SELECT s.retailer_id, SUM(sd.dollars_sold) "
        "FROM raw.scan_data sd JOIN raw.stores s ON s.store_id = sd.store_id "
        "WHERE sd.week_ending >= %s GROUP BY s.retailer_id",
        (trailing_start,),
    )
    remaining = {r: float(d) for r, d in cur.fetchall()}
    for retailer_id, deleted in sorted(deleted_by_retailer.items()):
        original = remaining.get(retailer_id, 0.0) + deleted
        share = deleted / original if original else 0.0
        print(f"  went-dark deletions {retailer_id}: ${deleted:,.0f} "
              f"({share:.2%} of trailing-52w)")
        if share > MAX_RETAILER_REVENUE_DELETION:
            raise DeletionGuardTripped(retailer_id, share, MAX_RETAILER_REVENUE_DELETION)


def seed_addresses(cur) -> int:
    """Deterministic broker-facing addresses for every store."""
    rng = init_rng(seed=ADDRESS_SEED)
    cur.execute("CREATE SCHEMA IF NOT EXISTS voidfinder")
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS voidfinder.store_addresses (
            store_id TEXT PRIMARY KEY,
            street   TEXT NOT NULL,
            city     TEXT NOT NULL,
            state    TEXT NOT NULL,
            zip      TEXT NOT NULL
        )
        """
    )
    # Grants beside the CREATE SCHEMA (plan U4; roles in sql/truth_roles.sql).
    cur.execute("ALTER SCHEMA voidfinder OWNER TO cinderhaven_generator")
    cur.execute("ALTER TABLE voidfinder.store_addresses OWNER TO cinderhaven_generator")
    cur.execute("GRANT USAGE ON SCHEMA voidfinder TO cinderhaven_reader, cinderhaven_validator")
    cur.execute("GRANT SELECT ON ALL TABLES IN SCHEMA voidfinder TO cinderhaven_reader, cinderhaven_validator")
    cur.execute("DELETE FROM voidfinder.store_addresses")
    cur.execute("SELECT store_id, state FROM raw.stores ORDER BY store_id")
    rows = cur.fetchall()
    for store_id, state in rows:
        cities = _CITIES.get(state, ["Springfield"])
        street = f"{rng.randint(100, 9899)} {rng.choice(_STREETS)}"
        city = rng.choice(cities)
        zip_code = f"{rng.randint(10000, 99899):05d}"
        cur.execute(
            "INSERT INTO voidfinder.store_addresses "
            "(store_id, street, city, state, zip) VALUES (%s, %s, %s, %s, %s)",
            (store_id, street, city, state, zip_code),
        )
    return len(rows)


def main():
    print("Connecting to Postgres...")
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = False
    cur = conn.cursor()

    print("Seeding never-scanned cluster "
          f"({CLUSTER_RETAILER} × {CLUSTER_REGION} × {len(CLUSTER_SKUS)} SKUs)...")
    inserted = seed_cluster(cur)
    print(f"  cluster authorizations inserted: {inserted}")

    print("Seeding never-scanned scatter "
          f"({len(NEVER_SCATTER_ASSIGNMENTS)} non-cluster banners)...")
    scattered = seed_never_scanned_scatter(cur)
    print(f"  never-scanned scatter authorizations inserted: {scattered}")

    print("Seeding went-dark scatter (retailer-stratified)...")
    cutoffs = pick_went_dark_pairs(cur)
    deleted = apply_went_dark(cur, cutoffs)
    check_deletion_guard(cur, deleted)
    print(f"  pairs darkened: {len(cutoffs)}")

    print("Seeding voidfinder.store_addresses...")
    addr = seed_addresses(cur)
    print(f"  addresses: {addr}")

    conn.commit()
    print("Void patterns committed.")
    cur.close()
    conn.close()


if __name__ == "__main__":
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parent))
    main()
