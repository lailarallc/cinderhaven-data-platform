"""The before-and-after check of the receiving change (tests/probes/receiving_change.py) and the job that runs it (ci_seeds.py compare),
and a switch turned on for one run. No database."""
from __future__ import annotations

import json
import subprocess
from datetime import date

import pytest

import ci_seeds
from probes import receiving_change as rc

LEVELS = {f"{rc.RATE} 2023": 0.0471234567, f"{rc.GROSS} 2023": 1234567.89, rc.SHARE: 0.1212345, rc.COMPLETE: 0.9123456,
          f"{rc.UNITS} retailer ordered": 1000, f"{rc.UNITS} retailer shipped": 990, f"{rc.CLAIMS}, how many": 72,
          f"{rc.CLAIMS} less deduction_id": 123456789012}


def test_what_may_move_is_sent_as_points_and_no_level_is():
    found, bad = rc.moves(LEVELS, LEVELS | {f"{rc.RATE} 2023": 0.0471734567, rc.COMPLETE: 0.9223456})
    assert found == {f"{rc.RATE} 2023": 0.005, rc.SHARE: 0.0, rc.COMPLETE: 1.0} and bad == []
    sent = json.dumps(found)
    assert not any(str(v)[:6] in sent for v in LEVELS.values())


@pytest.mark.parametrize("key", [k for k in LEVELS if not k.startswith(tuple(rc.MOVES))])
def test_anything_else_that_moves_is_named_without_its_figure(key):
    found, bad = rc.moves(LEVELS, LEVELS | {key: LEVELS[key] + 1})
    assert bad == [f"MOVED: {key}"] and key not in found


def test_two_sides_that_read_different_things_or_no_claim_are_no_pass():
    assert rc.moves(LEVELS, {k: v for k, v in LEVELS.items() if k != rc.SHARE})[1]
    empty = LEVELS | {f"{rc.CLAIMS}, how many": 0}
    assert rc.moves(empty, empty)[1]


CLAIM = ("PAC-0001", "an auditor", date(2024, 1, 1), date(2024, 6, 29), "pricing", 6, "RO-1", "post_audit", date(2024, 6, 29), 10)


@pytest.mark.parametrize("cell", range(len(CLAIM)))
def test_a_claim_with_any_one_cell_changed_has_another_fingerprint(cell):
    other = list(CLAIM)
    other[cell] = "changed"
    assert rc.fingerprint([CLAIM]) == rc.fingerprint([tuple(CLAIM)]) != rc.fingerprint([tuple(other)])


def test_the_claims_are_read_by_what_they_point_at_and_never_by_the_id():
    asked = rc.CLAIMS_SQL.split("FROM")[0]
    assert "deduction_id" not in asked and "d.order_id" in asked
    assert "truth" not in (rc.CLAIMS_SQL + rc.UNITS_SQL + rc.COMPLETE_SQL)


def test_the_probe_reads_its_figures_off_the_rows(monkeypatch):
    import rate_queries
    rows = {2023: [("damaged_unsaleables", 10.0), ("short_ship", 30.0), ("slotting", 500.0)]}
    monkeypatch.setattr(rate_queries, "read_by_year", lambda conn: (rows, {2023: 1000.0}))

    class Cur:
        connection = None

        def execute(self, sql): self.sql = sql
        def fetchone(self): return (0.9,)
        def fetchall(self): return [("retailer", 100, 90, 5)] if self.sql == rc.UNITS_SQL else [CLAIM]
    got = rc.measure(Cur())
    assert got[f"{rc.RATE} 2023"] == pytest.approx(0.04) and got[rc.SHARE] == pytest.approx(0.25)
    assert got[f"{rc.UNITS} retailer shipped"] == 90 and got[f"{rc.CLAIMS}, how many"] == 1
    assert ci_seeds.public_figures(json.loads(json.dumps(got)), "p") == got


# ---------------------------------------------------------------- the job
@pytest.fixture
def two_sides(monkeypatch, tmp_path):
    """compare() with the builds left out: {root: {seed: figures}} in the order it asks."""
    asked = []
    monkeypatch.setattr(ci_seeds, "PRIVATE", tmp_path)

    def add(cmd, **_k):
        (tmp_path / "before" / "tests" / "probes").mkdir(parents=True)
        (tmp_path / "before" / "tests" / "probes" / "receiving_change.py").touch()
        assert cmd[:4] == ["git", "worktree", "add", "--detach"] and cmd[-1] == "origin/u11-s10"
    monkeypatch.setattr(ci_seeds.subprocess, "run", add)

    def run(now):
        def worlds(seeds, child, say, workers, root):
            asked.append((root, child(0)))
            return {s: {"receiving_change": LEVELS} if len(asked) == 1 else now for s in seeds}
        monkeypatch.setattr(ci_seeds, "_each_world", worlds)
        return ci_seeds.compare("origin/u11-s10", [0, 1], "receiving_change"), asked
    return run


