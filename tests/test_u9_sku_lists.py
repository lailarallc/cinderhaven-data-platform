"""U9 R1 step 3c: the SKU-keyed lists are derived from the catalogue and the registry, not re-keyed by hand.

Config-level (no database): archetypes at A2.09's shares on the sellable catalogue with the pinned trial's decliners,
delist-risk and borderline at A2.09's per-retailer counts, and copack's config and schedule on A5.22's modes and
A5.29's runs. Stock is derived from generated orders at seed time; seed_copack's own check covers every size.
"""
from __future__ import annotations

import collections
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generation"))

import realism_bundle  # noqa: E402
import seed_config as c  # noqa: E402

SELLABLE = [p["sku"] for p in c.ALL_SKUS]


def test_every_sellable_size_has_an_archetype_and_nothing_else_does():
    assert sorted(c.SKU_ARCHETYPES) == sorted(SELLABLE)


def test_archetype_counts_are_a209s_shares_by_its_largest_remainder_rule():
    b = realism_bundle.load()
    want = b.largest_remainder(b.constant("group11_compliance", "A209"), len(SELLABLE))
    want = {c._ARCHETYPE_NAME[k]: n for k, n in want.items()}
    got = dict(collections.Counter(c.SKU_ARCHETYPES.values()))
    assert got == want, f"archetype counts {got}, A2.09 on {len(SELLABLE)} SKUs gives {want}"


def test_at_risk_and_fading_are_the_pinned_trials_decliners():
    trial = realism_bundle.load().trial()
    slot = {i: k for i, _r, _m, k in trial["window_start"]["skus"]}
    want = {c.ALL_SKUS[slot[i]]["sku"]: kind for i, kind in trial["decliners"]}
    got = {s: a for s, a in c.SKU_ARCHETYPES.items() if a in ("at_risk", "fading")}
    assert got == want


def test_risk_lists_hold_a209s_per_retailer_counts_and_are_disjoint_within_a_retailer():
    """A2.09's 3-4 and 1-2 a retailer, inside the retailer's own assortment (U9 R5). Costco authorizes A7.26's two
    club packs, so it carries one of each (session call 2026-12-09, a finding for review)."""
    for r in c.DELIST_RISK_SKUS:
        delist, border = c.DELIST_RISK_SKUS[r], c.BORDERLINE_SKUS[r]
        carried = set(c.BANNER_ASSORTMENT[c.RETAILER_BANNER[r]])
        if r == "RET-COSTCO":
            assert (len(delist), len(border)) == (1, 1) and set(delist) | set(border) == carried, r
            continue
        assert 3 <= len(delist) <= 4, f"{r}: {len(delist)} delist-risk SKUs, A2.09 says 3-4"
        assert 1 <= len(border) <= 2, f"{r}: {len(border)} borderline SKUs, A2.09 says 1-2"
        assert len(set(delist) | set(border)) == len(delist) + len(border), f"{r}: a SKU is on both lists"
        assert set(delist) | set(border) <= carried, f"{r}: a risk SKU the retailer does not carry"


def test_the_voids_avoid_exactly_each_retailers_risk_lists():
    """U9 R5 part 2: the voids are drawn on the door plan, so the risk lists no longer avoid a fixed void list; the
    void seeder avoids, at each retailer, the sizes that retailer's two lists curate."""
    assert c.VOID_CURATED_SKUS == {r: set(c.DELIST_RISK_SKUS[r]) | set(c.BORDERLINE_SKUS[r])
                                   for r in c.DELIST_RISK_SKUS}


def test_copack_lead_and_minimum_run_are_a529s_by_the_sizes_a522_mode():
    by_sku = {p["sku"]: p for p in c.ALL_PRODUCTS}
    for sku, _line, lead, cases, _note in c.COPACK_SKU_PRODUCTION_CONFIG:
        p = by_sku[sku]
        assert lead == {"in": 3, "co": 8}[p["mode"]], sku
        units = {"in": 2000, "co": 5000}[p["mode"]]
        assert cases * p["case_pack_qty"] >= units > (cases - 1) * p["case_pack_qty"], sku


def test_a_booked_run_makes_every_live_size_of_its_recipe():
    runs = collections.defaultdict(set)
    for _id, sku, _line, week, _q, _s in c.COPACK_PRODUCTION_SCHEDULE:
        runs[(sku.rsplit("-", 1)[0], week)].add(sku)
    for (base, week), skus in runs.items():
        made = {s for s in c.SIZES_OF_BASE[base] if week < str(c.DISCONTINUED.get(s, date.max))}
        assert skus == made, f"{base} on {week}: runs {sorted(skus)}"


def test_every_size_on_sale_at_the_stock_date_has_a_cover_for_its_stock():
    singles = [p for p in c.ALL_SKUS + c.LAUNCH_SKUS if c.on_sale(p, c.COPACK_STOCK_AS_OF)]
    assert sorted(c.COPACK_COVER_WEEKS) == sorted(p["sku"] for p in singles)


# ---------------------------------------------------------------- the lists held to the pinned trial (DECISIONS 2026-12-20)
LAUNCH_ACCOUNTS = ("Walmart", "Kroger", "WF")     # A10.18


def _trial():
    import realism_bundle
    t = realism_bundle.load().trial()
    name = {i: c.ALL_SKUS[k]["sku"] for i, _r, _m, k in t["window_start"]["skus"]}
    pruned = {name[x["id"]] for x in t["exits"] if x["source"] == "A11.26 pruning"}
    launched = {name[i]: {a for a in t["window_start"]["carried"] if i in t["window_start"]["carried"][a]}
                for i in name if i >= 1000}
    return pruned, {name[i] for i, _k in t["decliners"]}, launched


def test_no_launch_account_carries_a_size_the_trial_prunes():
    """A11.26 discontinues a size only when no launch account carries it."""
    pruned, _, _ = _trial()
    assert len(pruned) == 6
    assert {a: sorted(pruned & set(c.BANNER_ASSORTMENT[a])) for a in LAUNCH_ACCOUNTS} == {a: [] for a in LAUNCH_ACCOUNTS}


def test_a_2022_launch_is_on_the_shelves_the_trial_has_it_on_and_no_other():
    _, _, launched = _trial()
    assert len(launched) == 3
    y1 = {b: set(order[:c.ASSORTMENT_COUNTS[b][0] or max(c.ASSORTMENT_COUNTS[b])]) for b, order in c.BANNER_ASSORTMENT.items()}
    assert {s: {b for b, order in c.BANNER_ASSORTMENT.items() if s in order} for s in launched} == launched
    assert all(s in y1[a] for s, at in launched.items() for a in at)


def test_no_archetype_contradicts_the_trial():
    """A size pruned for selling too little is never a star, a moderate or a hidden gem; a launch that lasted is never a slow one."""
    pruned, decliners, launched = _trial()
    assert {c.SKU_ARCHETYPES[s] for s in pruned - decliners} == {"question"}
    assert {c.SKU_ARCHETYPES[s] for s in launched} <= {"star", "moderate"}


def test_each_chain_still_carries_its_registered_count_once_each():
    for b, order in c.BANNER_ASSORTMENT.items():
        assert len(order) == len(set(order)) == max(c.ASSORTMENT_COUNTS[b]), b
