"""docs/sizing/promo_timing.py: each option keeps every row the built calendar keeps, on this run seed's own calendar, and moves what it says it does.
The table's own stops, on made-up results. No figure here is a size: those come from the script. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

import promo_calendar as pc
import realism_bundle
import seed_case_pack
import seed_promo_calendar as cal

sys.path.append(str(Path(__file__).resolve().parents[1] / "docs" / "sizing"))
import promo_hold_seeds as holds  # noqa: E402
import promo_timing as pt  # noqa: E402

B = realism_bundle.load()


@pytest.fixture(scope="module", autouse=True)
def _without_disaster_1():
    """The ordinary calendar's rows. Sprouts' price match beside them is test_disaster_1_link.py's."""
    with pytest.MonkeyPatch.context() as m:
        m.setattr(seed_case_pack, "CASE_PACK_ON", False)
        yield


@pytest.fixture(scope="module")
def worlds():
    """{option: (this run seed's calendar, the places left as built)}"""
    honest, out = cal.lay_out, {}
    for option in pt.OPTIONS:
        pt.LEFT.clear()
        try:
            pt.place(option)
            out[option] = pc.offline(B), len(set(pt.LEFT))
        finally:
            cal.lay_out = honest
    return out


def last_quarter(world) -> float:
    n = pt.gifting_weeks(world["events"])
    return sum(n[m - 1] for m in pt.QUARTER) / sum(n)


@pytest.mark.parametrize("option", pt.OPTIONS)
def test_an_option_keeps_every_row_and_moves_no_count(worlds, option):
    world, built = worlds[option][0], worlds["chance"][0]
    assert {k: v[:3] for k, v in pc.problems(world, B).items() if v} == {}
    count = lambda w: {k: len(v) for k, v in pc.by(pc.events(w), "account", lambda e: pc.year_of(e["first"]), "type").items()}  # noqa: E731
    assert count(world) == count(built) and world["windows"] == built["windows"]


def test_chance_is_the_built_calendar_and_the_others_are_not(worlds):
    assert worlds["chance"][0]["events"] == pc.offline(B)["events"]
    assert all(worlds[o][0]["events"] != worlds["chance"][0]["events"] for o in pt.OPTIONS[1:])


def test_ahead_puts_gifting_in_the_last_quarter_the_more_the_later(worlds):
    assert last_quarter(worlds["ahead, most"][0]) > max(0.4, last_quarter(worlds["ahead, one"][0]), last_quarter(worlds["chance"][0]))
    months = pc.by([e for e in pc.events(worlds["ahead, one"][0]) if pt.is_gifting(e["sku"])], "account", "sku", lambda e: pc.year_of(e["first"]))
    late = sum(any(e["first"].month >= 9 for e in v) for v in months.values())
    assert late >= len(months) - 2 * worlds["ahead, one"][1] and late > 0


def test_an_unknown_option_stops():
    with pytest.raises(SystemExit):
        pt.place("spring")


def made(**changes) -> list[dict]:
    line = {k: [1.0] * 3 for k in ("measured units at a promoted price, %", "all six allowances at the middle rates, % of gross", "billback and MCB, % of gross",
                                   "billback and MCB, $000")}
    f = {"gifting Q4/Q1, season as scanned": 1.0, "gifting Q4/Q1, everyday sales": 1.2, "lines": line, "pos": {"with": 10}, "ordered": {"with": dict.fromkeys(pt.YEARS, 1e6)},
         "last quarter": dict.fromkeys(pt.YEARS, 0.25), "net": "2024-11-01", "goods": "2024-11-02", "left as built": 0, "gifting weeks": [1] * 12}
    return [f | {"seed": s, "option": o} | (changes if o == "season" and s == 1 else {}) for s in range(3) for o in pt.OPTIONS]


def test_the_table_names_both_seasons_and_counts_the_holds_by_seed():
    said = pt.table(made(net="2025-01-01"))
    assert "SEASON AS SCANNED" in said and "EVERYDAY SALES" in said
    assert "season         2024-11-01 to 2025-01-01; 0 earlier, 2 the same, 1 later; not in 2024: 1" in said


def test_the_table_stops_if_an_option_moves_everyday_sales_or_holds_other_seeds():
    with pytest.raises(SystemExit, match="everyday"):
        pt.table(made(**{"gifting Q4/Q1, everyday sales": 1.21}))
    with pytest.raises(SystemExit, match="same seeds"):
        pt.table(made()[1:])


def test_two_runs_of_the_hold_line_are_compared_by_seed():
    run = lambda c, *days: {s: {"seed": s, "commit": c, "net": d, "goods": "2024-11-28"} for s, d in enumerate(days)}  # noqa: E731
    said = holds.compare(run("a", "2024-11-28", "2024-11-13", "2024-11-28"), run("b", "2024-11-13", "2024-11-13", "2024-12-13"))
    assert "in: 3 seeds, 1 earlier, 1 the same, 1 later than before" in said and "left out: 3 seeds, 0 earlier, 3 the same, 0 later" in said
    with pytest.raises(SystemExit, match="same seeds"):
        holds.compare(run("a", "2024-11-28"), run("b", "2024-11-28", "2024-11-28"))
