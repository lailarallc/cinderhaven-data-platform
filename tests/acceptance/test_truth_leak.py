"""Red output carries no truth value (plan U7; spec:04's quarantine). PYTEST_DONT_REWRITE

The one scenario checked while the suites are red, because red is the ledger suite's normal state for a whole phase:
the planted module in tests/fixtures/truth_leak/ fails a comparison and a truth read under CI=true and pytest's
default traceback, and its whole output -- every failure, the short test summary -- holds no truth value.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "fixtures" / "truth_leak"
PLANTED = FIXTURE / "planted_leak.py"


def run_planted(tmp_path, planted=PLANTED):
    ini = tmp_path / "pytest.ini"
    ini.write_text("[pytest]\n", encoding="utf-8")
    env = dict(os.environ, CI="true")
    return subprocess.run([sys.executable, "-m", "pytest", str(planted), "-c", str(ini), "--rootdir",
                           str(planted.parent), "--confcutdir", str(planted.parent), "-p", "no:cacheprovider", "-rA"],
                          capture_output=True, text=True, env=env, timeout=120)


def leaks(out) -> list[str]:
    return [ln for ln in (out.stdout + out.stderr).splitlines() if sentinel() in ln and "SENTINEL = " not in ln]


def sentinel() -> str:
    for line in PLANTED.read_text(encoding="utf-8").splitlines():
        if line.startswith("SENTINEL = "):
            return line.split('"')[1]
    raise AssertionError("the planted module names no SENTINEL")


def test_both_planted_failures_fail(tmp_path):
    out = run_planted(tmp_path)
    assert out.returncode == 1 and "2 failed" in out.stdout, out.stdout[-2000:]


def test_red_output_holds_no_truth_value(tmp_path):
    leaked = leaks(run_planted(tmp_path))
    assert leaked == [], f"{len(leaked)} output line(s) carry the planted truth value"


# ---------------------------------------------------------------- the seed runner's public files (owner, 2026-12-01)
class _Conn:
    """A stand-in connection that answers current_user with its role."""
    def __init__(self, role):
        self.role = role

    def cursor(self):
        conn = self

        class _Cur:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def execute(self, sql):
                pass

            def fetchone(self):
                return (conn.role,)
        return _Cur()

    def close(self):
        pass


#: Planted truth-derived per-seed statistics: distinctive digits, so any public line that carries one is found.
PLANTED_STATS = {0: 4.1592653, 1: 4.1602653, 2: 4.1612653}


def carried(text: str, values) -> list[str]:
    """Each value `text` holds: a whole number token there that is the value as Python prints it, or the value
    rounded to its own printed places, 4 or more."""
    tokens = set(re.findall(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", text))
    shown = [(float(t), len(t.split(".")[1])) for t in tokens if re.fullmatch(r"-?\d+\.\d{4,}", t)]
    return [repr(v) for v in values if repr(v) in tokens
            or any(abs(n - v) <= 0.5 * 10 ** -k + 1e-13 for n, k in shown)]


@pytest.mark.parametrize("places", range(4, 18))
def test_a_value_is_found_at_every_rounding_from_4_places_up(places):
    v = 0.48213796150342871
    assert carried(f'{{"k": [1.5, {v:.{places}f}]}}', [v]) == [repr(v)]
    assert carried(f"mean {-v:.{places}f};", [-v]) == [repr(-v)]


@pytest.mark.parametrize("v", [0.25, 3.0, 4.8213796e-05, -1.5e-07])
def test_a_short_or_exponent_value_is_found_as_printed(v):
    assert carried(json.dumps({"k": [1.5, v]}), [v]) == [repr(v)]


def test_a_number_that_only_starts_like_the_value_is_not_it():
    """385 decimals in a seed's file and 4 values: a shared first four digits turned this red by chance, twice."""
    v = 0.48213796150342871
    for other in ("0.4821996150342871", "0.48214", "10.48213796", "3.0482138", "0.482", "2.1482"):
        assert carried(f'{{"k": {other}}}', [v]) == ([repr(v)] if other == "0.48214" else [])


