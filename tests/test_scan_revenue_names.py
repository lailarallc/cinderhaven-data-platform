"""tests/scan_revenue_names.py on planted pages and on this repo's own."""
from __future__ import annotations

import pytest

import scan_revenue_names as names

EVERYDAY, PAID = [45_490_000.0, 61_490_000.0], [42_160_000.0, 57_040_000.0]       # made-up figures
E, P = "Store sales at everyday shelf prices", "Store sales at the prices paid"


@pytest.mark.parametrize("page", [
    "Scan revenue was $45.49M.", "Shoppers paid $42.16M, up to $57,040,000.", f"{E}: $45.49M. {P}: $42.16M.",
    f"<td>{E.replace(' at ', ' <b>at</b> ')}</td><td>45,490,000</td><td>**{P}**</td><td>42,160,000</td>", "Nothing here: 145.49M, 45.495M."])
def test_a_page_with_one_figure_or_with_both_names_passes(page):
    assert names.problem(page, EVERYDAY, PAID) is None


@pytest.mark.parametrize("page", [
    "Scan revenue was $45.49M, or $42.16M.", "$61.5M at the shelf against 57,040,000 rung up", f"{E}: $45.49M. Scan revenue: $42.16M.",
    f"{P}: $42.16M, scan revenue $45.5 million", f"{E}, beside scan dollars of 57.0M"])
def test_a_page_with_both_and_a_name_missing_fails(page):
    assert "does not name" in names.problem(page, EVERYDAY, PAID)


def test_an_amount_both_quantities_have_tells_nothing_apart():
    assert names.problem("$45.49M", EVERYDAY, EVERYDAY) is None


def test_a_planted_page_fails_the_run_and_a_record_does_not(tmp_path):
    (tmp_path / "docs" / "plans").mkdir(parents=True)
    (tmp_path / "README.md").write_text("$45.49M", encoding="utf-8")
    (tmp_path / "docs" / "plans" / "p.md").write_text("$45.49M and $42.16M", encoding="utf-8")
    assert names.problems(tmp_path, EVERYDAY, PAID) == []
    (tmp_path / "docs" / "page.html").write_text("<p>$45.49M and $42.16M</p>", encoding="utf-8")
    assert [p.split(":")[0] for p in names.problems(tmp_path, EVERYDAY, PAID)] == ["docs/page.html"]


def test_a_root_with_no_pages_is_no_pass(tmp_path):
    with pytest.raises(SystemExit):
        names.problems(tmp_path, EVERYDAY, PAID)


def test_this_repos_pages_name_both():
    assert names.problems(names.ROOT, names.everyday_dollars(), names.paid_dollars(names.ROOT)) == []
