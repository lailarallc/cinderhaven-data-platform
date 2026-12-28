"""The order volume writer (plan U13): every account lands on the ladder to the cent, in both pipelines."""
from __future__ import annotations

import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import seed_ladder as lv  # noqa: E402
import realism_bundle  # noqa: E402
import seed_config  # noqa: E402
import seed_distributor  # noqa: E402
import seed_orders  # noqa: E402
import seed_po_revisions  # noqa: E402
import seed_retailer  # noqa: E402
from seed_config import ALL_SKUS, CLUB_SKUS, DISCONTINUED, takes, wholesale_price  # noqa: E402



def _targets(ids):
    return {(a, y): c for a in ids for y, c in lv.account_targets(a).items()}


def _by_year(orders, value):
    got = defaultdict(int)
    for o in orders:
        got[o[1], int(o[3][:4])] += lv.cents(o[value])
    return dict(got)


def _plan(accounts, price):
    """Every account selling every size it has a price for, 900 units a week and falling by 20 a size, until it leaves the catalogue."""
    out = []
    for i, a in enumerate(accounts):
        skus = [p for p in ALL_SKUS + CLUB_SKUS if takes(a, p)]
        units = {p["sku"]: {w: 900 - 20 * j for w in seed_orders.week_ends()
                            if p["available_from"] < w < DISCONTINUED.get(p["sku"], date.max)}
                 for j, p in enumerate(skus)}
        sales = seed_orders.Sales(a, units, {p["sku"]: p["available_from"] for p in skus},
                                  {p["sku"]: DISCONTINUED[p["sku"]] for p in skus if p["sku"] in DISCONTINUED})
        out += [(a, po) for po in seed_orders.plan_account(seed_config.init_rng(100 + i), a, sales,
                                                           lambda s, d, a=a: price(a, s, d))]
    return sorted(out, key=lambda x: (x[1].day, x[0], x[1].ship_to))


def _on_the_ladder(got, want):
    """To the cent, but Costco, whose two packs share one price: to the nearest pack."""
    pack = {("RET-COSTCO", 2025): lv.cents(wholesale_price("RET-COSTCO", CLUB_SKUS[0]["sku"], date(2025, 6, 1))) / 2}
    return set(got) == set(want) and all(abs(got[k] - c) <= pack.get(k, 0) for k, c in want.items())


@pytest.fixture(scope="module")
def retailer():
    drift = seed_retailer.stale_cells()
    price = lambda a, s, d: seed_retailer.invoiced_price(a, s, d, drift)  # noqa: E731
    orders, lines = seed_retailer.generate_orders_and_lines(seed_po_revisions.wholesale(
        _plan([r["retailer_id"] for r in seed_config.RETAILERS], price), price))
    return seed_retailer.stale_price_own_file(orders, lines)


@pytest.fixture(scope="module")
def distributor():
    return seed_distributor.generate_orders_and_lines(seed_po_revisions.wholesale(
        _plan([d["distributor_id"] for d in seed_config.DISTRIBUTORS], wholesale_price), wholesale_price))


def test_every_underbilled_line_has_its_row_and_carries_its_file_entrys_key(retailer):
    """One row a line (owner, 2026-12-02), one key an entry. Pass or fail only: the entries are drawn."""
    _, _, ledger = retailer
    rows = [dict(zip(seed_retailer.LEDGER_COLUMNS, r, strict=True)) for r in ledger]
    own_row = len({r["entity_id"] for r in rows}) == len(rows)
    assert own_row, "two rows for one line, or a line with no row of its own"
    keyed = all(r["error_key"] == f"stale_price_own_file|{r['entity_id'].split('|')[1]}|{r['occurred_date'].year}-Q{(r['occurred_date'].month + 2) // 3}"
                for r in rows)
    assert keyed, "a row's key is not its size and quarter"
    drawn = {f"stale_price_own_file|{s}|{y}-Q{q}" for s, y, q in seed_retailer.stale_cells()}
    known = {r["error_key"] for r in rows} <= drawn
    assert known, "a key names an entry that was not drawn"


def test_every_retailer_year_is_on_the_ladder_after_the_underbilled_lines(retailer):
    orders, _, ledger = retailer
    assert ledger, "no underbilled line, so this proves nothing about them"
    assert _on_the_ladder(_by_year(orders, 6), _targets([r["retailer_id"] for r in seed_config.RETAILERS]))


def test_every_distributor_year_is_on_the_ladder(distributor):
    assert _on_the_ladder(_by_year(distributor[0], 5), _targets([d["distributor_id"] for d in seed_config.DISTRIBUTORS]))


def test_order_totals_are_their_lines(retailer, distributor):
    for orders, lines, units, value in ((*retailer[:2], 5, 6), (*distributor, 4, 5)):
        u, v = defaultdict(int), defaultdict(int)
        for oid, _sku, n, price, total in lines:
            assert n >= 0 and lv.cents(total) == n * lv.cents(price)
            u[oid] += n
            v[oid] += lv.cents(total)
        assert {o[0]: (o[units], lv.cents(o[value])) for o in orders} == {k: (u[k], v[k]) for k in u}


