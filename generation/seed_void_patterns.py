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
   never-stocked count, of healthy (sku, store) pairs has no scan rows after a cutoff week. went_dark_cutoffs()
   chooses them and seed_scan_data leaves the rows unwritten, before A7.03's solve (owner, 2026-12-16). Guarded:
   the run aborts if any retailer loses more than 1.5% of its trailing-52-week scan revenue.

Also creates the voidfinder schema (copack pattern — survives raw
reseeds) with deterministic broker-facing store addresses.

Runs AFTER seed_scan_data (addresses; the voids are planted there). Deterministic: isolated RNG streams
(seed=700 for went-dark, 710 for addresses, 720 for the never-stocked pick).

Usage:
    python generation/seed_void_patterns.py
"""
from __future__ import annotations

from datetime import timedelta

import psycopg2
import psycopg2.extras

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

    `pairs` is every authorized (sku, store_id, first authorized date, day it left the shelf or None); `stores` maps
    store_id to (retailer_id, region, state). A void is planted on the reset that authorized it, and the rate holds in every
    cohort, the pairs first authorized in one year that leave in one year or stay, and so in every year's population (A7.32
    reads the rate year by year; a rate held on arrivals alone thins as sizes leave). In each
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
    for sku, store, first, gone in sorted(set(pairs), key=lambda p: p[:3]):
        cohorts.setdefault(cohort(first, gone), []).append((sku, store))
    out = {}
    for _years, members in sorted(cohorts.items()):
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


def cohort(first, gone) -> tuple[int, int]:
    """(the year a pair was first authorized, the year it left its shelf; past the window's end if it never did)."""
    return first.year, gone.year if gone else WINDOW_END.year + 1


def still_listed(never, pairs) -> int:
    """The never-stocked voids still on their shelf's list at the window's end: what A7.15's went-dark share, read at the
    window's end, is a share against."""
    return sum((sku, store) in never for sku, store, _first, gone in pairs if gone is None)


def went_dark_count(n_never_stocked: int) -> int:
    """A7.15's went-dark share, against the never-stocked count A7.14's void rate fixes."""
    return round(n_never_stocked * A715_MIX["went_dark"] / (A715_MIX["cluster"] + A715_MIX["scatter"]))


def authorized_pairs(cur):
    """Every authorized (sku, store_id, first authorized date, day it left or None), and each store's (retailer_id, region, state):
    never_stocked()'s inputs."""
    cur.execute("SELECT sku, store_id, min(authorized_date), max(deauthorized_date) FROM raw.distribution_log GROUP BY 1, 2")
    pairs = cur.fetchall()
    cur.execute("SELECT store_id, retailer_id, region, state FROM raw.stores")
    return pairs, {s: (r, g, st) for s, r, g, st in cur.fetchall()}


def went_dark_cutoffs(live: dict, trailing: dict, first_week: dict, cost, k_total: int) -> dict:
    """{(sku, store_id): cutoff}: a deterministic, retailer-stratified sample of k_total pairs scanning in the window's
    last four weeks; the pair's rows after its cutoff are never written. seed_scan_data calls this before it solves
    A7.03's level (owner, 2026-12-16: the went-dark rows deleted after the solve pulled y3's measured velocity under
    A7.03), on the expected rows, so the solve counts only the rows that are written.

    `live`: {retailer_id: [(sku, store_id)]}, the candidates, curated SKUs already out. `trailing`: {retailer_id:
    trailing-52w dollars}. `first_week`: {pair: first scan week}. `cost(pair, cutoff)`: the pair's trailing-52w dollars
    after the cutoff, on the scale `trailing` is on. The distributor-served independents are left out: the guard is a
    retailer's. Each retailer takes its share of the live pairs (largest remainder)."""
    rng = init_rng(seed=VOID_SEED)
    total = sum(len(v) for v in live.values())
    quota = {r: k_total * len(v) / total for r, v in live.items()}
    share = {r: int(q) for r, q in quota.items()}
    for r in sorted(quota, key=lambda r: (-(quota[r] - share[r]), r))[:k_total - sum(share.values())]:
        share[r] += 1

    # U9 R5 (every run seed builds): a pair's cutoff is drawn when it is considered, and the pair is taken only while
    # its retailer's trailing-52w deletions stay inside WENT_DARK_REVENUE_BUDGET, below the guard's limit. The
    # target count is what the retailer reaches inside its budget; the guard stays as the backstop.
    cutoffs, spent, order = {}, {}, {}
    for retailer_id, candidates in sorted(live.items()):
        order[retailer_id] = iter(rng.sample(sorted(candidates), len(candidates)))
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
            c = cost(pair, cutoff)
            if spent[retailer_id] + c > budget:
                continue
            cutoffs[pair] = cutoff
            spent[retailer_id] += c
            taken += 1
        return taken

    # A retailer whose budget runs out before its share passes the rest of its share on: the others, those with the
    # most live pairs first, take it inside their own budgets, so the count is A7.15's wherever the budgets allow.
    left = sum(share[r] - take(r, share[r]) for r in sorted(live))
    for retailer_id in sorted(live, key=lambda r: (-len(live[r]), r)):
        if left:
            left -= take(retailer_id, left)
    return cutoffs


class DeletionGuardTripped(RuntimeError):
    """The guard's refusal, with what tripped it, so a harness run can record it
    as that run seed's result (plan U2, owner 2026-11-14). Behaviour unchanged:
    it is still the RuntimeError that stops the run."""

    def __init__(self, retailer_id: str, share: float, limit: float):
        self.retailer_id, self.share, self.limit = retailer_id, share, limit
        super().__init__(f"Deletion guard tripped: {retailer_id} would lose {share:.2%} of trailing-52w "
                         f"revenue (limit {limit:.1%}). Shrink WENT_DARK_PAIRS or the week range.")

    def __reduce__(self):       # seed_all runs the scan data in its own process: the refusal crosses back whole
        return type(self), (self.retailer_id, self.share, self.limit)


def check_deletion_guard(deleted_by_retailer: dict, kept_by_retailer: dict):
    """Abort (raise) if any retailer's trailing-52w revenue drops more than MAX_RETAILER_REVENUE_DELETION: the
    went-dark dollars not written against the dollars written plus them."""
    for retailer_id, deleted in sorted(deleted_by_retailer.items()):
        original = kept_by_retailer.get(retailer_id, 0.0) + deleted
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
    out = []
    for store_id, state in rows:
        cities = _CITIES.get(state, ["Springfield"])
        street = f"{rng.randint(100, 9899)} {rng.choice(_STREETS)}"
        city = rng.choice(cities)
        zip_code = f"{rng.randint(10000, 99899):05d}"
        out.append((store_id, street, city, state, zip_code))
    # One statement, not one per store (bulk write, owner 2026-12-17); same rows, same draws in the same order.
    psycopg2.extras.execute_values(
        cur, "INSERT INTO voidfinder.store_addresses (store_id, street, city, state, zip) VALUES %s", out)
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

    print(f"Went-dark scatter: planted by seed_scan_data before its solve (A7.15's share: "
          f"{went_dark_count(still_listed(never, pairs))})")

    print("Seeding voidfinder.store_addresses...")
    addr = seed_addresses(cur)
    print(f"  addresses: {addr}")

    conn.commit()
    print("Void patterns committed.")
    cur.close()
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).parent))
    main()
