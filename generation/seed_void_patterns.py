"""Seed void patterns for Void Finder (tool #5).

U9 R5 part 2: A7.14's void rate (6% of authorized door-SKUs never stocked) in A7.15's mix (cluster 55 / scatter 30 /
went-dark 15), every void inside A7.26's assortments: nothing is authorized here.

1. NEVER-SCANNED CLUSTER -- the "aha": whole DC cells (a retailer's region, one size) whose shelf set never happened,
   the Kroger Southeast cell first. No scan rows at all.

1b. NEVER-SCANNED SCATTER -- isolated door-SKUs at every banner and among the independents, the same failure one
   door at a time. No scan rows at all.

   Both are chosen by never_stocked(), which seed_scan_data calls before it writes: a never-stocked pair gets no rows,
   no episodes and no weight in the velocity solve, so nothing is deleted for them.

2. WENT-DARK SCATTER -- items that were selling and quietly stopped: A7.15's went-dark share, against the
   never-stocked count, of healthy (sku, store) pairs loses its scan rows after a cutoff week. Deletions are guarded:
   the script aborts if any retailer loses more than 1.5% of its trailing-52-week scan revenue.

Also creates the voidfinder schema (copack pattern — survives raw
reseeds) with deterministic broker-facing store addresses.

Runs AFTER seed_scan_data. Deterministic: isolated RNG streams
(seed=700 for went-dark, 710 for addresses, 720 for the never-stocked pick).

Usage:
    python generation/seed_void_patterns.py
"""
from __future__ import annotations

from datetime import timedelta

import psycopg2

from seed_config import DATABASE_URL, VOID_CURATED_SKUS, WINDOW_END, init_rng

# ── void-pattern constants ──
VOID_SEED = 700
ADDRESS_SEED = 710
NEVER_SCATTER_SEED = 720

# U9 R5 part 2: the voids are planted INSIDE A7.26's assortments, at A7.14's void rate and A7.15's mix.
# A never-stocked pair (cluster or scatter) is an authorized door-SKU whose shelf set never happened: it has no scan
# rows at all, so seed_scan_data asks never_stocked() for the set before it writes, and the pair has no episodes and
# no place in the velocity solve. Went-dark pairs scanned, then stopped: their rows after a cutoff are deleted here,
# under the unchanged guard.
A714_VOID_RATE = 0.06                                      # A7.14: void rate (authorized, never stocked), door-SKUs
A715_MIX = {"cluster": 55, "scatter": 30, "went_dark": 15}  # A7.15: void pattern mix

# The cluster's story cell: a DC's stores, the poorly-managed brand's distribution-execution failure. Whole
# (retailer, region, SKU) cells, this one first, are taken while they bring the cluster nearer its share.
CLUSTER_RETAILER = "RET-KROGER"
CLUSTER_REGION = "Southeast"

# Went-dark scatter: scanned, then stopped, still authorized. The count is A7.15's went-dark share against the
# never-stocked count; each retailer takes its share of the live pairs.
WENT_DARK_MIN_WEEKS = 6            # dark at least this many weeks by WINDOW_END
WENT_DARK_MAX_WEEKS = 40           # varied staleness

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


def never_stocked(pairs, stores) -> dict:
    """The never-stocked voids, {(sku, store_id): "cluster" | "scatter"}: A7.14's void rate of the authorized
    door-SKUs, split by A7.15's cluster and scatter shares.

    `pairs` is every authorized (sku, store_id, first authorized date); `stores` maps store_id to (retailer_id,
    region, state). A void is planted on the reset that authorized it, so the rate holds in every year's cohort, the pairs
    first authorized that year, and so in every year's population (A7.32 reads the rate year by year). In each
    cohort the cluster is whole (retailer, state, SKU) cells, every door of a DC's stores that reset (a DC serves
    a state's doors): the story cells (CLUSTER_RETAILER's states in CLUSTER_REGION) first, in a drawn order, then the other banner cells, largest first,
    each taken while it brings the cluster nearer its share and leaves the cohort inside its void count. The scatter is isolated
    door-SKUs drawn from the cohort's rest, so the two together are the cohort's void count to the pair. A SKU a
    retailer's risk lists curate is never voided there (VOID_CURATED_SKUS)."""
    rng = init_rng(seed=NEVER_SCATTER_SEED)
    never = A715_MIX["cluster"] + A715_MIX["scatter"]

    def eligible(sku, store):
        return sku not in VOID_CURATED_SKUS.get(stores[store][0], ())

    cohorts: dict = {}
    for sku, store, first in sorted(set(pairs)):
        cohorts.setdefault(first.year, []).append((sku, store))
    out = {}
    for year, members in sorted(cohorts.items()):
        total = round(A714_VOID_RATE * len(members))
        target = total * A715_MIX["cluster"] / never
        cells: dict = {}
        for sku, store in members:
            rid, region, state = stores[store]
            if rid is not None and eligible(sku, store):
                cells.setdefault((rid, region, state, sku), []).append(store)
        keys = sorted(cells)
        story = [k for k in keys if k[:2] == (CLUSTER_RETAILER, CLUSTER_REGION)]
        rest = [k for k in keys if k[:2] != (CLUSTER_RETAILER, CLUSTER_REGION)]
        taken = 0
        rest = sorted(rng.sample(rest, len(rest)), key=lambda k: -len(cells[k]))   # largest first: small ones top up
        for k in rng.sample(story, len(story)) + rest:
            n = len(cells[k])
            if taken + n <= total and abs(taken + n - target) < abs(taken - target):
                for store in cells[k]:
                    out[(k[3], store)] = "cluster"
                taken += n
        pool = [p for p in members if p not in out and eligible(*p)]
        for p in rng.sample(pool, total - taken):
            out[p] = "scatter"
    return out


