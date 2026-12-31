"""Carry-forward parity (plan U7; spec:03 §Carry-forward register). PYTEST_DONT_REWRITE

One test per row of 03's register, each asserting the row's parity column. The register is the plan's table of
rows and the unit that generates or carries each; it is read here as a list of rows, never a count.

A row whose parity check today's tables can answer runs its check. Every other row fails, naming its writer unit and
the parity it asserts: the writer turns it green by landing the output and the check in one commit (plan U7: "each
generating unit lists this file on its Test line"). U12 confirms the whole file green.
"""
from __future__ import annotations

import re
import sys
from datetime import timedelta
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "generation"))
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import own_site_after  # noqa: E402
import pre_registered_gates as gates  # noqa: E402
import r7_ledger_check  # noqa: E402
import realism_bundle  # noqa: E402
import sales_trends  # noqa: E402
import season  # noqa: E402
import test_production_runs as plant  # noqa: E402  -- the plant's stockout rule
from seed_config import ALL_SKUS, LAUNCH_SKUS, OWN_FILE_FIELDS, SKU_PACKAGING, WINDOW_END, _gtin14_check_digit  # noqa: E402
from seed_void_patterns import WENT_DARK_MIN_WEEKS  # noqa: E402


def costing_layer(conn) -> list[str]:
    """Structural parity: every table sql/costing_schema.sql creates is populated, and every catalogue SKU is costed.
    No value hash: the regen changes the catalogue (A2.01) and the volume (A1.02)."""
    ddl = (ROOT / "sql" / "costing_schema.sql").read_text(encoding="utf-8")
    tables = re.findall(r"CREATE TABLE (costing\.[a-z_]+)", ddl)
    bad = []
    with conn.cursor() as cur:
        for t in tables:
            cur.execute(f"select exists (select 1 from {t})")
            if not cur.fetchone()[0]:
                bad.append(f"{t} is empty")
        # A2.01's SKUs, as the register row says: the sellable sizes. A2.04's club packs enter product_master from
        # Q2 y3 (U9 R1 step 3b) and are costed once they sell (U10).
        cur.execute("select sku from raw.product_master where pack_format = 'each' "
                    "except select sku from costing.fct_product_costs")
        bad += [f"{s}: in the catalogue, never costed" for (s,) in cur.fetchall()]
    return bad


def void_counts(pairs) -> dict[str, int]:
    """The three void patterns A7.15 names, read from the world as a broker would see them, never from truth.

    `pairs` is every authorized door-SKU as (retailer_id, state, sku, first authorized year, last scan week or None,
    still authorized at window end). A pair never scanned is never stocked: a CLUSTER pair when every door of its
    (retailer, state, SKU, cohort year) cell of more than one door is never stocked, a SCATTER pair otherwise. A pair
    that scanned, is still authorized, and has no scan in the last WENT_DARK_MIN_WEEKS weeks WENT DARK."""
    cells: dict = {}
    for rid, state, sku, year, last, _ in pairs:
        c = cells.setdefault((rid, state, sku, year), [0, 0])
        c[0] += 1
        c[1] += last is None
    cutoff = WINDOW_END - timedelta(weeks=WENT_DARK_MIN_WEEKS)
    out = {"cluster": 0, "scatter": 0, "went_dark": 0}
    for rid, state, sku, year, last, live in pairs:
        if last is None:
            n, never = cells[(rid, state, sku, year)]
            out["cluster" if n == never and n > 1 else "scatter"] += 1
        elif live and last <= cutoff:
            out["went_dark"] += 1
    return out


def shelf_void_problems(counts: dict[str, int]) -> list[str]:
    """The register row's parity: all three void patterns present; the cluster the largest."""
    bad = [f"no {k} voids" for k, n in counts.items() if not n]
    bad += [f"the cluster ({counts['cluster']}) is not dominant over {k} ({n})" for k, n in counts.items()
            if k != "cluster" and n >= counts["cluster"]]
    return bad