def _truth_run(tmp_path, capsys, band):
    import seed_runs
    import truth_store
    store = truth_store.TruthStore(tmp_path / "truth_side" / "run.jsonl", lambda: _Conn(truth_store.VALIDATOR))
    gate = seed_runs.Gate("planted_truth_mean", "mean", lambda s: seed_runs.Outcome(True, PLANTED_STATS[s]),
                          reads_truth=True, band=lambda n: band)
    progress = tmp_path / "public" / "progress.jsonl"
    rec = seed_runs.run(sorted(PLANTED_STATS), lambda s: None, [gate], progress, truth_store=store)
    record = seed_runs.write_record(rec, tmp_path / "public")
    out = capsys.readouterr()
    public = progress.read_text(encoding="utf-8") + record.read_text(encoding="utf-8") + out.out + out.err
    return rec, public, store


def test_the_public_progress_file_and_record_carry_no_truth_derived_value(tmp_path, capsys):
    rec, public, store = _truth_run(tmp_path, capsys, band=(0.0, 10.0))
    mean = sum(PLANTED_STATS.values()) / len(PLANTED_STATS)
    assert carried(public, list(PLANTED_STATS.values()) + [mean]) == [], "a truth-derived value left the store"
    assert rec.verdicts["planted_truth_mean"] == {"kind": "mean", "truth_side": True, "passed": True}
    # the scan discriminates: the same values are in the truth-side store
    assert carried(store.path.read_text(encoding="utf-8"), PLANTED_STATS.values()) != []


def test_a_truth_side_mean_outside_its_band_fails_with_pass_fail_alone(tmp_path, capsys):
    rec, public, _ = _truth_run(tmp_path, capsys, band=(5.0, 6.0))
    assert rec.verdicts["planted_truth_mean"] == {"kind": "mean", "truth_side": True, "passed": False}
    assert carried(public, PLANTED_STATS.values()) == []


def test_the_truth_side_store_answers_only_the_validator_role(tmp_path):
    import truth_store
    store = truth_store.TruthStore(tmp_path / "s.jsonl", lambda: _Conn("cinderhaven_reader"))
    with pytest.raises(truth_store.NotValidator):
        store.write("g", 0, 1.5)
    with pytest.raises(truth_store.NotValidator):
        store.read("g")


def test_the_same_module_without_the_pattern_leaks(tmp_path):
    """The check discriminates: with assertion rewriting on and the chained exception kept, the value prints."""
    unsafe = tmp_path / "unsafe" / "planted_leak.py"
    unsafe.parent.mkdir()
    unsafe.write_text(PLANTED.read_text(encoding="utf-8").replace(" PYTEST_DONT_REWRITE", "")
                      .replace(" from None", ""), encoding="utf-8")
    assert leaks(run_planted(tmp_path, unsafe)) != []


# ---------------------------------------------------------------- the real run's public files, against the real store
def as_printed(stats) -> list[float]:
    """A pooled gate stores (part, whole) a seed: its share is what a file could carry (tests/ci_seeds.py `searched`)."""
    return [v[0] / v[1] if isinstance(v, (list, tuple)) else v for v in stats if not isinstance(v, (list, tuple)) or v[1]]


def test_a_pooled_gates_share_is_searched_for():
    got = as_printed([0.48213796, [7, 12], [0, 0]])
    assert got == [0.48213796, 7 / 12]
    assert carried(json.dumps({"k": 7 / 12}), got) == [repr(7 / 12)] and carried(json.dumps({"k": [7, 12]}), got) == []


def _store_values(db) -> list[float]:
    import truth_store
    with db.cursor() as cur:
        cur.execute(f"set role {truth_store.VALIDATOR}")
    vals = []
    for f in sorted(truth_store.TRUTH_DIR.glob("*.jsonl")):
        store = truth_store.TruthStore(f, lambda: _Borrowed(db))
        for gate in {json.loads(ln)["gate"] for ln in f.read_text(encoding="utf-8").splitlines() if ln.strip()}:
            vals += as_printed(store.read(gate).values())
    return vals


class _Borrowed:
    """The session's connection, lent to the store without closing it."""
    def __init__(self, db):
        self.db = db

    def cursor(self):
        return self.db.cursor()

    def close(self):
        pass


@pytest.mark.db
@pytest.mark.pc_only
@pytest.mark.world("final")
def test_no_public_seed_run_file_carries_a_truth_side_value(db):
    """With no store there is nothing to hold the public files against, so that fails. GitHub: tests/ci_seeds.py `leaked`."""
    import seed_runs
    vals = _store_values(db)
    assert vals, "no truth-side store yet: the pre-registered truth-mean gates have not run"
    public = "".join(p.read_text(encoding="utf-8") for p in sorted(seed_runs.OUT_DIR.glob("*.json*")))
    assert carried(public, vals) == [], "a public seed-run file carries a truth-side value"
