"""docs/sizing/keystroke_canon.py and keystroke_truth.py on made-up figures: what moves is said, and the answer key stays private. No database."""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / d) for d in ("docs/sizing", "generation", "tests", "scripts")]
import keystroke_canon as canon  # noqa: E402
import keystroke_truth as truth  # noqa: E402

OFF = {"2024 scan dollars": 100.0, "2024 pool, $": 50.0, "2024 pricing_error, points": 12.4, "2023 pricing_error, points": 9.0}


def test_a_printed_figure_moves_at_the_places_it_prints_and_a_missing_one_is_said():
    printed = {"a.b": Decimal("35.0"), "a.c": Decimal("7.25"), "a.d": Decimal("1")}
    lines = canon.canon({"a.b": "35.0037", "a.c": "7.251"}, {"a.b": "34.985", "a.c": "7.244", "a.d": "1"}, printed)
    assert lines == ["3 printed figures. Digits differ in 1:", "  a.c: 7.25 off, 7.24 on", "not in both worlds: a.d"]


def test_each_line_says_if_it_moves_and_a_whole_point_is_found():
    on = {**OFF, "2024 pricing_error, points": 12.6}
    assert [x.endswith("MOVES") for x in canon.table(OFF, on)] == [False, False, True, False] and len(canon.table(OFF, on, "2024")) == 3
    assert canon.whole_points(OFF, on) == ["2024 pricing_error, points"] and canon.whole_points(OFF, {**OFF, "2023 pricing_error, points": 1.0}) == []
    with pytest.raises(SystemExit):
        canon.table(OFF, {})


def test_two_files_of_one_world_are_refused(tmp_path):
    world = {"tables": {"raw.scan_data": 1}, "keys": {}, "probes": dict.fromkeys(canon.PROBES, OFF)}
    for name, change in (("off", {}), ("same", {}), ("bare", {"probes": {}})):
        (tmp_path / name).write_text(json.dumps({**world, **change}))
    with pytest.raises(SystemExit, match="one world"):
        canon.main([str(tmp_path / "off"), str(tmp_path / "same")])
    with pytest.raises(SystemExit, match="without its probes"):
        canon.main([str(tmp_path / "off"), str(tmp_path / "bare")])


class Cursor:
    def __init__(self, rows):
        self.rows = rows

    def execute(self, *_):
        pass

    def fetchall(self):
        return self.rows


def test_the_two_probes_read_public_rows_and_add_up():
    from probes import deduction_types, dollars_a_door
    assert dollars_a_door.measure(Cursor([(2023, 100.0, 4), (2024, 150.0, 5)])) == {
        "2023 scan dollars": 100.0, "2023 selling doors": 4, "2023 dollars a door": 25.0, "2024 scan dollars": 150.0, "2024 selling doors": 5,
        "2024 dollars a door": 30.0, "2024 change on the year before": 50.0}
    got = deduction_types.measure(Cursor([("raw.retailer_deductions", 2024, "pricing_error", 30.0), ("raw.retailer_deductions", 2024, "slotting", 99.0),
                                          ("raw.retailer_chargebacks", 2024, "late_fee", 10.0)]))
    assert got["2024 pool, $"] == 40.0 and got["2024 pricing_error, points"] == 75.0 and got["2024 late_otif, points"] == 25.0
    assert sum(v for k, v in got.items() if k.endswith("points")) == pytest.approx(100)
    for m in (deduction_types, dollars_a_door):
        assert "truth." not in Path(m.__file__).read_text(encoding="utf-8")


def test_the_answer_key_is_read_in_the_private_repository_alone(monkeypatch):
    for repo in (None, "lailarallc/cinderhaven-data-platform"):
        monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
        if repo:
            monkeypatch.setenv("GITHUB_REPOSITORY", repo)
        for args in (["run"], ["one", "--switch", "on", "--out", "x"]):
            with pytest.raises(SystemExit, match="refusing"):
                truth.main(args)


def test_the_buckets_say_when_a_whole_point_moves():
    off, still, over = ({"2024": dict(zip(("partner", "cinderhaven", "structural"), x))} for x in ((.20, .35, .45), (.198, .353, .449), (.19, .37, .44)))
    assert "no whole point" in truth.buckets(off, still)[-1]
    assert truth.buckets(off, over)[-1] == "  2024's whole points move in: partner, cinderhaven, structural. It goes to the owner"


def test_what_the_move_is_made_of_adds_up_to_the_move():
    off = [["cinderhaven", "A", "fines", None, 25.0], ["structural", "A", "short_ship: no error", "O1", 60.0], ["partner", "B", "pricing_error: x", "O2", 15.0]]
    on = [["cinderhaven", "A", "fines", None, 25.0], ["cinderhaven", "A", "short_ship: a plant short", "O1", 20.0], ["structural", "A", "short_ship: no error", "O3", 65.0],
          ["partner", "B", "pricing_error: x", "O2", 15.0]]
    lines = truth.made_of(off, on, {"O1": "cut"})
    assert lines[0] == "2024's pool: $100 off, $125 on. Cinderhaven's own: $25 off, $45 on"
    assert lines[1] == "its share moves +11.000 points. The lines below add up to +11.000"           # 45 / 125 less 25 / 100
    assert lines[2:] == ["  -13.000  $+65  structural  A  short_ship: no error", "  +12.000  $-60  structural  A  short_ship: no error  [cut]",
                         "  +12.000  $+20  cinderhaven  A  short_ship: a plant short  [cut]",
                         "  in all, cut: +24.000", "  in all, orders the disaster did not touch: -13.000"]
    assert truth.made_of(off, off, {})[1:] == ["its share moves +0.000 points. The lines below add up to +0.000"]


def test_a_worlds_lines_say_the_center_who_was_passed_over_and_what_gave_way():
    on = {"came back": None, "center": ["2024-08-08", 0], "passed": [["2024-08-06", 2, "why"]], "gave way": [{"first": "2024-09-22", "last": "2024-10-05", "$": 12.5}],
          "unsent": {"boxes": 3, "sales": 84.0, "margin": 3.9, "sent": 1097}}
    assert truth.said(0, on) == ["run seed 0: center 1 is taken, by its order of 2024-08-08", "  passed over: center 3, order of 2024-08-06: why",
                                 "  an ordinary Sprouts promotion gave way: 2024-09-22 to 2024-10-05, $12.50",
                                 "  boxes never sent: 3, sales $84.00, margin $3.90. 2024's subscription orders: 1,100 off, 1,097 on"]
    assert "came back (stores)" in truth.said(4, {"came back": "stores"})[0] and "no size fits" in truth.said(4, {"came back": None})[0]