def shelf_voids(conn) -> list[str]:
    with conn.cursor() as cur:
        cur.execute("""
            WITH auth AS (SELECT sku, store_id, extract(year FROM min(authorized_date))::int AS y,
                                 bool_or(deauthorized_date IS NULL OR deauthorized_date > %s) AS live
                          FROM raw.distribution_log GROUP BY 1, 2),
                 sc AS (SELECT sku, store_id, max(week_ending) AS last FROM raw.scan_data GROUP BY 1, 2)
            SELECT s.retailer_id, s.state, a.sku, a.y, sc.last, a.live
            FROM auth a JOIN raw.stores s USING (store_id) LEFT JOIN sc USING (sku, store_id)""", (WINDOW_END,))
        return shelf_void_problems(void_counts(cur.fetchall()))


#: every product_master field an A2.14 class can blank
BLANKED = {f for fields in OWN_FILE_FIELDS.values() for f in fields}


def defect_floor() -> float:
    """A10.14's invisibility floor for product-data defects, the target A11.16 points at, as a share of SKUs."""
    rows = yaml.safe_load((ROOT / "vendor" / "realism" / "anchors.yml").read_text(encoding="utf-8"))
    text = next(r["value"] for r in rows if r.get("anchor_id") == "A10.14")
    m = re.search(r"product-data defects below (\d+(?:\.\d+)?)% of SKUs", text)
    assert m, "A10.14 no longer prints the product-data floor: re-read A11.16's target"
    return float(m.group(1)) / 100


def observed_defects(rows) -> set[tuple[str, str, str]]:
    """The defects product_master shows: each field A2.14's mix plants written NULL, each GTIN whose check digit
    is wrong. `rows` is (sku, gtin14, {field: value})."""
    out = set()
    for sku, gtin, fields in rows:
        out |= {(sku, "missing_field", f) for f, v in fields.items() if v is None}
        if gtin and _gtin14_check_digit(gtin[:13]) != gtin[13:]:
            out.add((sku, "check_digit", "gtin14"))
    return out


def defect_problems(skus, observed, ledger, floor) -> list[str]:
    """The register row's parity: the defective-SKU share at or above A11.16's target (A10.14's floor), and the
    defects the catalogue shows and the defect ledger records the same set."""
    share = len({d[0] for d in observed}) / len(skus)
    bad = [] if share >= floor else [f"defective-SKU share {share:.1%} is under the floor {floor:.0%}"]
    bad += [f"{sku} {kind} {field}: in product_master, not in the ledger" for sku, kind, field in sorted(observed - ledger)]
    bad += [f"{sku} {kind} {field}: in the ledger, not in product_master" for sku, kind, field in sorted(ledger - observed)]
    return bad


def product_defects(conn) -> list[str]:
    fields = sorted(BLANKED)
    with conn.cursor() as cur:
        cur.execute(f"SELECT sku, gtin14, {', '.join(fields)} FROM raw.product_master")
        rows = [(r[0], r[1], dict(zip(fields, r[2:]))) for r in cur.fetchall()]
    return defect_problems([r[0] for r in rows], observed_defects(rows), r7_ledger_check.defect_ledger(conn),
                           defect_floor())


def dtc_returns(conn) -> list[str]:
    def query(sql):
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()
    return own_site_after.register_row(own_site_after.read(query), own_site_after.registry(realism_bundle.load(), ALL_SKUS + LAUNCH_SKUS, SKU_PACKAGING))


def seasonality(conn) -> list[str]:
    with conn.cursor() as cur:
        return season.register_row(cur)


def peaks_and_valleys(conn) -> list[str]:
    def query(sql):
        with conn.cursor() as cur:
            cur.execute(sql)
            return cur.fetchall()
    return sales_trends.problems(query, realism_bundle.load())


def new_product_problems(launches, exits, unmade, floors) -> list[str]:
    """The register row's parity. `launches` are read off accepted submissions, so each has one; `unmade` are the window's
    launches and exits with no production run."""
    bad = [f"{len(got)} {what}, under the floor of {floor:g}" for what, got, floor in
           (("launches", launches, floors[0]), ("catalogue exits", exits, floors[1])) if len(got) < floor]
    return bad + [f"{sku}: no production run" for sku in unmade]


def new_products(conn) -> list[str]:
    return new_product_problems(gates.launches(gates.read_first_listed(conn)), gates.exits(gates.read_catalogue_exits(conn)),
                                gates.read_without_a_run(conn), (gates.launch_floor(), gates.exit_floor(realism_bundle.load())))


