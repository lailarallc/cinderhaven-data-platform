"""Cheaper seed runs (owner, 2026-12-17): the world cache's key, seed-independent tests, tiers, the disk floor and the
post-run prune. No database: the cache's restore is proven on the harness by the 6-seed comparison run."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

import pytest

import seed_runs
import world_cache
from seed_runs import Gate, Outcome


# ── The world key ───────────────────────────────────────────────────

def _repo(tmp_path):
    def git(*a):
        subprocess.run(["git", *a], cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q")
    git("config", "user.email", "t@t")
    git("config", "user.name", "t")
    for p in world_cache.WORLD_INPUTS:
        f = tmp_path / p
        if "." in f.name and not f.name.startswith("."):
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(p)
        else:
            f.mkdir(parents=True, exist_ok=True)
            (f / "x.py").write_text(p)
    (tmp_path / "tests" / "test_x.py").write_text("t")
    git("add", "-A")
    git("commit", "-q", "-m", "a")
    return git


def _key(tmp_path):
    return world_cache.world_key("16.13", root=tmp_path)


def test_a_change_to_a_generator_changes_the_world_key(tmp_path):
    git = _repo(tmp_path)
    before = _key(tmp_path)
    (tmp_path / "generation" / "x.py").write_text("changed")
    git("commit", "-qam", "b")
    assert _key(tmp_path) != before


@pytest.mark.parametrize("path", ["tests/test_x.py"])
def test_a_change_to_tests_alone_keeps_the_world_key(tmp_path, path):
    git = _repo(tmp_path)
    before = _key(tmp_path)
    (tmp_path / path).write_text("changed")
    git("commit", "-qam", "b")
    assert _key(tmp_path) == before


@pytest.mark.parametrize("path", ["sql/x.py", "cinderhaven/x.py", "vendor/realism/x.py", "requirements.txt",
                                  "tests/harness.py", "tests/world_cache.py"])
def test_every_world_input_moves_the_key(tmp_path, path):
    git = _repo(tmp_path)
    before = _key(tmp_path)
    (tmp_path / path).write_text("changed")
    git("commit", "-qam", "b")
    assert _key(tmp_path) != before


def test_another_postgres_is_another_key(tmp_path):
    _repo(tmp_path)
    assert world_cache.world_key("16.13", root=tmp_path) != world_cache.world_key("17.1", root=tmp_path)


def test_a_world_input_missing_from_the_commit_is_an_error(tmp_path):
    git = _repo(tmp_path)
    git("rm", "-q", "requirements.txt")
    git("commit", "-qm", "b")
    with pytest.raises(ValueError, match="requirements.txt"):
        _key(tmp_path)


def test_the_world_inputs_exist_in_this_repository():
    assert world_cache.world_key("16.13")  # raises if any input left the commit


def test_tests_and_measures_are_not_world_inputs():
    assert not any(p in ("tests", "tests/seed_runs.py", "tests/band_measures.py") for p in world_cache.WORLD_INPUTS)


# ── The cache's records ─────────────────────────────────────────────

def test_a_saved_world_under_another_key_is_a_miss(tmp_path):
    c = world_cache.WorldCache({}, "a" * 64, directory=tmp_path)
    c.dir.mkdir(parents=True)
    (c.dir / "seed-3.dump").write_bytes(b"x")
    (c.dir / "seed-3.json").write_text(json.dumps({"key": "b" * 64}))
    assert not c.has(3) and not c.has(4)
    (c.dir / "seed-3.json").write_text(json.dumps({"key": "a" * 64}))
    assert c.has(3)


def test_a_restore_refuses_a_dump_whose_bytes_changed(tmp_path):
    c = world_cache.WorldCache({}, "a" * 64, directory=tmp_path)
    c.dir.mkdir(parents=True)
    (c.dir / "seed-1.dump").write_bytes(b"saved")
    (c.dir / "seed-1.json").write_text(json.dumps({"key": "a" * 64, "sha256": "0" * 64}))
    with pytest.raises(world_cache.CacheMismatch, match="SHA-256"):
        c.restore(1, lambda: {})


def test_eviction_keeps_the_newest_keys_and_deletes_only_cache_files(tmp_path):
    for i, k in enumerate(("old1", "old2", "mid", "new")):
        d = tmp_path / k
        d.mkdir()
        (d / "seed-0.dump").write_bytes(b"x")
        if k == "old1":
            (d / "notes.txt").write_text("not the cache's")
        os.utime(d, (i, i))
    c = world_cache.WorldCache({}, "new" + "0" * 61, directory=tmp_path)
    c.dir = tmp_path / "new"
    c._evict_old_keys()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["mid", "new", "old1"]


# ── The rebuild: cache hit, miss, refusal, fresh repeat ─────────────

class _FakeCache:
    def __init__(self, saved=None):
        self.saved = dict(saved or {})
        self.key = "k" * 64
        self.restored = []

    def has(self, seed):
        return seed in self.saved

    def meta(self, seed):
        return self.saved[seed]

    def restore(self, seed, world_of):
        self.restored.append(seed)
        return self.saved[seed]

    def save(self, seed, world, not_built, commit):
        self.saved[seed] = {"world": world() if callable(world) else world, "not_built": not_built}


@pytest.fixture
def platform(monkeypatch):
    import harness
    built = []
    monkeypatch.setattr(harness, "harness_values", lambda: {})
    monkeypatch.setattr(harness, "apply_roles", lambda v: None)
    monkeypatch.setattr(seed_runs, "_hash_world", lambda: {"raw.t": {"rows": 1, "hash": "h"}})
    trips = {}

    def build(seed):
        built.append(seed)
        return trips.get(seed)
    monkeypatch.setattr(seed_runs, "_build", build)
    monkeypatch.setattr(seed_runs, "_collect", lambda seed: [])
    monkeypatch.setattr(seed_runs, "_COLLECTING", {})
    return built, trips, monkeypatch


def test_a_cached_world_is_restored_not_built(platform):
    built, _, mp = platform
    cache = _FakeCache({2: {"world": {"w": 2}, "not_built": None}})
    mp.setattr(seed_runs, "_world_cache", lambda: cache)
    seed_runs._platform_rebuild(2)
    assert built == [] and cache.restored == [2] and seed_runs._platform_world(2) == {"w": 2}


def test_a_miss_builds_and_saves(platform):
    built, _, mp = platform
    cache = _FakeCache()
    mp.setattr(seed_runs, "_world_cache", lambda: cache)
    seed_runs._platform_rebuild(5)
    world = seed_runs._platform_world(5)  # waits for the save
    assert built == [5] and cache.saved[5] == {"world": world, "not_built": None}


def test_a_save_that_fails_stops_the_seed_before_any_acceptance_test(platform):
    _, _, mp = platform
    cache = _FakeCache()

    def broken(*_a):
        raise RuntimeError("the disk is full")
    cache.save = broken
    mp.setattr(seed_runs, "_world_cache", lambda: cache)
    tested = []
    with pytest.raises(RuntimeError, match="the disk is full"):
        seed_runs.seed_entry(5, seed_runs._platform_rebuild, [], seed_runs._platform_world, accept=tested.append)
    assert tested == []


def test_every_foreign_key_taken_off_for_the_load_goes_back_on(monkeypatch):
    import seed_all
    keys = [("raw.a", "a_fk", "FOREIGN KEY (x) REFERENCES raw.b(x)"), ("costing.c", "c_fk", "FOREIGN KEY (y) ...")]
    ran = []

    class Conn:
        def cursor(self): return self
        def execute(self, sql): ran.append(sql)
        def fetchall(self): return keys
        def commit(self): pass
        def close(self): pass
    taken = seed_all.detach_foreign_keys(Conn())
    assert "n.nspname IN ('raw', 'costing')" in ran[0] and len(ran) == 1 + len(keys)
    ran.clear()
    for schema in ("raw", "costing"):  # the two main() puts back
        seed_all.attach_foreign_keys(Conn(), taken, schema)
    assert ran == [f"ALTER TABLE {t} ADD CONSTRAINT {n} {d}" for t, n, d in keys]


def test_a_dbt_refusal_is_saved_with_its_world_and_raises_both_times(platform):
    built, trips, mp = platform
    trips[7] = {"guard": "dbt_tests", "tests": ["t"]}
    cache = _FakeCache()
    mp.setattr(seed_runs, "_world_cache", lambda: cache)
    for _ in range(2):
        with pytest.raises(seed_runs.SeedNotBuilt):
            seed_runs._platform_rebuild(7)
    assert built == [7] and cache.restored == [7]


def test_a_generator_refusal_restores_nothing(platform):
    built, _, mp = platform
    cache = _FakeCache({9: {"world": None, "not_built": {"guard": "void_deletion"}}})
    mp.setattr(seed_runs, "_world_cache", lambda: cache)
    with pytest.raises(seed_runs.SeedNotBuilt):
        seed_runs._platform_rebuild(9)
    assert built == [] and cache.restored == []


def test_the_repeat_is_always_a_fresh_build(platform):
    built, _, mp = platform
    cache = _FakeCache({0: {"world": {"w": 0}, "not_built": None}})
    mp.setattr(seed_runs, "_world_cache", lambda: cache)
    seed_runs._platform_rebuild_fresh(0)
    assert built == [0] and cache.restored == []


def test_the_cache_can_be_turned_off_for_the_comparison_run(monkeypatch):
    monkeypatch.setenv("CINDERHAVEN_WORLD_CACHE_OFF", "1")
    assert seed_runs._world_cache() is None


def test_run_hands_the_repeat_to_the_repeat_rebuild(tmp_path):
    calls = []
    rec = seed_runs.run([0, 1], lambda s: calls.append(("cached", s)),
                        [Gate("g", "hard", lambda s: Outcome(True))], tmp_path / "p.jsonl",
                        lambda s: {"t": {"rows": s, "hash": str(s)}},
                        repeat_rebuild=lambda s: calls.append(("fresh", s)))
    assert calls == [("cached", 0), ("cached", 1), ("fresh", 0)] and rec.repeat["repeat_of"] == 0


# ── Seed-independent tests ──────────────────────────────────────────

def test_classify_keeps_only_tests_that_passed_both_ways_and_never_read_the_seed():
    with_db = {"m.py::a": "passed", "m.py::b": "passed", "m.py::c": "xfailed", "s.py::d": "passed"}
    without = {"m.py::a": "passed", "m.py::b": "failed", "m.py::c": "xfailed", "s.py::d": "passed"}
    import classify_seed_dependence as c
    assert c.classify(with_db, without, lambda mod: mod == "s.py") == ["m.py::a"]


def _not_tests(listed: list[str]) -> list[str]:
    """The listed names no collected test has, but for their parameters: GitHub's pytest is newer than this PC's and names a long one another way."""
    have = {t.partition("[")[0] for t in seed_runs.acceptance_suite()}
    return sorted(t for t in set(listed) if t.partition("[")[0] not in have)


def test_every_name_on_the_proven_list_is_a_test():
    """A renamed test falls off the list unseen, and a later test could take its old name. Red: start by-hand.yml's `classify` job and commit
    what it sends."""
    listed = json.loads((seed_runs.ROOT / "tests" / "acceptance" / "seed_independent.json").read_text(encoding="utf-8"))["tests"]
    assert _not_tests([*listed, "tests/acceptance/test_canonical_channels.py::test_renamed"]) == ["tests/acceptance/test_canonical_channels.py::test_renamed"]


def test_seed_independent_tests_run_at_seed_0_only_and_there_with_no_database(monkeypatch):
    import harness
    monkeypatch.setattr(harness, "harness_values", lambda: {"HARNESS_PG_PORT": "55432"})
    monkeypatch.setattr(harness, "guard", lambda v: None)
    runs = []

    class Fake:
        def __init__(self, seed, marks, vals, may_be_empty=False, extra=None):
            runs.append((seed, marks, vals["HARNESS_PG_PORT"]))
            self.marks = marks

        def start(self): pass
        def stop(self): pass

        def outcomes(self):
            return {"dep": "passed"} if "and not seed_independent" in self.marks else {"ind": "passed",
                                                                                      "s0": "seed 0 only"}
    monkeypatch.setattr(seed_runs, "PytestRun", Fake)
    assert seed_runs._platform_acceptance(0) == {"dep": "passed", "ind": "passed"}
    assert runs[-1] == (0, "acceptance and not pages and seed_independent", seed_runs.NO_WORLD_PORT)
    runs.clear()
    seed_runs._platform_acceptance(3)
    assert runs == [(3, "acceptance and not pages and not seed0 and not seed_independent", "55432")]


HELD = '''
import pytest
@pytest.mark.acceptance
@pytest.mark.seed_independent
def test_i(): pass
@pytest.mark.acceptance
def test_d(): pass
'''


def test_the_plugin_names_a_held_back_seed_independent_test(tmp_path):
    (tmp_path / "test_p.py").write_text(HELD)
    (tmp_path / "pytest.ini").write_text("[pytest]\nmarkers =\n    acceptance: a\n    seed_independent: s\n")
    out = tmp_path / "o.json"
    env = {**os.environ, "CINDERHAVEN_OUTCOMES": str(out), "PYTHONPATH": str(seed_runs.ROOT / "tests")}
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "acceptance_outcomes", "-m",
                    "acceptance and not seed_independent", "test_p.py"], cwd=tmp_path, env=env, capture_output=True,
                   timeout=120)
    got = {k.split("::")[1]: v for k, v in json.loads(out.read_text()).items()}
    assert got == {"test_i": "seed 0 only", "test_d": "passed"}


def test_a_seed_independent_test_held_back_at_other_seeds_is_judged_right():
    rec = seed_runs.RunRecord(commit="c", seeds=[0, 1], acceptance={0: {"i": "passed"}, 1: {"i": "seed 0 only"}})
    assert seed_runs.acceptance_verdict(rec)["passed"]


def test_the_listed_tests_are_marked_at_collection():
    import conftest
    listed = conftest._seed_independent()
    assert all("::" in t and t.startswith("tests/") for t in listed)


# ── Tiers, the disk floor ────────────────────────────────

def test_the_tiers_are_six_mid_unit_and_the_ruled_thirty_at_close():
    assert seed_runs.TIERS == {"mid": 6, "measure": seed_runs.RULED_SEED_COUNT, "close": seed_runs.RULED_SEED_COUNT} and seed_runs.RULED_SEED_COUNT == 30


def test_a_repeat_run_stops_before_it_starts_under_forty_gigabytes_and_seed_0_does_not(monkeypatch, capsys):
    monkeypatch.setenv(seed_runs.ON_GITHUB, "1")     # off GitHub no build starts at all (test_ci_seeds.py)
    monkeypatch.setattr(seed_runs, "disk_free", lambda: 39 * 1024 ** 3)
    started = []
    monkeypatch.setattr(seed_runs, "_main_run", lambda args: started.append(args) or 0)
    assert seed_runs.main(["--repeat", "3"]) == 2
    assert started == [] and "40 GB" in capsys.readouterr().err
    assert seed_runs.main(["--seeds", "1"]) == 0 and len(started) == 1


def test_no_acceptance_test_starts_before_the_run_says_go(tmp_path):
    """A seed's tests are collected while its world is still being hashed and measured, and wait for that to end."""
    read, ran, out, go = (tmp_path / n for n in ("read", "ran", "o.json", "go"))
    (tmp_path / "test_p.py").write_text(f"from pathlib import Path\nPath({str(read)!r}).touch()\n"
                                        f"def test_a(): Path({str(ran)!r}).touch()\n")
    (tmp_path / "pytest.ini").write_text("[pytest]\n")
    env = {**os.environ, "CINDERHAVEN_OUTCOMES": str(out), "CINDERHAVEN_WAIT_FOR": str(go),
           "PYTHONPATH": str(seed_runs.ROOT / "tests")}
    p = subprocess.Popen([sys.executable, "-m", "pytest", "-p", "acceptance_outcomes", str(tmp_path)], cwd=tmp_path,
                         env=env, stdout=subprocess.DEVNULL)
    try:
        end = time.time() + 60
        while not read.exists() and time.time() < end:  # the file is imported: collecting is under way
            time.sleep(0.05)
        assert read.exists()
        with pytest.raises(subprocess.TimeoutExpired):
            p.wait(1.5)
        assert not ran.exists()
        go.touch()
        assert p.wait(60) == 0 and ran.exists()
    finally:
        p.kill()


def test_gates_run_at_once_give_the_record_gates_run_in_turn_give():
    calls = []

    def measure():
        calls.append(1)
        return {"a": 1.0, "b": 2.0}
    kept = seed_runs.once_a_seed(measure)
    gates = [Gate(k, "hard", lambda s, k=k: Outcome(passed=k == "a", statistic=kept(s)[k])) for k in ("a", "b")]
    one = seed_runs.seed_entry(4, lambda s: None, gates)
    assert seed_runs.seed_entry(4, lambda s: None, gates, workers=8) == one
    assert list(one["outcomes"]) == ["a", "b"] and calls == [1]
    kept(5)
    assert calls == [1, 1]  # another seed is measured again
