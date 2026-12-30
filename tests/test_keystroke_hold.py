"""docs/sizing/keystroke_hold.py: what it feeds the ledger and what it says of the rows. The ledger itself runs on a runner. No database."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "docs" / "sizing"), str(ROOT / "generation"), str(ROOT / "vendor" / "realism")]
import keystroke_hold as h  # noqa: E402
import realism_bundle  # noqa: E402
import seed_case_pack as k  # noqa: E402
import seed_config as c  # noqa: E402
import shelf_plan  # noqa: E402


BOXES = [date(2024, 8, 18), date(2024, 9, 10), date(2024, 9, 10), date(2024, 11, 20)]       # made up: no site is planned here


@pytest.fixture
def parts(monkeypatch):
    monkeypatch.setattr(c, "RUN_SEED", 2600)                       # already used up, and with an item Kroger lists
    drawn = shelf_plan.chain_shelf, shelf_plan.velocity
    for f in drawn:
        f.cache_clear()
    yield h.expected(realism_bundle.load(), BOXES)
    for f in drawn:
        f.cache_clear()


def test_the_cost_is_whole_on_its_days(parts):
    b, cost = realism_bundle.load(), dict(parts["untimed"])
    for day in BOXES:
        cost[day] -= k.box_margin(b, 1)
    cost = {d: v for d, v in cost.items() if abs(v) > 1e-6}
    listed = next(p["msrp"] for p in c.ALL_SKUS if p["sku"] == k.item()[1])
    assert (min(cost), max(cost), len(cost)) == (date(2024, 8, 12), date(2024, 9, 1), 21) and all(v > 0 for v in cost.values())
    site = 2000 * listed * k.site_margin(b, 1)
    assert sum(cost.values()) > site and cost[date(2024, 8, 12)] - cost[date(2024, 8, 13)] == pytest.approx(sum(cost.values()) - site)


def test_the_jars_are_taken_at_the_dearer_of_the_two_places(parts, monkeypatch):
    b, day = realism_bundle.load(), date(2024, 8, 13)
    sku = k.item()[1]
    listed = next(p["msrp"] for p in c.ALL_SKUS if p["sku"] == sku)
    amazon = max(k.amazon_margin(b, sku, n, 1) / n for n in b.constant("group9_ledger", "PACK_MIX"))
    assert parts["untimed"][day] == pytest.approx(2000 * max(amazon, listed * k.site_margin(b, 1)) / 21)
    monkeypatch.setattr(k, "amazon_margin", lambda _b, _sku, n, _t: 50.0 * n)
    assert h.expected(b, [])["untimed"][day] == pytest.approx(2000 * 50 / 21)


def test_every_box_never_sent_is_in_the_deciding_line_whole_on_its_own_day(parts, monkeypatch):
    b, none = realism_bundle.load(), h.expected(realism_bundle.load(), [])
    box = k.box_margin(b, 1)
    assert 0 < box < k.site_margin(b, 1) * 28                                # a subscription order's: less than a one-time order keeps of as many dollars
    for part in parts:
        more = {d: v - none[part].get(d, 0) for d, v in parts[part].items() if abs(v - none[part].get(d, 0)) > 1e-6}
        assert more == pytest.approx({date(2024, 8, 18): box, date(2024, 9, 10): 2 * box, date(2024, 11, 20): box}), part


def test_the_days_are_the_builds_own_and_none_at_all_stops_the_run(monkeypatch):
    import price_inversion_shops
    import seed_own_site
    from test_case_pack import SKU, subscribers
    rows, subs, boxes = subscribers()
    monkeypatch.setattr(price_inversion_shops, "doors", lambda: None)
    monkeypatch.setattr(seed_own_site, "plan", lambda _b, _d: {"orders": boxes, "subscriptions": subs, "cancellations": rows})
    monkeypatch.setattr(k, "item", lambda: (1, SKU))
    assert h.unsent(None) == [o["at"].date() for o in k.leave(rows, subs, boxes, SKU)[2]] != []
    monkeypatch.setattr(c, "RUN_SEED", 0)
    monkeypatch.setattr(h, "basis", lambda _f: None)
    monkeypatch.setattr(h.promo_cash, "setup", lambda: None)
    monkeypatch.setattr(h, "unsent", lambda _b: [])
    with pytest.raises(SystemExit, match="no box stops at run seed 0"):
        h.main()


def test_the_deductions_timing_is_in_the_deciding_line_and_adds_nothing_to_the_year(parts):
    cost, untimed = parts["cost"], parts["untimed"]
    assert sum(cost.values()) == pytest.approx(sum(untimed.values())) and (min(cost), max(cost), len(cost)) == (date(2024, 1, 1), date(2024, 12, 31), 366)
    took = sum(parts["deduction"].values()) - sum(untimed.values())
    extra = {d: v - untimed.get(d, 0) for d, v in cost.items()}
    assert took > 0 and extra.pop(date(2024, 9, 9)) == pytest.approx(took * 365 / 366) and all(v == pytest.approx(-took / 366) for v in extra.values())
    short = lambda day: sum(v - untimed.get(d, 0) for d, v in cost.items() if d <= day)  # noqa: E731
    assert short(date(2024, 9, 9)) > short(date(2024, 11, 28)) > 0 > short(date(2024, 9, 8))              # late money: most of it short just after its day


def test_what_is_beside_it_never_decides(parts):
    assert sum(parts["landing"].values()) == pytest.approx(parts["untimed"][date(2024, 8, 12)] - parts["untimed"][date(2024, 8, 13)]
                                                           + len(BOXES) * k.box_margin(realism_bundle.load(), 1))     # the year is held: the cut lines and the boxes are left
    assert max(parts["landing"]) == date(2024, 12, 31)
    extra = {d: v - parts["untimed"].get(d, 0) for d, v in parts["deduction"].items() if v != parts["untimed"].get(d)}
    assert list(extra) == [date(2024, 9, 9)] and extra[date(2024, 9, 9)] > 0
    rows = h.jobs(parts)
    assert [n.endswith("DECIDES") for n, *_ in rows] == [True, False, True] + [False] * 6
    assert [len(e) for _, e, _ in rows] == [0, len(h.EARLIER), len(h.EARLIER), 0, 0, 0] + [len(h.EARLIER)] * 3
    assert all(dated is parts["cost"] for n, _, dated in rows if n.endswith("DECIDES"))


def test_the_ledger_is_the_basis_or_nothing_runs(tmp_path, monkeypatch):
    """The sizing is of the rows signed at BASIS. The vendored ledger was signed again on 2026-12-29, so the sizing refuses it too."""
    signed = ROOT / "vendor" / "realism"
    with pytest.raises(SystemExit, match="not the one at spec commit"):
        h.basis(str(signed))
    monkeypatch.setattr(h, "LEDGER", h.hashlib.sha256((signed / "group9_ledger.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest())
    h.basis(str(signed))
    (tmp_path / "group9_ledger.py").write_text("GROSS = 0\n")
    with pytest.raises(SystemExit, match="not the one at spec commit"):
        h.basis(str(tmp_path))


GOOD = ("signed rows", date(2024, 11, 28), "5.995 on 2024-12-01", "-0.5917 / -0.9882 / -1.1812")


def test_the_signed_line_comes_back_or_it_stops():
    assert h.is_signed(GOOD)
    for i, bad in ((1, date(2024, 11, 27)), (2, "5.996 on 2024-12-01"), (3, "-0.5917 / -0.9882 / -1.1830")):
        assert not h.is_signed(tuple(bad if j == i else x for j, x in enumerate(GOOD)))


def test_the_verdict_reads_both_runs():
    row = lambda day: ("x", date(2024, 11, day), "", "")  # noqa: E731
    assert "does not move" in h.verdict([row(28), row(28), row(15), row(15)])
    assert h.verdict([row(28), row(27), row(15), row(15)]) == "the first hold moves alone: it is the owner's"
    assert "after section 1a" in h.verdict([row(28), row(28), row(15), row(14)])


def test_no_line_names_the_item(parts):
    assert "CHP-" not in h.said(parts) and "expected" in h.said(parts) and "seed 0" in h.said(parts)


def test_a_deduction_as_built_takes_the_place_of_the_expected_one(parts):
    b = realism_bundle.load()
    built, day = h.expected(b, BOXES, 90_000.0), k.SCRIPTED.deducted
    assert built["untimed"] == parts["untimed"] and sum(built["cost"].values()) == pytest.approx(sum(parts["cost"].values()))      # the year's total is held
    assert built["deduction"][day] - built["untimed"].get(day, 0.0) == pytest.approx(90_000)
    assert built["cost"][day] - built["untimed"].get(day, 0.0) == pytest.approx(90_000 * 365 / 366)


def test_the_built_amount_is_taken_in_the_private_repository_alone(monkeypatch):
    monkeypatch.setattr(c, "RUN_SEED", 0)
    monkeypatch.setenv("GITHUB_REPOSITORY", "lailarallc/cinderhaven-data-platform")
    with pytest.raises(SystemExit, match="answer key"):
        h.main(90_000.0)


def test_the_built_deduction_is_the_disasters_rows_alone():
    import keystroke_truth as truth
    rows = [["cinderhaven", "RET-WALMART", "pricing_error: case_pack_keystroke", "O1", 90.5], ["partner", "RET-WALMART", "pricing_error: stale", "O2", 7.0]]
    assert truth.as_built(rows) == 90.5