def plant_stockout_problems(shorted, rule, waiting, hold=None, loaded=()) -> list[str]:
    """The register row's parity: every line the plant shorted falls in a week the shelf ends empty (A5.21), and every empty
    week has the run that refills it, starts an outage that ends in one, waits on its co-packer's hold (test_production_runs.unrefilled), or was emptied by
    a load whose shipment shows it (`loaded`: test_production_runs.emptied_by_a_load; owner, 2026-12-23)."""
    if not shorted:
        return ["no line shorted at the plant"]
    return ([f"{x}: shorted with stock on the shelf" for x in plant.unstocked_misses(shorted, rule[0])]
            + [f"{x}: empty, with no run and no outage" for x in plant.unrefilled(*rule, waiting=waiting, loaded=loaded, **(hold or {}))])


def plant_stockouts(conn) -> list[str]:
    with conn.cursor() as cur:
        rule, waiting = plant.read_rule(cur)
        hold = plant.read_hold(cur)
        loaded = plant.emptied_by_a_load(rule[0], *plant.read_loads(cur))
    return plant_stockout_problems(rule[5], rule, waiting, hold, loaded)


#: (register row, writer unit(s), the row's parity assertion, its check or None while its writer owes it)
REGISTER = [
    ("Trade promotions", "U11", "every promo type A7.18 registers for each account, at that account; count per "
     "retailer-year in A7.18's band", None),
    ("Promo response", "U11", "the overlay's calendar, response, price movement and assortment churn present in the "
     "seeders; share of measured units on promotion at A7.16", None),
    ("Seasonality", "U10", "monthly index per category in A7.19's band; Q4/Q1 per A7.19 (its Q4 fill dip was dropped, "
     "owner, 2026-12-21)", seasonality),
    ("Peaks and valleys", "U9, U10", "every A2.09 archetype at its share; at-risk and fading decline; delist-risk "
     "and borderline at A2.09's per-retailer counts", peaks_and_valleys),
    ("New products", "U10", "launches at or above A1.10's floor; catalogue exits at or above A11.21's 10th "
     "percentile; each with a run and a submission", new_products),
    ("Out of stocks -- manufacturer", "U9, U10", "stockout weeks reconcile to production timing", plant_stockouts),
    ("Out of stocks -- shelf / voids", "U9", "all three void patterns present; cluster dominant",
     shelf_voids),
    ("Returns -- DTC", "U10", "glass returns above non-glass; every refund reason present", dtc_returns),
    ("Causal fulfillment", "U10, U11", "fill and OTIF in band; R6's five-term decomposition sums exactly", None),
    ("Evidence-tiered disputes", "U11", "outcome distribution by evidence tier in band (A6.20)", None),
    ("Operational chargebacks", "U11", "chargeback dollars reconcile to their triggering events", None),
    ("Remittance residual", "U11", "the residual inside A4.01's pool at A4.19's base, carved pro rata by type",
     None),
    ("Product-data defects", "U9", "defect share at A11.16's target; every defect in the defect ledger",
     product_defects),
    ("Costing layer", "U9", "every costing table populated; every A2.01 SKU costed; PPV and lots present",
     costing_layer),
    ("Canonical lock and drift gate", "U12", "every class A and B consumer repo's refresh green", None),
]


@pytest.mark.db
@pytest.mark.world("final")
@pytest.mark.parametrize("row,writer,parity,check", REGISTER, ids=[r[0] for r in REGISTER])
def test_the_register_row_keeps_parity(db, row, writer, parity, check):
    assert check is not None, f"{row}: owed by {writer} -- {parity}"
    assert check(db) == []


# ---------------------------------------------------------------- the two rows U9 closes: each proven able to fail
LIVE, DARK = WINDOW_END - timedelta(weeks=1), WINDOW_END - timedelta(weeks=WENT_DARK_MIN_WEEKS + 1)
_VOIDS = ([("R1", "GA", "S1", 2023, None, True)] * 3                       # a three-door cell never stocked
          + [("R1", "FL", "S1", 2023, None, True), ("R1", "FL", "S1", 2023, LIVE, True)]   # one door of a live cell
          + [("R2", "TX", "S2", 2024, DARK, True), ("R2", "TX", "S3", 2024, LIVE, True)])


def test_three_void_patterns_with_the_cluster_largest_pass():
    assert void_counts(_VOIDS) == {"cluster": 3, "scatter": 1, "went_dark": 1}
    assert shelf_void_problems(void_counts(_VOIDS)) == []


