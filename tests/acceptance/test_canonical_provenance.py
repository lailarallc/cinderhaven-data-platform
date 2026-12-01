"""Canonical provenance (plan U7, pre-registered; U12's relock step 4 turns it green). PYTEST_DONT_REWRITE

`tests/canonical_provenance.py`'s wrapper. The planted cases run on a synthetic registry through U5's real
`not_for_citation()`, so they prove the check, not the canon. The real check reads `reference/canonical_values.yml`
and the vendored registry; it is a strict xfail while the yml holds no provenance block, so it fails the moment the
block lands without passing, and U12 drops nothing to turn it on.
"""
from __future__ import annotations

from pathlib import Path

import pytest
import yaml

import canonical_provenance as cp
from check_anchor_coverage import not_for_citation

ROOT = Path(__file__).resolve().parents[2]
CANON = ROOT / "reference" / "canonical_values.yml"
ANCHORS = ROOT / "vendor" / "realism" / "anchors.yml"

#: A synthetic registry: P pinned with no dependency, S a soft unpinned row, D pinned but built on S, B unpinned Tier B.
INDEX = {
    "P": {"status": "pinned"},
    "S": {"status": "decided", "evidence_class": "owner-judgment"},
    "D": {"status": "pinned", "depends_on": ["S"]},
    "B": {"status": "decided", "tier": "B"},
}


def entry(anchors, state, rows=()):
    return {"anchors": list(anchors), "citability": state, "marking_rows": list(rows)}


def run(block, figures=("rev.y1",)):
    return cp.problems(figures, block, INDEX, not_for_citation)


# ---------------------------------------------------------------- planted: one defect each
def test_a_figure_on_pinned_rows_alone_is_clear_and_passes():
    assert run({"rev.y1": entry(["P"], "clear")}) == []


def test_a_figure_on_a_soft_row_through_its_closure_is_marked_by_that_row():
    assert run({"rev.y1": entry(["P", "D"], "marked", ["S"])}) == []


def test_a_tier_b_row_marks_its_figure():
    assert run({"rev.y1": entry(["B"], "marked", ["B"])}) == []


def test_a_figure_with_no_provenance_fails():
    assert run({}) == ["rev.y1: no provenance -- a figure nobody can defend"]


def test_a_figure_naming_no_anchor_fails():
    assert "rev.y1: names no anchor ID" in run({"rev.y1": entry([], "clear")})


def test_an_anchor_missing_from_the_vendored_registry_fails():
    assert run({"rev.y1": entry(["P", "Z9.99"], "clear")}) == ["rev.y1: Z9.99 is not in the vendored registry"]


def test_a_figure_with_no_citability_state_fails():
    assert run({"rev.y1": {"anchors": ["P"]}}) == ["rev.y1: citability None, not one of ('marked', 'clear')"]


def test_a_soft_figure_recorded_clear_fails():
    bad = run({"rev.y1": entry(["D"], "clear")})
    assert "rev.y1: recorded clear, its anchors make it marked" in bad


def test_a_marked_figure_naming_the_wrong_rows_fails():
    assert run({"rev.y1": entry(["D"], "marked", ["D"])}) == ["rev.y1: marking rows ['D'] are not ['S']"]


def test_a_block_entry_for_no_canonical_figure_fails():
    bad = run({"rev.y1": entry(["P"], "clear"), "rev.gone": entry(["P"], "clear")})
    assert bad == ["rev.gone: in the provenance block, not a canonical figure"]


# ---------------------------------------------------------------- the real canon, once U12 writes the block
def _canon():
    return yaml.safe_load(CANON.read_text(encoding="utf-8"))


@pytest.mark.xfail(cp.BLOCK not in _canon(), strict=True, raises=AssertionError,
                   reason="red until U12's relock step 4 writes the provenance block (plan U7)")
def test_every_canonical_figure_has_provenance_in_the_vendored_registry_and_a_citability_state():
    import verify_canonical
    figures = verify_canonical.documented(CANON.read_text(encoding="utf-8"))
    index = {r["anchor_id"]: r for r in yaml.safe_load(ANCHORS.read_text(encoding="utf-8"))}
    block = _canon().get(cp.BLOCK) or {}
    assert cp.BLOCK in verify_canonical.NOT_FIGURES, "the provenance block would be read as figures"
    bad = cp.problems(figures, block, index, not_for_citation)
    assert bad == [], f"{len(bad)} provenance problem(s); first: {bad[0]}"