def went_dark_count(n_never_stocked: int) -> int:
    """A7.15's went-dark share, against the never-stocked count A7.14's void rate fixes."""
    return round(n_never_stocked * A715_MIX["went_dark"] / (A715_MIX["cluster"] + A715_MIX["scatter"]))


def authorized_pairs(cur):
    """Every authorized (sku, store_id, first authorized date), and each store's (retailer_id, region, state):
    never_stocked()'s inputs."""
    cur.execute("SELECT sku, store_id, min(authorized_date) FROM raw.distribution_log GROUP BY 1, 2")
    pairs = cur.fetchall()
    cur.execute("SELECT store_id, retailer_id, region, state FROM raw.stores")
    return pairs, {s: (r, g, st) for s, r, g, st in cur.fetchall()}


def pick_went_dark_pairs(cur, k_total: int):
    """Deterministic, retailer-stratified sample of k_total healthy, currently-scanning pairs: each retailer takes its
    share of the live pairs (largest remainder), so background voids scatter across the banners. The distributor-
    served independents are left out: the guard is a retailer's."""
    rng = init_rng(seed=VOID_SEED)
    recent_cutoff = WINDOW_END - timedelta(weeks=4)
    cur.execute(
        """
        SELECT s.retailer_id, sd.sku, sd.store_id
        FROM raw.scan_data sd
        JOIN raw.stores s ON s.store_id = sd.store_id
        WHERE sd.week_ending >= %s AND sd.units_sold > 0 AND s.retailer_id IS NOT NULL
        GROUP BY s.retailer_id, sd.sku, sd.store_id
        ORDER BY s.retailer_id, sd.sku, sd.store_id
        """,
        (recent_cutoff,),
    )
    by_retailer: dict[str, list] = {}
    for retailer_id, sku, store_id in cur.fetchall():
        if sku in VOID_CURATED_SKUS.get(retailer_id, ()):
            continue
        by_retailer.setdefault(retailer_id, []).append((sku, store_id))
    live = sum(len(v) for v in by_retailer.values())
    quota = {r: k_total * len(v) / live for r, v in by_retailer.items()}
    share = {r: int(q) for r, q in quota.items()}
    for r in sorted(quota, key=lambda r: (-(quota[r] - share[r]), r))[:k_total - sum(share.values())]:
        share[r] += 1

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
    cur.execute("SELECT sku, store_id, min(week_ending) FROM raw.scan_data GROUP BY 1, 2")
    first_week = {(k, st): w for k, st, w in cur.fetchall()}
    cur.execute(
        "SELECT sku, store_id, week_ending, dollars_sold FROM raw.scan_data "
        "WHERE week_ending > %s AND week_ending >= %s ORDER BY sku, store_id, week_ending",
        (earliest, trailing_start))
    weeks: dict[tuple, list] = {}
    for sku, store_id, week, dollars in cur.fetchall():
        weeks.setdefault((sku, store_id), []).append((week, float(dollars)))

    # A retailer whose budget runs out before its share passes the rest of its share on: the others, those with the
    # most live pairs first, take it inside their own budgets, so the count is A7.15's wherever the budgets allow.
    cutoffs, spent, order = {}, {}, {}
    for retailer_id, candidates in sorted(by_retailer.items()):
        order[retailer_id] = iter(rng.sample(candidates, len(candidates)))
        spent[retailer_id] = 0.0

    def take(retailer_id, k):
        budget = WENT_DARK_REVENUE_BUDGET * trailing.get(retailer_id, 0.0)
        taken = 0
        while taken < k:
            pair = next(order[retailer_id], None)
            if pair is None:
                break
            cutoff = WINDOW_END - timedelta(weeks=rng.randint(WENT_DARK_MIN_WEEKS, WENT_DARK_MAX_WEEKS))
            if first_week[pair] > cutoff:   # dark before its first week on shelf is a never-stocked void, not this
                continue
            cost = sum(d for w, d in weeks.get(pair, ()) if w > cutoff)
            if spent[retailer_id] + cost > budget:
                continue
            cutoffs[pair] = cutoff
            spent[retailer_id] += cost
            taken += 1
        return taken

    left = sum(share[r] - take(r, share[r]) for r in sorted(by_retailer))
    for retailer_id in sorted(by_retailer, key=lambda r: (-len(by_retailer[r]), r)):
        if left:
            left -= take(retailer_id, left)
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

    pairs, stores = authorized_pairs(cur)
    never = never_stocked(pairs, stores)
    kinds = {k: sum(1 for v in never.values() if v == k) for k in ("cluster", "scatter")}
    print(f"Never-stocked voids (no scan rows, planted by seed_scan_data): {len(never):,} of {len(pairs):,} "
          f"authorized door-SKUs, cluster {kinds['cluster']:,}, scatter {kinds['scatter']:,}")

    print("Seeding went-dark scatter (retailer-stratified)...")
    cutoffs = pick_went_dark_pairs(cur, went_dark_count(len(never)))
    deleted = apply_went_dark(cur, cutoffs)
    check_deletion_guard(cur, deleted)
    print(f"  pairs darkened: {len(cutoffs)} (A7.15's share: {went_dark_count(len(never))})")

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
