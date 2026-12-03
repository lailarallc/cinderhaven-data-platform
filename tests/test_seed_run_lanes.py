"""The two-database seed run (tests/seed_runs.py --lanes 2): same progress file, same verdict as one database."""
from __future__ import annotations

import subprocess
import threading

import pytest

import seed_runs
import truth_store
from seed_runs import Gate, Outcome, SeedNotBuilt

SEEDS = [0, 1, 2, 3, 4, 5]


def _world(seed: int) -> dict:
    return {"raw.t": {"rows": seed, "hash": str(seed)}}


def _rebuild(seed: int) -> None:
    if seed == 3:
        raise SeedNotBuilt({"guard": "void_deletion", "retailer": "R", "loss": 0.02, "limit": 0.015})


GATES = [Gate("g", "mean", lambda s: Outcome(True, float(s)), band=lambda n: (0, 10))]


def _lane(calls=None, gate=GATES):
    def lane(seed: int, world_only: bool) -> dict:
        if calls is not None:
            calls.append((seed, world_only))
        if world_only:
            return seed_runs.repeat_entry(seed, _rebuild, _world)
        return seed_runs.seed_entry(seed, _rebuild, gate, _world)
    return lane


def _lines(path) -> list[str]:
    return sorted(path.read_text().splitlines())


def test_two_lanes_give_the_single_runs_record_and_progress_lines(tmp_path):
    one = seed_runs.run(SEEDS, _rebuild, GATES, tmp_path / "one.jsonl", _world)
    two = seed_runs.run_lanes(SEEDS, [_lane(), _lane()], GATES, tmp_path / "two.jsonl")
    assert one == two
    assert _lines(tmp_path / "one.jsonl") == _lines(tmp_path / "two.jsonl")


def test_both_lanes_work_at_once(tmp_path):
    both = threading.Barrier(2, timeout=10)  # passes only if two seeds are in flight together

    def lane(seed, world_only):
        if not world_only and seed < 2:
            both.wait()
        return _lane()(seed, world_only)

    seed_runs.run_lanes([0, 1], [lane, lane], GATES, tmp_path / "p.jsonl")


@pytest.mark.parametrize("first", ["single", "lanes"])
def test_a_run_cut_off_on_one_shape_resumes_on_the_other(tmp_path, first):
    progress, calls = tmp_path / "p.jsonl", []

    def dies(seed):
        if seed == 2:
            raise KeyboardInterrupt
        _rebuild(seed)

    if first == "single":
        with pytest.raises(KeyboardInterrupt):
            seed_runs.run(SEEDS, dies, GATES, progress, _world)
        got = seed_runs.run_lanes(SEEDS, [_lane(calls), _lane(calls)], GATES, progress)
        assert not {0, 1} & {s for s, w in calls if not w}
    else:
        def lane(seed, world_only):
            dies(seed)
            return _lane()(seed, world_only)
        with pytest.raises(KeyboardInterrupt):
            seed_runs.run_lanes(SEEDS, [lane], GATES, progress)
        got = seed_runs.run(SEEDS, _rebuild, GATES, progress, _world)
    assert got == seed_runs.run(SEEDS, _rebuild, GATES, tmp_path / "fresh.jsonl", _world)


def test_a_failing_lane_stops_the_run_and_the_other_lanes_seed_is_saved(tmp_path):
    started = threading.Event()

    def bad(seed, world_only):
        started.wait(10)
        raise RuntimeError("lane died")

    def good(seed, world_only):
        started.set()
        return _lane()(seed, world_only)

    with pytest.raises(RuntimeError, match="lane died"):
        seed_runs.run_lanes(SEEDS, [good, bad], GATES, tmp_path / "p.jsonl")
    done, _ = seed_runs._load_progress(tmp_path / "p.jsonl", seed_runs.inputs_key(), ["g"])
    assert done  # what finished survives; a rerun skips it


def test_the_repeat_runs_on_the_last_lane(tmp_path):
    a, b = [], []
    seed_runs.run_lanes([0, 1], [_lane(a), _lane(b)], GATES, tmp_path / "p.jsonl")
    assert [c for c in b if c[1]] == [(0, True)] and not [c for c in a if c[1]]


def test_lanes_keep_the_single_runs_refusals(tmp_path):
    with pytest.raises(ValueError, match="no gates"):
        seed_runs.run_lanes([0], [_lane()], [], tmp_path / "p.jsonl")
    with pytest.raises(ValueError, match="distinct"):
        seed_runs.run_lanes([0, 0], [_lane()], GATES, tmp_path / "p.jsonl")
    g = Gate("t", "mean", lambda s: Outcome(True, 1.0), reads_truth=True, band=lambda n: (0, 1))
    with pytest.raises(ValueError, match="truth-side store"):
        seed_runs.run_lanes([0], [_lane()], [g], tmp_path / "p.jsonl")


def test_a_lane_that_returns_another_seeds_line_is_refused(tmp_path):
    with pytest.raises(RuntimeError, match="asked for seed"):
        seed_runs.run_lanes([0, 1], [lambda s, w: {"seed": 9, "outcomes": {}}], GATES, tmp_path / "p.jsonl")


def test_the_truth_store_reads_every_lanes_file(tmp_path, monkeypatch):
    monkeypatch.setattr(truth_store, "require_validator", lambda conn: None)

    class Conn:
        def close(self): pass

    main = truth_store.TruthStore(tmp_path / "c-30seeds.jsonl", Conn)
    lane2 = truth_store.TruthStore(tmp_path / "c-30seeds.lane2.jsonl", Conn)
    main.write("g", 0, 1.0)
    lane2.write("g", 1, 2.0)
    truth_store.TruthStore(tmp_path / "other-30seeds.lane2.jsonl", Conn).write("g", 7, 9.0)
    assert main.read("g") == {0: 1.0, 1: 2.0}


def test_a_lane_checkout_is_made_detached_at_the_commit_and_refused_when_dirty(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*a, cwd=repo):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True,
                              capture_output=True, text=True).stdout.strip()

    git("init", "-q")
    (repo / "f").write_text("1")
    git("add", "f")
    git("commit", "-qm", "one")
    commit = git("rev-parse", "HEAD")
    monkeypatch.setattr(seed_runs, "ROOT", repo)
    monkeypatch.setattr(seed_runs, "_git", lambda *a, cwd=repo: git(*a, cwd=cwd))
    assert seed_runs.lane_tree(0, commit) == repo
    tree = seed_runs.lane_tree(1, commit)
    assert tree == tmp_path / "repo-lane2" and git("rev-parse", "HEAD", cwd=tree) == commit
    (tree / "f").write_text("2")
    with pytest.raises(RuntimeError, match="has changes"):
        seed_runs.lane_tree(1, commit)


def test_lane_one_is_the_single_database_and_lane_two_is_the_second(monkeypatch, tmp_path):
    import harness
    monkeypatch.setattr(harness, "HARNESS_ENV", tmp_path / "none")
    monkeypatch.delenv("HARNESS_PG_PORT_2", raising=False)
    assert seed_runs.lane_port(0, {"HARNESS_PG_PORT": "55432"}) == "55432"
    assert seed_runs.lane_port(1, {"HARNESS_PG_PORT": "55432"}) == "55434"
    monkeypatch.setenv("HARNESS_PG_PORT_2", "55999")
    assert seed_runs.lane_port(1, {"HARNESS_PG_PORT": "55432"}) == "55999"