def test_each_side_is_built_by_its_own_code_and_only_the_moves_are_printed(two_sides, tmp_path, capsys):
    code, asked = two_sides({"receiving_change": LEVELS | {rc.SHARE: 0.1222345}})
    said = capsys.readouterr().out
    assert code == 0 and [r for r, _ in asked] == [tmp_path / "before", ci_seeds.ROOT]
    assert said.count("the rest stood still") == 2 and "0.1" in said
    assert not any(str(v) in said for v in LEVELS.values())


def test_a_figure_that_must_stand_still_turns_the_job_red(two_sides, capsys):
    assert two_sides({"receiving_change": LEVELS | {f"{rc.CLAIMS} less deduction_id": 5}})[0] == 1
    assert "MOVED: claims less deduction_id" in capsys.readouterr().out


def test_a_refused_build_turns_the_job_red(two_sides):
    assert two_sides({"not_built": {"guard": "void_deletion"}})[0] == 1


@pytest.mark.parametrize("before", ["", "u11-s10; ls", "--force", "origin/../x"])
def test_only_a_pushed_branch_or_a_commit_is_checked_out(before):
    with pytest.raises(ci_seeds.NotPublic):
        ci_seeds.compare(before, [0], "receiving_change")


def test_the_levels_cannot_be_sent_by_the_probe_tier_or_by_seed_0(monkeypatch):
    monkeypatch.setattr(ci_seeds, "_each_world", lambda *a, **k: pytest.fail("a world was built"))
    monkeypatch.setattr(ci_seeds, "lane", lambda *a: pytest.fail("a world was built"))
    for run in (lambda: ci_seeds.probe([0], ["receiving_change"]), lambda: ci_seeds.seed0(["receiving_change"])):
        with pytest.raises(ci_seeds.NotPublic):
            run()


# ---------------------------------------------------------------- a switch for one run
@pytest.fixture
def copy(monkeypatch, tmp_path):
    """A checkout with one switch, off and committed."""
    path = tmp_path / "generation" / "seed_thing.py"
    path.parent.mkdir()
    path.write_bytes(b"THING_ON = False     # off\r\nOTHER_ON = False\r\n")
    for cmd in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"]):
        subprocess.run(["git", "-c", "core.autocrlf=false", *cmd], cwd=tmp_path, check=True, capture_output=True)
    monkeypatch.setattr(ci_seeds, "ROOT", tmp_path)
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    return path


def test_a_switch_goes_on_in_the_runners_copy_and_the_file_says_so(copy):
    assert ci_seeds.switched_on() == []
    assert ci_seeds.switch("seed_thing.THING_ON") == 0
    assert copy.read_bytes() == b"THING_ON = True     # off\r\nOTHER_ON = False\r\n"
    assert ci_seeds.switched_on() == ["THING_ON"]


@pytest.mark.parametrize("name", ["seed_thing.NONE_ON", "seed_none.THING_ON", "../x.THING_ON", "seed_thing.THING", ""])
def test_a_switch_that_is_not_there_stops_the_job(copy, name):
    with pytest.raises(RuntimeError):
        ci_seeds.switch(name)


def test_no_switch_is_turned_on_outside_a_runner(copy, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS")
    with pytest.raises(RuntimeError):
        ci_seeds.switch("seed_thing.THING_ON")
    assert ci_seeds.switched_on() == []


def test_the_residuals_switch_is_one_the_job_can_turn_on():
    text = (ci_seeds.ROOT / "generation" / "seed_remittance_residual.py").read_text(encoding="utf-8")
    assert text.count("\nRESIDUAL_ON = False") == 1


def test_the_compare_tier_covers_the_ruled_seeds_once():
    import yaml
    jobs = yaml.safe_load((ci_seeds.ROOT / ".github" / "workflows" / "seed-runs.yml").read_text(encoding="utf-8"))["jobs"]
    assert jobs["compare"]["strategy"]["matrix"] == jobs["probe"]["strategy"]["matrix"]