@pytest.mark.parametrize("drop,shows", [
    (lambda p: p[4] is None and p[1] == "GA", "no cluster voids"),
    (lambda p: p[4] is None and p[1] == "FL", "no scatter voids"),
    (lambda p: p[4] == DARK, "no went_dark voids"),
])
def test_a_missing_void_pattern_fails(drop, shows):
    got = shelf_void_problems(void_counts([p for p in _VOIDS if not drop(p)]))
    assert shows in got


@pytest.mark.parametrize("launches,exits,unmade,shows", [
    (5, 5, [], "5 launches, under the floor of 6"), (6, 4, [], "4 catalogue exits, under the floor of 5"),
    (6, 5, ["S1"], "S1: no production run")])
def test_new_products_fail_one_short_of_a_floor_or_without_a_run(launches, exits, unmade, shows):
    assert new_product_problems(range(6), range(5), [], (6, 5)) == []
    assert new_product_problems(range(launches), range(exits), unmade, (6, 5)) == [shows]


def test_a_plant_stockout_off_its_empty_week_or_never_refilled_fails():
    w = [WINDOW_END - timedelta(weeks=k) for k in (9, 8, 1)]

    def bad(shorted=(("a", w[0]),), empty=(("a", w[0]),), runs=(w[0],), loaded=()):
        return plant_stockout_problems(list(shorted), (list(empty), {"a": list(runs)}, w[2], {}, [], list(shorted)), [], loaded=loaded)
    assert bad() == []
    assert bad(shorted=()) == ["no line shorted at the plant"]
    assert bad(shorted=[("a", w[0]), ("a", w[1])]) == [f"a {w[1]}: shorted with stock on the shelf"]
    assert bad(runs=()) == [f"a {w[0]}: empty, with no run and no outage"]
    assert bad(runs=(), loaded={("a", w[0])}) == []                                         # a load whose shipment shows it
    assert bad(runs=(), loaded={("a", w[1])}) == [f"a {w[0]}: empty, with no run and no outage"]      # another week's load excuses nothing


def test_a_scatter_as_large_as_the_cluster_fails():
    more = _VOIDS + [("R3", "OH", f"S{i}", 2025, None, True) for i in range(3)]   # three one-door cells
    assert "the cluster (3) is not dominant over scatter (4)" in shelf_void_problems(void_counts(more))


def test_a_deauthorized_pair_that_stopped_scanning_is_not_went_dark():
    assert void_counts([("R2", "TX", "S2", 2024, DARK, False)])["went_dark"] == 0


_GOOD = "0" * 13 + _gtin14_check_digit("0" * 13)
_BAD = "0" * 13 + str((int(_gtin14_check_digit("0" * 13)) + 1) % 10)


def _catalogue():
    rows = [(f"S{i}", _GOOD, dict.fromkeys(BLANKED, 1)) for i in range(10)]
    rows[0] = ("S0", _BAD, rows[0][2])
    rows[1] = ("S1", _GOOD, dict(rows[1][2], case_width_in=None))
    return rows


def test_defects_the_ledger_records_at_the_floor_pass():
    rows = _catalogue()
    seen = observed_defects(rows)
    assert seen == {("S0", "check_digit", "gtin14"), ("S1", "missing_field", "case_width_in")}
    assert defect_problems([r[0] for r in rows], seen, set(seen), 0.2) == []


def test_a_defect_the_ledger_misses_or_invents_fails():
    rows = _catalogue()
    seen = observed_defects(rows)
    got = defect_problems([r[0] for r in rows], seen, (seen - {("S1", "missing_field", "case_width_in")})
                          | {("S2", "missing_field", "brand_owner")}, 0.2)
    assert got == ["S1 missing_field case_width_in: in product_master, not in the ledger",
                   "S2 missing_field brand_owner: in the ledger, not in product_master"]


def test_a_defect_share_under_the_floor_fails():
    rows = _catalogue()
    seen = observed_defects(rows)
    assert defect_problems([r[0] for r in rows], seen, seen, 0.25) == [
        "defective-SKU share 20.0% is under the floor 25%"]


def test_the_floor_is_read_from_a10_14():
    assert 0 < defect_floor() < 1
