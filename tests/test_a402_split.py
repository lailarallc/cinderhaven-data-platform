"""tests/a402_split.py on planted rows: each bucket gets its own dollars, and nothing is said in public."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import a402_split as a  # noqa: E402

TYPES = {"short_ship", "pricing_error", "damaged_unsaleables"}
ROWS = [(2024, "pricing_error", 20.0, "retailer", False), (2024, "promo_billback", 5.0, "distributor", False),       # the partner's
        (2024, "damaged_unsaleables", 10.0, "carrier", False), (2024, "short_ship", 15.0, None, True),              # Cinderhaven's
        (2024, "short_ship", 30.0, None, False), (2024, "pricing_error", 10.0, None, True),                          # nobody's
        (2024, "slotting", 99.0, None, False), (2024, "promo_billback", 99.0, None, False)]                          # outside the pool
FINES = [(2024, 10.0)]


def test_each_bucket_takes_its_own_dollars_and_the_three_make_the_pool():
    got = a.split(ROWS, FINES, TYPES)
    assert got == {2024: {"partner": 0.25, "cinderhaven": 0.35, "structural": 0.40}}


@pytest.mark.parametrize("change", [
    [(2024, "pricing_error", 20.0, None, False), *ROWS[1:]],                    # a partner's error nobody named
    [*ROWS[:3], (2024, "short_ship", 15.0, None, False), *ROWS[4:]],            # a short-pay on an order that shipped in full
    [*ROWS[:7], (2024, "promo_billback", 99.0, "retailer", False)],             # a right claim read as a wrong one
])
def test_a_deduction_in_the_wrong_bucket_moves_the_split(change):
    assert a.split(change, FINES, TYPES) != a.split(ROWS, FINES, TYPES)


def test_a_trade_claim_is_in_the_pool_at_its_wrong_part_alone():
    over = 0.25
    at = lambda errors: a.wrong_part(("retailer", 2024, "promo_billback", 125.0, "retailer", errors, False), over)[2]  # noqa: E731
    assert (at(["wrong_rate_claim"]), at(["phantom_promotion", "wrong_rate_claim"]), at(["double_funded_event"])) == (25.0, 125.0, 125.0)
    assert a.wrong_part(("retailer", 2024, "short_ship", 125.0, "retailer", ["short_ship"], False), over)[2] == 125.0


def test_a_year_with_no_pool_has_no_split():
    assert a.split([(2023, "slotting", 5.0, None, False)], [], TYPES) == {}


class _Cursor:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def execute(self, sql, params):
        self.sql = sql

    def fetchall(self):
        if "chargebacks" in self.sql:
            return FINES if "retailer" in self.sql else []
        return [("retailer", *r[:4], r[3] and ["phantom_promotion"], r[4]) for r in ROWS] if "raw.retailer" in self.sql else []


class _Conn(_Cursor):
    def cursor(self):
        return _Cursor()


class _Store(list):
    def write(self, *row):
        self.append(row)


def test_a_worlds_split_goes_to_the_private_store_and_is_not_printed(capfd):
    store = _Store()
    assert a.record(7, _Conn, store) is None
    assert {name for name, _, _ in store} == {f"a402_split[2024 {b}]" for b in a.BUCKETS} and {s for _, s, _ in store} == {7}
    assert abs(sum(v for *_, v in store) - 1) < 1e-9
    out = capfd.readouterr()
    assert out.out == out.err == ""


def test_a_failed_read_names_the_error_and_never_quotes_a_row():
    class Bad(_Cursor):
        def execute(self, sql, params):
            raise ValueError("deduction RD-000001 is the retailer's")

    class BadConn(_Conn):
        def cursor(self):
            return Bad()
    with pytest.raises(RuntimeError) as e:
        a.record(7, BadConn, _Store())
    assert "RD-" not in str(e.value) and e.value.__suppress_context__


def test_a_github_lane_records_no_split(monkeypatch, tmp_path):
    import argparse
    import seed_runs
    said = []
    monkeypatch.setattr(seed_runs, "_platform_gates", lambda: [])
    monkeypatch.setattr(seed_runs, "seed_entry", lambda *a, **k: {})
    monkeypatch.setattr(a, "record", lambda seed, *_: said.append(seed))
    args = argparse.Namespace(lane_seed=3, lane_world_only=False, lane_truth=str(tmp_path / "t.jsonl"), lane_out=str(tmp_path / "o.json"))
    monkeypatch.setenv(seed_runs.ON_GITHUB, "1")
    seed_runs._lane_child(args)
    assert said == []
    monkeypatch.delenv(seed_runs.ON_GITHUB)
    seed_runs._lane_child(args)
    assert said == [3]