def test_order_numbers_run_in_date_order(retailer, distributor):
    for orders in (retailer[0], distributor[0]):
        assert [o[0] for o in orders] == sorted(o[0] for o in orders)
        assert [o[3] for o in orders] == sorted(o[3] for o in orders)


def test_no_closing_order_stands_out_by_size(retailer):
    """The one order a year that breaks a case is no larger than the largest that does not."""
    pack = {p["sku"]: p["case_pack_qty"] for p in ALL_SKUS + CLUB_SKUS}
    broken = {oid for oid, sku, n, _, _ in retailer[1] if n % pack[sku]}
    assert broken
    whole = defaultdict(int)
    for o in retailer[0]:
        if o[0] not in broken:
            whole[o[1], o[3][:4]] = max(whole[o[1], o[3][:4]], o[5])
    assert [o[0] for o in retailer[0] if o[0] in broken and o[5] > 1.1 * whole[o[1], o[3][:4]]] == []


def test_an_account_off_the_roster_orders_nothing():
    off = {(a, y) for a in lv.SHARE_ACCOUNT for y in (2023, 2024, 2025)} - set(_targets(lv.SHARE_ACCOUNT))
    assert ("RET-COSTCO", 2023) in off and ("DIST-DPI", 2024) in off


def test_a_moved_share_moves_the_target():
    b = realism_bundle.load()
    share = dict(b.constant("group9_ledger", "SHARE"), Walmart=[31, 31, 31])
    moved = lv.account_targets("RET-WALMART", b.patched(("constant", "group9_ledger", "SHARE"), share))
    assert moved[2023] > lv.account_targets("RET-WALMART")[2023]


@pytest.mark.parametrize("left", [100_001, 123_457, 250_000])
def test_a_closing_order_takes_exactly_what_is_left(left):
    price = {"a": 440, "b": 594, "c": 383}
    got = lv.close_exactly([("a", 48), ("b", 96), ("c", 24)], price, left)
    assert sum(u * price[s] for s, u in got) == left and all(u >= 1 for _, u in got)


def test_prices_that_cannot_reach_the_remainder_are_refused():
    assert lv.close_exactly([("a", 48), ("b", 96)], {"a": 440, "b": 660}, 100_001) is None


def test_days_stay_inside_their_year():
    days = lv.order_days(lambda: 1.0)
    assert all(d.year == y for y, (ds, _) in days.items() for d in ds) and date(2023, 1, 1) in days[2023][0]


def test_an_accounts_orders_are_its_a1_01_dollars_over_a5_11s_internal_fill():
    """A1.01 is shipped and invoiced gross: orders stand above it by A5.11's registered fill, read from the bundle, so at
    that fill what ships is the ladder. Moving the fill row moves the orders and nothing else."""
    b = realism_bundle.load()
    fill = b.constant("group10_floors", "A511_INTERNAL")
    for t in range(3):
        assert lv.order_dollars("Walmart", t, b) * fill[t] / 100 == pytest.approx(lv.account_dollars("Walmart", t, b), rel=1e-12)
        assert lv.order_dollars("Walmart", t, b) > lv.account_dollars("Walmart", t, b)
    moved = b.patched(("constant", "group10_floors", "A511_INTERNAL"), [100.0, 100.0, 100.0])
    assert [lv.order_dollars("small", t, moved) for t in range(3)] == pytest.approx(
        [lv.account_dollars("small", t, b) for t in range(3)], rel=1e-12)
    assert lv.account_targets("RET-KROGER")[2025] == lv.cents(lv.order_dollars("Kroger", 2, b))


#: what the data shows, once 2025 is restated: total gross (A1.01's unit) and internal fill (A5.11's). GROSS and A511_INTERNAL stay the plan
SHOWN = re.compile(r"\b(GROSS_SHOWN|A511_SHOWN)\b")
MODULES = ("group8_dtc", "group9_ledger", "group10_floors", "group11_compliance")


def _readers(files) -> list[str]:
    """The files that name what the data shows, by text: the bundle is read by name, as a string. A module's own first line
    for the constant is where it is written, not a reader."""
    return [p.name for p in files if any(SHOWN.search(re.sub(r"^(GROSS_SHOWN|A511_SHOWN)\s*=", "", line))
                                         for line in p.read_text(encoding="utf-8").splitlines())]


def test_nothing_the_build_reads_names_what_the_data_shows(tmp_path):
    """The build aims at the plan (ruling 20261227-2358). If the orders or the ledger read what the last build showed, the next would aim
    at it, and miss again."""
    root = Path(__file__).resolve().parents[1]
    files = sorted((root / "generation").glob("*.py")) + [root / "vendor" / "realism" / f"{m}.py" for m in MODULES]
    assert len(files) > len(MODULES) and _readers(files) == []
    for said, reads in (('b.constant("group9_ledger", "GROSS_SHOWN")[t]', True), ("w = GROSS * F.A511_SHOWN[2]", True),
                        ("GROSS_SHOWN = [1.0, 2.0, 3.0]", False), ('b.constant("group9_ledger", "GROSS")[t]', False)):
        planted = tmp_path / "planted.py"
        planted.write_text(said + "\n", encoding="utf-8")
        assert bool(_readers([planted])) is reads
