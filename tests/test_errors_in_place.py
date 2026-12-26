"""tests/errors_in_place.py leaves a row on its line and changes nothing else. No database."""
from __future__ import annotations

import pytest

import errors_in_place
import seed_po_revisions as po
from test_po_revisions import FINE, OTHER, WRONG, _one


@pytest.mark.parametrize("line, wrong, moves", [(FINE, (WRONG,), True), (WRONG, (WRONG,), False), (None, (WRONG,), False), (FINE, (OTHER,), False)])
def test_a_row_stays_on_the_line_it_was_drawn_for(monkeypatch, line, wrong, moves):
    built = _one(line, wrong=wrong)
    monkeypatch.setattr(po, "_need_a_cause", errors_in_place.in_place)
    monkeypatch.setattr(errors_in_place, "would_move", 0)
    left = _one(line, wrong=wrong)
    row, was = left.rows[1], built.rows[1]
    assert (row.line.sku if row.line else None) == line and errors_in_place.would_move == moves
    assert (row.line.sku if row.line else None) != (was.line.sku if was.line else None) if moves else row.reason == was.reason
    assert [causes for _, causes, _ in left.held] == ([] if moves else [causes for _, causes, _ in built.held])
