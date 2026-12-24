"""The injection frame writes its record in one transaction (plan U11 slice 2). On the harness's built world, rolled back:
the errors here are invented and point at rows the world already holds.

No message names a row's content: a failure says which of the checks failed."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))
import seed_error_injection as inj  # noqa: E402
import seed_retailer  # noqa: E402
from test_error_injection import HIDDEN, OPEN, error, fate  # noqa: E402

pytestmark = pytest.mark.db


@pytest.fixture
def rows(db, monkeypatch):
    monkeypatch.setattr(inj, "STREAMS", ("test",))
    monkeypatch.delenv(inj.WORLD_VAR, raising=False)
    with db.cursor() as cur:
        cur.execute("SELECT deduction_id FROM raw.retailer_deductions ORDER BY 1 LIMIT 4")
        found = [{"deduction_id": i} for (i,) in cur.fetchall()]
    assert len(found) == 4
    return found


def planted(rows):
    def at(row, amount, **kw):
        return inj.Consequence("raw.retailer_deductions", row, amount, **kw)
    return [(error(1), fate(), [at(rows[0], 60.0), at(rows[1], 40.0, prior_value="before", restated_date=error().occurred)]),
            (error(2), fate(**HIDDEN), [at(rows[2], 100.0)]),
            (error(3), fate(resolution="corrected", cost_if_caught=0.40), [at(rows[3], 0.0)]),
            (error(4), fate(**OPEN), [at(rows[2], 100.0)])]


def one(db, query, ids):
    with db.cursor() as cur:
        cur.execute(query, (ids,))
        return cur.fetchall()


def counts(db):
    with db.cursor() as cur:
        cur.execute("SELECT (SELECT count(*) FROM truth.injection_ledger), (SELECT count(*) FROM raw.error_events), "
                    "(SELECT count(*) FROM truth.injection_consequences)")
        return cur.fetchone()


def test_each_error_writes_its_row_its_event_and_its_consequences(db, rows):
    ids = inj.write(db, planted(rows))
    got = one(db, "SELECT resolution, never_detected, expected_cost::float, error_event_id IS NOT NULL, cost_borne_by, "
                  "num_nonnulls(preventable_by, cost_if_caught, benchmark_detection_rate) FROM truth.injection_ledger "
                  "WHERE injection_id = ANY (%s) ORDER BY injection_id", ids)
    assert got == [("corrected_after_consequence", False, 100.0, True, "cinderhaven", 3),
                   ("undetected", True, 100.0, False, "cinderhaven", 3),
                   ("corrected", False, 40.0, True, "cinderhaven", 3),
                   (None, False, 100.0, False, "cinderhaven", 3)]


def test_only_the_errors_somebody_found_reach_raw(db, rows):
    ids = inj.write(db, planted(rows))
    got = one(db, "SELECT l.injection_id, e.financial_impact = l.expected_cost AND e.detected_date = l.detected_date AND "
                  "e.resolution = l.resolution AND e.entity_id = l.entity_id FROM truth.injection_ledger l "
                  "JOIN raw.error_events e ON e.error_id = l.error_event_id WHERE l.injection_id = ANY (%s) ORDER BY 1", ids)
    assert got == [(ids[0], True), (ids[2], True)]


def test_a_cost_still_to_come_leaves_its_event_open_and_the_ledger_whole(db, rows):
    """All of it to come, then part of it: raw says what it holds so far, or nothing, and no resolution."""
    why = "made up: billed after the window"
    at = lambda row, amount, **kw: inj.Consequence("raw.retailer_deductions", row, amount, **kw)  # noqa: E731
    ids = inj.write(db, [(error(1), fate(), [at(rows[0], 100.0, not_in_raw=why)]),
                         (error(2), fate(), [at(rows[1], 30.0), at(rows[2], 70.0, not_in_raw=why)])])
    got = one(db, "SELECT e.financial_impact::float, e.resolution, l.expected_cost::float, l.resolution FROM truth.injection_ledger l "
                  "JOIN raw.error_events e ON e.error_id = l.error_event_id WHERE l.injection_id = ANY (%s) ORDER BY l.injection_id", ids)
    assert got == [(None, None, 100.0, "corrected_after_consequence"), (30.0, None, 100.0, "corrected_after_consequence")]


def test_the_consequences_add_up_to_the_cost_and_keep_what_a_row_said_before(db, rows):
    ids = inj.write(db, planted(rows))
    got = one(db, "SELECT sum(c.amount) = max(l.expected_cost), count(*), count(c.prior_value), count(c.restated_date) "
                  "FROM truth.injection_consequences c JOIN truth.injection_ledger l USING (injection_id) "
                  "WHERE injection_id = ANY (%s) GROUP BY injection_id ORDER BY injection_id", ids)
    assert got == [(True, 2, 1, 1), (True, 1, 0, 0), (True, 2, 0, 0), (True, 1, 0, 0)]


def test_a_defect_that_comes_back_names_the_first(db, rows):
    first = inj.write(db, planted(rows))[0]
    again = [(error(9, recurrence_of=first), fate(), planted(rows)[0][2])]
    ids = inj.write(db, again)
    assert one(db, "SELECT recurrence_of FROM truth.injection_ledger WHERE injection_id = ANY (%s)", ids) == [(first,)]


def test_the_record_is_the_callers_transaction(db, rows):
    before = counts(db)
    inj.write(db, planted(rows))
    assert counts(db) != before
    db.rollback()
    assert counts(db) == before


def test_a_consequence_that_is_not_in_raw_writes_nothing(db, rows):
    before = counts(db)
    batch = planted(rows)
    batch[1][2][0] = inj.Consequence("raw.retailer_deductions", {"deduction_id": "no such row"}, 100.0)
    with pytest.raises(ValueError, match="not there: raw.retailer_deductions$"):
        inj.write(db, batch)
    assert counts(db) == before


def test_the_world_holds_no_error_event_until_the_last_ledger_step_is_on(db):
    with db.cursor() as cur:
        cur.execute("SELECT NOT EXISTS (SELECT 1 FROM raw.error_events)")
        assert cur.fetchone()[0] != inj.LEDGER_ON, "raw.error_events and the switch disagree"


def test_the_stale_file_entries_are_named_off_their_rows(db):
    """Each entry once, always hidden, at the dollars its rows hold, and every one of its rows says undetected. Pass or fail only."""
    try:
        named = seed_retailer.named_stale(db)
        with db.cursor() as cur:
            cur.execute("SELECT count(DISTINCT error_key), sum(expected_cost)::float, bool_and(resolution = 'undetected' AND detected_date IS NULL) "
                        "FROM truth.injection_ledger WHERE error_type = 'stale_price_own_file'")
            entries, dollars, hidden = cur.fetchone()
        for n in named:
            inj.check_error(n.error)
    except Exception as e:
        raise RuntimeError(f"the entries could not be named ({type(e).__name__})") from None
    same = bool(named) and hidden and len(named) == entries and abs(sum(n.error.cost for n in named) - dollars) < 0.005
    assert same, "the entries named are not the ledger's stale-price rows"
