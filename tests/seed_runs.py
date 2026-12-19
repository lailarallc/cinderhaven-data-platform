"""The multi-seed runner (U3).

Rebuilds the off-host instance at each run seed, runs every gate's per-seed
check, records one outcome per gate per seed, then judges each gate across the
seeds by its kind:

- hard:  fails if any seed fails (zero orphans, a ledger that reconciles).
- draw:  a single seed's miss is recorded, never failed; the gate fails only if
         its pass rate falls below its registered floor.
- mean:  the mean of the per-seed statistic must sit inside the gate's band at
         the seed count in force (for late_cancel, `poisson_band` on A5.07's mean).
         A gate with a `centre` is 17(a)'s: the registry's value, width
         z sd / sqrt(n), sd measured across the seeds judged; one seed's
         miss is recorded, never failed. z is family-wise (17(a) amended,
         owner 2026-12-05): two-sided at 0.05 / k, k the number of 17(a)
         gates the run tests, so k = 1 keeps 1.96 and k = 3 is 2.394.

The seed count and tolerances are not the harness's to choose: U18 ruled 30
seeds and the Poisson rule (owner, 2026-10-20, spec:DECISIONS#u18-rulings).
Bands are computed by rule from a mean and the seed count, never typed.

A gate that reads `truth` records its boolean only: the record is egress, so a
statistic from a truth-reading gate is refused, not written. A truth-reading
mean gate (17(a)'s cross-seed truth means) writes its per-seed statistic to the
truth-side store (tests/truth_store.py, owner 2026-12-01), read only as the
validator role; its mean and band are judged there, and its verdict carries
pass or fail alone -- no value, no count.

Each run writes output/seed_runs/<utc>.json (gitignored): commit, seeds, every
outcome, every verdict. U12's relock reads it.

    python tests/seed_runs.py --seeds 30

The multi-seed run is resumable: each seed's outcomes land in
output/seed_runs/progress-<inputs>-<n>seeds.jsonl as the seed finishes, and the
same command after a shutdown skips the finished seeds. <inputs> is a hash of the
files that determine a seed's result (RUN_INPUTS), as committed: a commit that
changes none of them keeps every finished seed, and one that changes any starts a
new file (owner, 2026-12-02). Uncommitted changes to those files are refused. Each
saved seed carries the commit it was built at.
After a shutdown, one line starts Docker, the harness database and the run:

    powershell -ExecutionPolicy Bypass -File tests/resume_seed_run.ps1

Two databases at once (`--lanes 2`): each lane is its own harness database and its
own checkout at this commit, because seed_all.py reads dbt's run_results.json from
its checkout's target/ and two runs in one checkout would read each other's. This
process hands out seeds and is the progress file's only writer, so the file is the
one a single-database run writes: either can resume the other.

    python tests/seed_runs.py --seeds 30 --lanes 2
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import queue
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output" / "seed_runs"
RULED_SEED_COUNT = 30  # U18, owner, 2026-10-20
#: Tiers (owner, 2026-12-17): six seeds mid-unit, the ruled thirty at unit close.
TIERS = {"mid": 6, "close": RULED_SEED_COUNT}
#: The run stops before it starts when C: has less than this free (owner, 2026-12-17).
MIN_FREE_BYTES = 40 * 1024 ** 3
MAX_LANES = 4  # docker-compose.yml's harness-db .. harness-db-4


def poisson_band(mean: float, n_seeds: int) -> tuple[float, float]:
    """95% Poisson band on an across-seed mean: mean +/- 1.96 * sqrt(mean / n_seeds)."""
    if n_seeds < 1 or mean < 0:
        raise ValueError(f"poisson_band needs mean >= 0 and n_seeds >= 1, got {mean}, {n_seeds}")
    half = 1.96 * math.sqrt(mean / n_seeds)
    return mean - half, mean + half


@dataclass
class Outcome:
    passed: bool
    statistic: Optional[float] = None


@dataclass
class Gate:
    name: str
    kind: str  # "hard" | "draw" | "mean"
    check: Callable[[int], Outcome]
    reads_truth: bool = False
    min_pass_rate: Optional[float] = None  # draw gates
    band: Optional[Callable[[int], tuple[float, float]]] = None  # mean gates: seed count -> (lo, hi)
    centre: Optional[float] = None  # 17(a) mean gates: the registry's value; the width comes from the seeds
    apart: bool = False  # 17(a) gates that count the whole family in their own width and widen no other gate's

    def __post_init__(self):
        if self.kind not in ("hard", "draw", "mean"):
            raise ValueError(f"gate {self.name}: unknown kind {self.kind!r}")
        if self.kind == "draw" and self.min_pass_rate is None:
            raise ValueError(f"gate {self.name}: a draw gate needs its registered min_pass_rate")
        if self.kind == "mean" and (self.band is None) == (self.centre is None):
            raise ValueError(f"gate {self.name}: a mean gate needs its band rule or its registry centre, not both")
        if self.centre is not None and self.reads_truth:
            raise ValueError(f"gate {self.name}: a truth-side gate is judged by its band rule")

    @property
    def truth_side(self) -> bool:
        """A mean gate over a truth-derived statistic: judged in the truth-side store, never in the record."""
        return self.kind == "mean" and self.reads_truth


class SeedNotBuilt(Exception):
    """A rebuild a generator's guard refused (owner, 2026-11-14): that seed's
    recorded result, not a failure of the run. `detail` says what tripped."""

    def __init__(self, detail: dict):
        self.detail = detail
        super().__init__(str(detail))


@dataclass
class RunRecord:
    commit: str
    seeds: list[int]
    outcomes: dict[str, list[dict]] = field(default_factory=dict)
    verdicts: dict[str, dict] = field(default_factory=dict)
    mode: str = "seeds"
    inputs: str = ""  # inputs_key()
    built_at: dict[int, str] = field(default_factory=dict)  # seed -> the commit it was built at
    not_built: dict[int, dict] = field(default_factory=dict)  # seed -> what tripped
    worlds: dict[int, dict] = field(default_factory=dict)  # seed -> table hashes, built seeds only
    repeat: Optional[dict] = None  # {"repeat_of": seed, "world": ...}: a second rebuild of one seed
    measures: dict[int, dict] = field(default_factory=dict)  # seed -> band_measures.measure(), seeds whose models built
    acceptance: dict[int, dict] = field(default_factory=dict)  # seed -> {test: outcome}, seeds whose models built

    @property
    def passed(self) -> bool:
        return all(v["passed"] for v in self.verdicts.values())


def _commit() -> str:
    r = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else "unknown"


#: The files that determine a seed's result: what a rebuild, its gates and its measures read. Uncommitted edits here
#: are refused, and the hash of these files as committed keys the saved seeds.
RUN_INPUTS = ("generation", "sql", "cinderhaven", "orchestration", "vendor/realism", "requirements.txt",
              "scripts", "reference", "pytest.ini", "tests")  # every acceptance test runs at every seed


def inputs_key(root: Path = ROOT) -> str:
    """SHA-256 over every RUN_INPUTS file's path and committed content. An input that is not there is an error: a
    renamed file must not drop out of the key unseen."""
    r = subprocess.run(["git", "ls-tree", "-r", "-z", "HEAD", "--", *RUN_INPUTS], cwd=root, capture_output=True, check=True)
    files = [line.split("\t", 1)[1] for line in r.stdout.decode().split("\0")[:-1]]
    gone = [p for p in RUN_INPUTS if not any(f == p or f.startswith(p + "/") for f in files)]
    if gone:
        raise ValueError(f"run inputs not in the commit: {gone}; correct RUN_INPUTS")
    return hashlib.sha256(r.stdout).hexdigest()


def _load_progress(progress: Path, inputs: str, gate_names: list[str]) -> tuple[dict[int, dict], Optional[dict]]:
    """Finished seeds from a progress file, {seed: entry}, and the repeat entry if
    saved. A header from other run inputs or another gate set refuses; a torn last line
    (power cut mid-write) is dropped, and that seed reruns."""
    done: dict[int, dict] = {}
    repeat = None
    lines = progress.read_text(encoding="utf-8").splitlines()
    header = json.loads(lines[0])
    was = header.get("inputs") or "none recorded"  # a file from before 2026-12-02 was keyed on its commit
    if was != inputs or header["gates"] != gate_names:
        raise ValueError(f"{progress.name} was written on run inputs {was[:12]} with gates "
                         f"{header['gates']}; this run is {inputs[:12]} with {gate_names}. Results from "
                         "other inputs are not mixed: move the file aside to start over")
    for i, line in enumerate(lines[1:], start=2):
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            if i == len(lines):
                break  # torn final line
            raise
        if "repeat_of" in entry:
            repeat = entry
        else:
            done[entry["seed"]] = entry
    return done, repeat


def _save(progress: Optional[Path], entry: dict) -> None:
    if progress is None:
        return
    with progress.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
        f.flush()
        os.fsync(f.fileno())


def run(seeds: list[int], rebuild: Callable[[int], None], gates: list[Gate],
        progress: Optional[Path] = None, fingerprint: Optional[Callable[[int], dict]] = None,
        measure: Optional[Callable[[int], dict]] = None, truth_store=None,
        accept: Optional[Callable[[int], dict]] = None,
        repeat_rebuild: Optional[Callable[[int], None]] = None) -> RunRecord:
    """Rebuild at each seed, record one outcome per gate per seed, then judge across seeds.

    With `progress`, each seed's result is appended to that file the moment the
    seed finishes, a restart skips every seed already there, and the verdict is
    judged from the saved results. A seed cut off mid-rebuild has no line and
    reruns from DDL.

    A rebuild a generator's guard refuses (SeedNotBuilt) is that seed's result:
    recorded with what tripped, and the run goes on; gates judge the built seeds.
    Any other rebuild that raises fails the run loudly.

    With `fingerprint`, each built seed also saves its world (table hashes), and
    after the last seed the first built seed is rebuilt once more and saved as
    the repeat, so determinism and distinctness are judged from saved results.

    With `measure`, every seed whose models built saves what each band test
    measured (tests/band_measures.py): a built seed, and a seed refused only
    because dbt tests failed, whose skipped models are built after it (owner, 2026-11-14).

    With `accept`, the same seeds save every acceptance test's outcome, the expected-red list applied.

    `repeat_rebuild` rebuilds the repeat seed (default `rebuild`): the platform's is a fresh build that never reads
    the world cache, so the determinism verdict always compares two real builds.

    A truth-side gate needs `truth_store`: its statistic is written there, and
    the progress file and record hold its boolean only.
    """
    if not gates:
        raise ValueError("no gates: a run that judges nothing would pass vacuously")
    if truth_store is None and any(g.truth_side for g in gates):
        raise ValueError("a mean gate that reads truth needs the truth-side store: its statistic may not be recorded")
    rec, done, repeat = _start(seeds, gates, progress)

    def one(seed: int) -> dict:
        return seed_entry(seed, rebuild, gates, fingerprint, measure, truth_store, accept)

    results: list[dict] = []  # one entry per element of `seeds`, in order (--repeat lists seed 0 N times)
    for seed in seeds:
        if seed in done:  # saved by an earlier, interrupted run on these inputs
            results.append(done[seed])
            continue
        entry = one(seed)
        _save(progress, entry)
        results.append(entry)
    again = _first_built(results)
    if fingerprint is not None and again is not None and repeat is None:
        repeat = repeat_entry(again, repeat_rebuild or rebuild, fingerprint)
        _save(progress, repeat)
    return _judged(rec, results, repeat, gates, truth_store)


def _start(seeds: list[int], gates: list[Gate], progress: Optional[Path]):
    """The run's record, and what its progress file already holds (created if absent)."""
    commit, inputs = _commit(), inputs_key()
    names = [g.name for g in gates]
    rec = RunRecord(commit=commit, inputs=inputs, seeds=list(seeds), outcomes={n: [] for n in names})
    done: dict[int, dict] = {}
    repeat = None
    if progress is not None:
        if progress.exists():
            done, repeat = _load_progress(progress, inputs, names)
            print(f"resuming {progress.name}: {len(done)} of {len(seeds)} seeds already finished", flush=True)
        else:
            progress.parent.mkdir(parents=True, exist_ok=True)
            progress.write_text(json.dumps({"inputs": inputs, "commit": commit, "seeds": list(seeds),
                                            "gates": names}) + "\n", encoding="utf-8")
    return rec, done, repeat


def seed_entry(seed: int, rebuild, gates: list[Gate], fingerprint=None, measure=None, truth_store=None,
               accept=None) -> dict:
    """Rebuild one seed and return its progress line: every gate's outcome, or what refused the build."""
    try:
        rebuild(seed)
    except SeedNotBuilt as e:
        print(f"seed {seed}: not built, {e.detail}", flush=True)
        entry = {"seed": seed, "commit": _commit(), "not_built": e.detail}
        if measure is not None and e.detail.get("guard") == "dbt_tests":
            entry["measures"] = measure(seed)
        if accept is not None and e.detail.get("guard") == "dbt_tests":
            entry["acceptance"] = accept(seed)
        return entry
    outcomes = {}
    for g in gates:
        o = g.check(seed)
        stat = o.statistic
        if g.truth_side:
            if stat is None:
                raise ValueError(f"gate {g.name}: a truth-side gate measured nothing at seed {seed}")
            truth_store.write(g.name, seed, stat)
            stat = None
        elif g.reads_truth and stat is not None:
            raise ValueError(f"gate {g.name} reads truth; its record may hold a boolean only")
        outcomes[g.name] = {"seed": seed, "passed": bool(o.passed), "statistic": stat}
    entry = {"seed": seed, "commit": _commit(), "outcomes": outcomes}
    if fingerprint is not None:
        entry["world"] = fingerprint(seed)
    if measure is not None:
        entry["measures"] = measure(seed)
    if accept is not None:  # last: the world is hashed and measured before any test runs on it
        entry["acceptance"] = accept(seed)
    return entry


def repeat_entry(again: int, rebuild, fingerprint) -> dict:
    """Rebuild a built seed once more: its line for the determinism verdict."""
    try:
        rebuild(again)
        return {"repeat_of": again, "world": fingerprint(again)}
    except SeedNotBuilt as e:  # it built the first time: that is nondeterminism, recorded
        return {"repeat_of": again, "not_built": e.detail}


def _first_built(results: list[dict]) -> Optional[int]:
    return next((e["seed"] for e in results if "outcomes" in e), None)


def _judged(rec: RunRecord, results: list[dict], repeat: Optional[dict], gates: list[Gate], truth_store) -> RunRecord:
    for e in results:
        if "outcomes" not in e:
            continue
        for g in gates:
            rec.outcomes[g.name].append(e["outcomes"][g.name])
        if "world" in e:
            rec.worlds[e["seed"]] = e["world"]
    rec.built_at = {e["seed"]: e["commit"] for e in results}
    rec.not_built = {e["seed"]: e["not_built"] for e in results if "not_built" in e}
    rec.measures = {e["seed"]: e["measures"] for e in results if "measures" in e}
    rec.acceptance = {e["seed"]: e["acceptance"] for e in results if "acceptance" in e}
    rec.repeat = repeat
    family = [g for g in gates if g.centre is not None and not g.truth_side]  # 17(a)'s, this run
    k = sum(1 for g in family if not g.apart)
    for g in gates:
        rec.verdicts[g.name] = judge(g, rec.outcomes[g.name], truth_store, k=max(len(family) if g.apart else k, 1))
    return rec


def run_lanes(seeds: list[int], lanes: list[Callable[[int, bool], dict]], gates: list[Gate], progress: Path,
              truth_store=None) -> RunRecord:
    """`run`, with the seeds shared out over lanes that rebuild at the same time.

    A lane is a callable (seed, world_only) -> that seed's progress line; world_only
    asks for the repeat line. Each lane takes the next unfinished seed as it frees up.
    Only this process writes the progress file, under a lock, so its format and its
    resume are `run`'s. Lines land in finishing order; results are judged in seed
    order, as in `run`.

    The repeat runs on the last lane. A fresh run builds seed 0 on the first, so there
    the determinism verdict also compares two databases.

    A lane that raises stops the others after their current seed, whose line is saved.
    """
    if not gates:
        raise ValueError("no gates: a run that judges nothing would pass vacuously")
    if truth_store is None and any(g.truth_side for g in gates):
        raise ValueError("a mean gate that reads truth needs the truth-side store: its statistic may not be recorded")
    if len(set(seeds)) != len(seeds):
        raise ValueError("lanes run distinct seeds; --repeat is single-database")
    rec, done, repeat = _start(seeds, gates, progress)
    todo: queue.SimpleQueue = queue.SimpleQueue()
    for s in seeds:
        if s not in done:
            todo.put(s)
    lock, stop, errors = threading.Lock(), threading.Event(), []

    def work(lane: Callable[[int, bool], dict]) -> None:
        try:
            while not stop.is_set():
                try:
                    seed = todo.get_nowait()
                except queue.Empty:
                    return
                entry = lane(seed, False)
                if entry.get("seed") != seed:
                    raise RuntimeError(f"a lane asked for seed {seed} returned {entry.get('seed')}")
                with lock:
                    _save(progress, entry)
                    done[seed] = entry
        except BaseException as e:  # noqa: BLE001 - re-raised below, after the other lanes stop
            errors.append(e)
            stop.set()

    threads = [threading.Thread(target=work, args=(lane,)) for lane in lanes]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    if errors:
        raise errors[0]
    results = [done[s] for s in seeds]
    again = _first_built(results)
    if again is not None and repeat is None:
        repeat = lanes[-1](again, True)
        _save(progress, repeat)
    return _judged(rec, results, repeat, gates, truth_store)


def run_seed_machinery(rec: RunRecord, baseline: Optional[dict]) -> dict:
    """U2's verdict (owner, 2026-11-14): the run seed works if every built seed is
    deterministic and distinct, and run seed 0 is today's world. Guard trips are
    reported beside it, not counted against it."""
    worlds = rec.worlds
    canon = {s: json.dumps(w, sort_keys=True) for s, w in worlds.items()}
    distinct = len(set(canon.values())) == len(canon)
    rep = rec.repeat or {}
    deterministic = "world" in rep and json.dumps(rep["world"], sort_keys=True) == canon.get(rep["repeat_of"])
    seed0 = 0 in worlds and (baseline is None or worlds[0] == baseline)
    return {"kind": "u2_run_seed", "passed": len(worlds) >= 2 and distinct and deterministic and seed0,
            "built": sorted(worlds), "distinct": distinct, "deterministic": deterministic,
            "repeat_of": rep.get("repeat_of"), "seed0_is_baseline": seed0,
            "guard_trips": {str(s): d for s, d in sorted(rec.not_built.items())}}


#: Outcomes that are right: a pass, or a listed test failing as listed.
EXPECTED = ("passed", "xfailed", "seed 0 only")


def acceptance_verdict(rec: RunRecord) -> dict:
    """Every acceptance test, at every seed, passed or failed as the expected-red list says. A seed with no result
    fails it, and so does a test that some seeds ran and others did not."""
    by_seed = rec.acceptance
    tests = sorted(set().union(*by_seed.values())) if by_seed else []
    wrong = {t: {o: [s for s in sorted(by_seed) if by_seed[s].get(t, "not run") == o]
                 for o in ("failed", "skipped", "not run")} for t in tests}
    wrong = {t: {o: s for o, s in w.items() if s} for t, w in wrong.items() if any(w.values())}
    not_run = [s for s in rec.seeds if s not in by_seed]
    for t, o in by_seed.get(0, {}).items():  # seed 0 holds nothing back
        if o == "seed 0 only":
            wrong.setdefault(t, {})["not run"] = [0]
    return {"kind": "acceptance", "passed": bool(tests) and not wrong and not not_run, "tests": len(tests),
            "seeds": len(by_seed), "seeds_not_run": not_run, "wrong": wrong,
            "expected_red": sorted(t for t in tests if any(by_seed[s].get(t) == "xfailed" for s in by_seed))}


#: Cross-seed gates red until a later unit (owner, 2026-12-18): {gate: {unit, shows, why}}, expected_red.json's rules.
RED_GATES = ROOT / "tests" / "acceptance" / "expected_red_gates.json"


def shown(v: dict) -> str:
    """A mean gate's verdict in words: the text the run prints and the red list holds."""
    if "mean" not in v:
        return v.get("error", "no mean judged")
    return f"mean {v['mean']:.4f} in {v['band'][0]:.5f}..{v['band'][1]:.5f}"


def apply_red_gates(rec: RunRecord, listed: dict, units: dict) -> None:
    """A listed gate that fails with its exact words passes the run as red until its unit. One that passes, fails in
    other words, or is still red once its unit is DONE fails the run, and so does a listed name no gate has.

    The words hold the ruled 30 seeds' figures. At another seed count a listed gate's result is printed and decides
    nothing, unless it has no mean or its unit is DONE."""
    for name, entry in listed.items():
        v = rec.verdicts.setdefault(name, {"kind": "mean", "passed": False, "error": "on the red list, but no such gate"})
        failed, unit, why = not v["passed"], entry["unit"], None
        if units[unit]["done"]:
            why = f"on the red list, and {unit} is DONE: it must pass now" if failed else "take it off the red list"
        elif "mean" not in v:
            why = shown(v)
        elif v["n_seeds"] == RULED_SEED_COUNT and not failed:
            why = f"on the red list ({unit}) and passes: take it off the list"
        elif v["n_seeds"] == RULED_SEED_COUNT and entry["shows"] not in shown(v):
            why = f"on the red list ({unit}), but fails another way: it does not show {entry['shows']!r}"
        v.update(passed=why is None, red_until=unit, gate_failed=failed, **({"why": why} if why else {}))


def red_gates() -> tuple[dict, dict]:
    import expected_red
    return (json.loads(RED_GATES.read_text(encoding="utf-8")),
            json.loads(expected_red.STATUS.read_text(encoding="utf-8")))


def judge_truth_side(gate: Gate, outcomes: list[dict], truth_store) -> dict:
    """The cross-seed mean and its band, computed from the truth-side store. Only pass or fail leaves: the verdict
    names no mean, no band, no seed count. A built seed the store does not hold fails the gate."""
    stats = truth_store.read(gate.name)
    seeds = [o["seed"] for o in outcomes]
    if not seeds or any(s not in stats for s in seeds):
        return {"kind": "mean", "truth_side": True, "passed": False}
    mean = sum(stats[s] for s in seeds) / len(seeds)
    lo, hi = gate.band(len(seeds))
    return {"kind": "mean", "truth_side": True, "passed": bool(lo <= mean <= hi)}


def family_z(k: int) -> float:
    """17(a) amended (owner, 2026-12-05, spec:DECISIONS#u7-start): the cross-seed mean test is family-wise 95%,
    z for 0.05 / k two-sided, k the number of banded measures the run tests. k = 1 is 1.96."""
    if k < 1:
        raise ValueError("a family needs at least one test")
    return statistics.NormalDist().inv_cdf(1 - 0.05 / (2 * k))


def judge(gate: Gate, outcomes: list[dict], truth_store=None, k: int = 1) -> dict:
    if gate.truth_side:
        return judge_truth_side(gate, outcomes, truth_store)
    n = len(outcomes)
    passes = sum(o["passed"] for o in outcomes)
    if gate.kind == "hard":
        failed = [o["seed"] for o in outcomes if not o["passed"]]
        return {"kind": "hard", "passed": not failed, "failed_seeds": failed}
    if gate.kind == "draw":
        rate = passes / n
        return {"kind": "draw", "passed": rate >= gate.min_pass_rate, "pass_rate": rate,
                "min_pass_rate": gate.min_pass_rate}
    stats = [o["statistic"] for o in outcomes]
    if any(s is None for s in stats):
        return {"kind": "mean", "passed": False, "error": "a seed recorded no statistic"}
    mean = sum(stats) / n
    if gate.centre is None:
        lo, hi = gate.band(n)
    elif n < 2:
        return {"kind": "mean", "passed": False, "error": "a 17(a) band needs at least two seeds"}
    else:  # 17(a): centre from the registry, width z sd / sqrt(n), sd across the seeds, z family-wise over k
        z = family_z(k)
        half = z * statistics.stdev(stats) / math.sqrt(n)
        lo, hi = gate.centre - half, gate.centre + half
        return {"kind": "mean", "passed": lo <= mean <= hi, "mean": mean, "band": [lo, hi], "n_seeds": n,
                "family_k": k, "z": round(z, 4)}
    return {"kind": "mean", "passed": lo <= mean <= hi, "mean": mean, "band": [lo, hi], "n_seeds": n}


def write_record(rec: RunRecord, out_dir: Path = OUT_DIR) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    path.write_text(json.dumps({"commit": rec.commit, "inputs": rec.inputs,
                                "built_at": {str(s): c for s, c in rec.built_at.items()}, "mode": rec.mode, "seeds": rec.seeds, "passed": rec.passed,
                                "outcomes": rec.outcomes, "verdicts": rec.verdicts,
                                "not_built": {str(s): d for s, d in rec.not_built.items()},
                                "measures": {str(s): m for s, m in rec.measures.items()},
                                "acceptance": {str(s): a for s, a in rec.acceptance.items()},
                                "band_spread": band_spread(rec)}, indent=2))
    return path


def _print_scan_terms(rec: RunRecord) -> None:
    """Scan revenue's gap to A1.04's identity in its terms, the mean across the seeds (tests/scan_revenue.py): findings
    beside the a104_scan_revenue gates, with no pass mark of their own. A pass there is no evidence while these offset."""
    by_seed = [m["scan_revenue_terms"] for m in rec.measures.values() if "scan_revenue_terms" in m]
    for key in by_seed[0] if by_seed else ():
        print(f"  scan revenue, {key:26s} {statistics.fmean(m[key][0] for m in by_seed):+.4f}")
    trade = [m["trade_share_terms"] for m in rec.measures.values() if "trade_share_terms" in m]
    for key in trade[0] if trade else ():
        seen = [m[key][0] for m in trade]
        print(f"  trade share, {key:27s} {statistics.fmean(seen):+.4f}  ({min(seen):.4f}..{max(seen):.4f})")


def band_spread(rec: RunRecord) -> dict:
    """U7's work list (owner, 2026-11-14): each band test's observed range and out-of-band seeds."""
    import band_measures
    return band_measures.spread([{"seed": s, "measures": m} for s, m in sorted(rec.measures.items())])


# ── The platform's gates today ──────────────────────────────────────
# U7 pre-registers the acceptance gates and adds them here. Until then the
# runner judges the two hard gates today's world can answer.

def _platform_gates() -> list[Gate]:
    import psycopg2
    import harness

    def costing_integrity(seed: int) -> Outcome:
        sql = (ROOT / "tests" / "test_costing_integrity.sql").read_text()
        with psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5) as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                return Outcome(passed=cur.fetchall() == [])

    import band_measures
    rates: dict = {}

    def recovery(tier: str):
        def check(seed: int) -> Outcome:  # one seed's rate is recorded, never failed (17(a))
            if seed not in rates:
                with psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5) as conn:
                    with conn.cursor() as cur:
                        cur.execute(band_measures.MEASURES["dispute_recovery_rate"][1])
                        rates[seed] = {k: float(v) for k, v, _, _ in cur.fetchall()}
            return Outcome(passed=True, statistic=rates[seed][tier])
        return check

    import door_math
    shares: dict = {}

    def no_sales(t: int):
        def check(seed: int) -> Outcome:  # A7.32, Door Math (a): one seed's share is recorded, never failed (17(a))
            if seed not in shares:
                with psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5) as conn:
                    with conn.cursor() as cur:
                        shares[seed] = door_math.no_sales_share(cur)
            return Outcome(passed=True, statistic=shares[seed][t])
        return check

    def gap_free(seed: int) -> Outcome:  # A7.33, Door Math (b): a count, hard at every seed
        with psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5) as conn:
            with conn.cursor() as cur:
                return Outcome(passed=door_math.longest_gap_free_run(cur) == 0)

    import scan_draws  # puts generation/ on the path, as door_math does
    import realism_bundle
    bundle = realism_bundle.load()
    draws: dict = {}

    def scan_draw(key: str):
        def check(seed: int) -> Outcome:  # U9's draw arms (close-out, 2026-12-15): recorded, never failed (17(a))
            if seed not in draws:
                with psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5) as conn:
                    with conn.cursor() as cur:
                        draws[seed] = scan_draws.measure(cur, bundle)
            return Outcome(passed=True, statistic=draws[seed][key])
        return check

    import recovery_blend

    def blended(seed: int) -> Outcome:  # A4.07's blend, every dispute counted: recorded, never failed (17(a))
        with psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5) as conn, conn.cursor() as cur:
            return Outcome(passed=True, statistic=recovery_blend.measure(cur))

    centres = band_measures.registry_centre("dispute_recovery_rate")
    return [Gate("costing_integrity", "hard", costing_integrity)] + [
        Gate(f"dispute_recovery_rate[{t}]", "mean", recovery(t), centre=c) for t, c in sorted(centres.items())] + [
        Gate(f"a732_no_sales_quarter_share[y{t + 1}]", "mean", no_sales(t), centre=c)
        for t, c in enumerate(door_math.a732_centre())] + [
        Gate("a733_longest_gap_free_run", "hard", gap_free, reads_truth=True)] + [
        Gate(k, "mean", scan_draw(k), centre=c, apart=k.startswith("a104_"))  # reviewer, 2026-12-18
        for k, c in scan_draws.centres(bundle).items()] + [
        Gate(recovery_blend.GATE, "mean", blended, centre=recovery_blend.registered(), apart=True)]  # owner, 2026-12-18


def _repeat_gate() -> Gate:
    """Hard gate for --repeat: every rebuild of run seed 0 hashes identical to the first.

    N rebuilds of one run seed, recorded as repeats, never as N seeds: what it
    proves is determinism. Since U2 the multi-seed run (--seeds) varies the world.
    """
    import psycopg2
    import harness
    import table_hashes

    first: dict = {}

    def identical(seed: int) -> Outcome:
        with psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5) as conn:
            now = table_hashes.table_hashes(conn)
        if not first:
            first.update(now)
        return Outcome(passed=now == first)

    return Gate("world_identical_to_first_rebuild", "hard", identical)


def _dirty_inputs() -> list[str]:
    r = subprocess.run(["git", "status", "--porcelain", "--", *RUN_INPUTS], cwd=ROOT,
                       capture_output=True, text=True)
    return [line[3:] for line in r.stdout.splitlines() if line.strip()]


#: The world just built or restored, {seed: world}: `_platform_world` takes it instead of hashing the same tables
#: again (the cache hashes them to save or to prove a restore). Emptied at the start of every rebuild.
_JUST_HASHED: dict[int, dict] = {}


def _world_cache():
    """This lane's world cache, or None when CINDERHAVEN_WORLD_CACHE_OFF=1 (the comparison run)."""
    if os.environ.get("CINDERHAVEN_WORLD_CACHE_OFF") == "1":
        return None
    import psycopg2
    import harness
    import world_cache
    vals = harness.harness_values()
    harness.guard(vals)
    with psycopg2.connect(harness.dsn(vals), connect_timeout=5) as conn, conn.cursor() as cur:
        cur.execute("show server_version")
        version = cur.fetchone()[0]
    conn.close()
    return world_cache.WorldCache(vals, world_cache.world_key(version))


def _build(seed: int) -> Optional[dict]:
    """seed_all.py at `seed`; the guard trip's detail if a guard refused it, else None."""
    import harness
    try:
        harness.run_seed(seed)  # seed_all.py builds every dbt model since U2
    except harness.GuardTripped as e:
        if e.detail.get("guard") == "dbt_tests":  # dbt build skips every model below a failed test
            harness.run_models(seed)
        return e.detail
    return None


def _platform_rebuild(seed: int) -> None:
    """The seed's world in the lane's database: restored from the world cache when its key holds the seed, else
    built and saved there. A refused build is saved with what refused it and raises SeedNotBuilt either way."""
    import harness
    _JUST_HASHED.clear()
    t0 = time.time()
    cache = _world_cache()
    if cache is not None and cache.has(seed):
        harness.apply_roles(harness.harness_values())  # roles are the cluster's; the dump's owners and grants name them
        meta = cache.meta(seed)
        if meta["not_built"] and meta["not_built"].get("guard") != "dbt_tests":
            raise SeedNotBuilt(meta["not_built"])  # nothing downstream reads a world a generator refused
        world = cache.restore(seed, lambda: _hash_world())["world"]
        _JUST_HASHED[seed] = world
        print(f"seed {seed}: world restored from the cache ({cache.key[:12]}) in {time.time() - t0:.0f}s", flush=True)
        if meta["not_built"]:
            raise SeedNotBuilt(meta["not_built"])
        return
    tripped = _build(seed)
    if cache is not None:
        if tripped is None or tripped.get("guard") == "dbt_tests":
            world = _hash_world()
            _JUST_HASHED[seed] = world
            cache.save(seed, world, tripped, _commit())
        else:
            _save_refusal(cache, seed, tripped)
    if tripped is not None:
        raise SeedNotBuilt(tripped)
    print(f"seed {seed}: rebuilt in {time.time() - t0:.0f}s", flush=True)


def _save_refusal(cache, seed: int, tripped: dict) -> None:
    """A seed a generator's guard refused before dbt: its record only, no dump (no world downstream reads)."""
    cache.dir.mkdir(parents=True, exist_ok=True)
    meta = cache.dir / f"seed-{seed}.json"
    meta.write_text(json.dumps({"key": cache.key, "seed": seed, "commit": _commit(), "not_built": tripped}),
                    encoding="utf-8")
    (cache.dir / f"seed-{seed}.dump").write_bytes(b"")


def _platform_rebuild_fresh(seed: int) -> None:
    """A real build that never reads or writes the cache: the repeat behind the determinism verdict."""
    _JUST_HASHED.clear()
    t0 = time.time()
    tripped = _build(seed)
    if tripped is not None:
        raise SeedNotBuilt(tripped)
    print(f"seed {seed}: rebuilt fresh in {time.time() - t0:.0f}s", flush=True)


def _platform_measures(seed: int) -> dict:
    import psycopg2
    import harness
    import band_measures
    with psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5) as conn:
        import scan_revenue  # puts generation/ on the path
        import realism_bundle
        bundle = realism_bundle.load()
        with conn.cursor() as cur:
            found = scan_revenue.measure(scan_revenue.read(cur, bundle), scan_revenue.identity(bundle))
            trade = trade_terms(cur)
        return {**band_measures.measure(conn), "scan_revenue_terms": {k: [v, None, None] for k, v in found.items()},
                "trade_share_terms": trade}


def trade_terms(cur) -> dict[str, list]:
    """A4.14's share in its terms on this world (tests/trade_share.py): findings, with no band of their own."""
    generation = str(ROOT / "generation")
    if generation not in sys.path:  # run as a script, outside pytest's pythonpath
        sys.path.append(generation)
    import realism_bundle
    import trade_share

    def query(sql: str) -> list:
        cur.execute(sql)
        return cur.fetchall()
    found = trade_share.terms(trade_share.read(query), trade_share.registry(realism_bundle.load()))
    return {k: [v, None, None] for k, v in found.items()}


def _hash_world() -> dict:
    import harness
    return {t: {"rows": n, "hash": h} for t, n, h in harness.world_hashes(harness.harness_values())}


def _platform_world(seed: int) -> dict:
    """The seed's world as sql/world_hashes.sql hashes it: the U2 baseline's form."""
    return _JUST_HASHED.pop(seed, None) or _hash_world()


#: Where a seed-independent test runs at seed 0: a port nothing listens on, so a test on the list that reads the
#: world fails there instead of passing on it (tests/acceptance/seed_independent.json).
NO_WORLD_PORT = "1"


def _pytest_outcomes(seed: int, marks: str, vals: dict, may_be_empty: bool = False,
                     what: tuple[str, ...] = ("tests",)) -> dict[str, str]:
    """One pytest run of `marks` over `what` against `vals`' database: {test: outcome}. The output is dropped, because a
    failure's text can hold a truth value. Collecting nothing (pytest exit 5) is a stop unless `may_be_empty`."""
    import harness
    ok = (0, 5) if may_be_empty else (0,)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT_DIR) as tmp:  # not %TEMP%: Storage Sense empties it on a full disk
        out = Path(tmp) / "outcomes.json"
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "acceptance_outcomes", "-m", marks, *what],
                           cwd=ROOT, env={**harness.child_env(vals, seed), "CINDERHAVEN_OUTCOMES": str(out)},
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if r.returncode not in (*ok, 1) or not out.exists():
            raise RuntimeError(f"seed {seed}: the acceptance run did not finish (pytest exit {r.returncode}); run "
                               f'pytest -m "{marks}" tests on this world to see why')
        outcomes = json.loads(out.read_text(encoding="utf-8"))
    ran = {t: o for t, o in outcomes.items() if o != "seed 0 only"}
    if (r.returncode in ok) != all(o in EXPECTED for o in ran.values()):
        raise RuntimeError(f"seed {seed}: pytest exit {r.returncode} does not match the outcomes it reported")
    return outcomes


def _platform_acceptance(seed: int) -> dict[str, str]:
    """Every acceptance test on this lane's world: {test: outcome}. Live-page tests are left out: no seed moves a
    page. A test marked seed0 compares with run seed 0's recorded world and runs there only. A test marked
    seed_independent reads no world (proven by tests/classify_seed_dependence.py): it runs at seed 0 only, and
    there with no database to reach, so one that starts reading the world fails instead of passing on it."""
    import harness
    vals = harness.harness_values()
    harness.guard(vals)
    if seed != 0:
        return _pytest_outcomes(seed, "acceptance and not pages and not seed0 and not seed_independent", vals)
    outcomes = _pytest_outcomes(0, "acceptance and not pages and not seed_independent", vals)
    alone = _pytest_outcomes(0, "acceptance and not pages and seed_independent",
                             {**vals, "HARNESS_PG_PORT": NO_WORLD_PORT}, may_be_empty=True)
    outcomes.update({t: o for t, o in alone.items() if o != "seed 0 only"})
    return outcomes


def _validator_conn():
    """A harness connection running as the validator role: the only role the truth-side store answers."""
    import psycopg2
    import harness
    import truth_store
    conn = psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5)
    with conn.cursor() as cur:
        cur.execute(f"set role {truth_store.VALIDATOR}")
    return conn


# ── Lanes: one database and one checkout each ───────────────────────

def lane_port(i: int, vals: dict[str, str]) -> str:
    """Lane 0 is HARNESS_PG_PORT, the single-database run's. Lane i is harness-db-<i+1>'s HARNESS_PG_PORT_<i+1>."""
    import harness
    from dotenv import dotenv_values
    if i == 0:
        return vals["HARNESS_PG_PORT"]
    key = f"HARNESS_PG_PORT_{i + 1}"
    file_vals = dotenv_values(harness.HARNESS_ENV) if harness.HARNESS_ENV.exists() else {}
    return os.environ.get(key) or file_vals.get(key) or str(55433 + i)  # docker-compose.yml's default


def _git(*args: str, cwd: Path = ROOT) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout.strip()


def lane_tree(i: int, commit: str) -> Path:
    """Lane i's checkout: this one for lane 0, else a detached worktree beside it at `commit`.
    A lane tree with changes of its own is refused, never reset."""
    if i == 0:
        return ROOT
    tree = ROOT.parent / f"{ROOT.name}-lane{i + 1}"
    if not tree.exists():
        _git("worktree", "add", "--detach", str(tree), commit)
        return tree
    dirty = _git("status", "--porcelain", cwd=tree)
    if dirty:
        raise RuntimeError(f"lane checkout {tree} has changes; commit or remove them first:\n{dirty}")
    if _git("rev-parse", "HEAD", cwd=tree) != commit:
        if subprocess.run(["git", "symbolic-ref", "-q", "HEAD"], cwd=tree, capture_output=True).returncode == 0:
            raise RuntimeError(f"lane checkout {tree} is on a branch; it must be a detached lane tree")
        _git("checkout", "--detach", commit, cwd=tree)
    return tree


def database_lane(i: int, tree: Path, port: str, truth: Path) -> Callable[[int, bool], dict]:
    """A lane that rebuilds in `tree` against the harness database on `port`, in a child process."""
    import harness
    env = {**os.environ, **harness.harness_values(), "HARNESS_PG_PORT": port}
    log = OUT_DIR / f"lane{i + 1}.log"
    lane_truth = truth if i == 0 else truth.with_name(f"{truth.stem}.lane{i + 1}.jsonl")

    def lane(seed: int, world_only: bool) -> dict:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=OUT_DIR) as tmp:  # not %TEMP%: Storage Sense empties it on a full disk
            out = Path(tmp) / "entry.json"
            cmd = [sys.executable, "tests/seed_runs.py", "--lane-seed", str(seed), "--lane-out", str(out),
                   "--lane-truth", str(lane_truth)] + (["--lane-world-only"] if world_only else [])
            t0 = time.time()
            with log.open("a", encoding="utf-8") as f:
                r = subprocess.run(cmd, cwd=tree, env=env, stdout=f, stderr=subprocess.STDOUT)
            if r.returncode != 0 or not out.exists():
                raise RuntimeError(f"lane {i + 1}, seed {seed}: exit {r.returncode}; see {log}")
            entry = json.loads(out.read_text(encoding="utf-8"))
        print(f"lane {i + 1}: seed {seed}{' (repeat)' if world_only else ''} "
              f"{'not built' if 'not_built' in entry else 'done'} in {time.time() - t0:.0f}s", flush=True)
        return entry

    return lane


def _lane_child(args) -> int:
    """One seed on this lane's database; its line goes to --lane-out, never the progress file."""
    import truth_store
    if args.lane_world_only:
        entry = repeat_entry(args.lane_seed, _platform_rebuild_fresh, _platform_world)
    else:
        store = truth_store.TruthStore(Path(args.lane_truth), _validator_conn)
        entry = seed_entry(args.lane_seed, _platform_rebuild, _platform_gates(), _platform_world,
                           _platform_measures, store, _platform_acceptance)
    Path(args.lane_out).write_text(json.dumps(entry), encoding="utf-8")
    return 0


def _check_lane_databases(ports: list[str]) -> None:
    """Every lane answers, and no two are one database: a shared one would be rebuilt by two seeds at once."""
    import psycopg2
    import harness
    vals = harness.harness_values()
    seen: dict[str, str] = {}
    for port in ports:
        v = {**vals, "HARNESS_PG_PORT": port}
        harness.guard(v)
        with psycopg2.connect(harness.dsn(v), connect_timeout=5) as conn, conn.cursor() as cur:
            cur.execute("select system_identifier::text from pg_control_system()")
            ident = cur.fetchone()[0]
        conn.close()
        if ident in seen:
            raise RuntimeError(f"ports {seen[ident]} and {port} are one database server; lanes need one each")
        seen[ident] = port


# Seed 0 as U9 leaves it: the pre-U9 baseline with U9's costing tables moved (DECISIONS 2026-12-04). The pre-U9
# fixture stays, held to the U2 baseline by a fast test.
U2_BASELINE = ROOT / "tests" / "fixtures" / "world_hashes_u13.json"


DISK = Path(ROOT.anchor or "C:\\")


def disk_free() -> int:
    import shutil
    return shutil.disk_usage(DISK).free


#: After every run (owner, 2026-12-17): Docker's build cache and images no container uses. Never volumes, never a
#: container: the harness databases and their data stay.
PRUNE = (["docker", "builder", "prune", "-a", "-f"], ["docker", "image", "prune", "-a", "-f"])


def prune_docker(run=subprocess.run) -> None:
    for cmd in PRUNE:
        r = run(cmd, capture_output=True, text=True)
        print(f"{' '.join(cmd)}: {'done' if r.returncode == 0 else f'exit {r.returncode}'}", flush=True)


def main(argv: list[str]) -> int:
    sys.path.insert(0, str(ROOT / "tests"))
    import truth_store
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group()
    g.add_argument("--seeds", type=int, default=None)
    g.add_argument("--tier", choices=sorted(TIERS), help="mid: 6 seeds; close: the ruled 30")
    g.add_argument("--repeat", type=int, metavar="N",
                   help="N rebuilds of run seed 0 (determinism), recorded as repeats, not seeds")
    p.add_argument("--lanes", type=int, choices=range(1, MAX_LANES + 1), default=1,
                   help="harness databases to run on at once; 2 is the most the 16 GB machine holds "
                        "(DECISIONS 2026-12-17)")
    for flag, kind in (("--lane-seed", int), ("--lane-out", str), ("--lane-truth", str)):
        p.add_argument(flag, type=kind, help=argparse.SUPPRESS)  # a lane's child process
    p.add_argument("--lane-world-only", action="store_true", help=argparse.SUPPRESS)
    g.add_argument("--judge", type=Path, metavar="PROGRESS",
                   help="judge a finished run's saved seeds again under today's red lists; builds and tests nothing")
    p.add_argument("--retested", type=Path, metavar="RETEST", help="with --judge: tests/retest.py's outcomes, put in "
                   "place of the tests they replace")
    args = p.parse_args(argv)
    if args.repeat and args.lanes > 1:
        p.error("--repeat is single-database")
    if args.lane_seed is not None:
        return _lane_child(args)
    if args.judge:
        return _report(_rejudged(args.judge, args.retested))
    args.seeds = TIERS[args.tier] if args.tier else (args.seeds or RULED_SEED_COUNT)
    free = disk_free()
    if free < MIN_FREE_BYTES:
        print(f"refusing: {free / 1024 ** 3:.1f} GB free on {DISK}, under the {MIN_FREE_BYTES / 1024 ** 3:.0f} GB the "
              "run needs (owner, 2026-12-17). Nothing started.", file=sys.stderr)
        return 2
    try:
        return _main_run(args)
    finally:
        prune_docker()


def _main_run(args) -> int:
    import truth_store
    if args.repeat:  # determinism: every rebuild is a real one, never the cache's
        rec = run([0] * args.repeat, _platform_rebuild_fresh, _platform_gates() + [_repeat_gate()])
        rec.mode = f"repeat: {args.repeat} rebuilds of run seed 0; not a multi-seed run"
        return _report(rec)
    else:
        dirty = _dirty_inputs()
        if dirty:
            print("refusing: uncommitted changes in files the run reads, so its results would not be "
                  f"the committed inputs': {', '.join(dirty)}", file=sys.stderr)
            return 2
        key = inputs_key()[:12]
        progress = OUT_DIR / f"progress-{key}-{args.seeds}seeds.jsonl"
        store = truth_store.TruthStore(truth_store.TRUTH_DIR / f"{key}-{args.seeds}seeds.jsonl",
                                       _validator_conn)
        seeds = list(range(args.seeds))
        if args.lanes > 1:
            import harness
            vals, commit = harness.harness_values(), _commit()
            ports = [lane_port(i, vals) for i in range(args.lanes)]
            _check_lane_databases(ports)
            OUT_DIR.mkdir(parents=True, exist_ok=True)
            lanes = [database_lane(i, lane_tree(i, commit), ports[i], store.path) for i in range(args.lanes)]
            rec = run_lanes(seeds, lanes, _platform_gates(), progress, truth_store=store)
        else:
            rec = run(seeds, _platform_rebuild, _platform_gates(), progress, _platform_world,
                      _platform_measures, truth_store=store, accept=_platform_acceptance,
                      repeat_rebuild=_platform_rebuild_fresh)
        return _report(_finish(rec))


def _finish(rec: RunRecord) -> RunRecord:
    """The verdicts a multi-seed run adds to its gates' own."""
    apply_red_gates(rec, *red_gates())
    rec.verdicts["acceptance"] = acceptance_verdict(rec)
    rec.verdicts["u2_run_seed"] = run_seed_machinery(rec, json.loads(U2_BASELINE.read_text())["tables"])
    return rec


def merge_retest(done: dict[int, dict], retest: list[dict], listed: dict, suite: set[str],
                 no_world: Optional[dict] = None) -> None:
    """tests/retest.py's outcomes in place of the tests they replace, by name, in each saved seed. Refused when a seed is
    missing or its world differs, a replaced test is still in `suite` (today's acceptance tests), the committed red list
    (`listed`) says otherwise of the retested tests, or seed 0 is then not `suite` exactly. `no_world`: outcomes of tests
    new since the run that read no world, run once today with no database; they count at seed 0 alone, as in any run.
    Gates added since the run come with the outcomes the retest measured; one the run already holds is refused."""
    header, by_seed = retest[0], {e["seed"]: e for e in retest[1:]}
    if set(by_seed) != set(done):
        raise ValueError(f"not retested: seeds {sorted(set(done) - set(by_seed))}")
    still = sorted(set(header["replaces"]) & suite)
    if still:
        raise ValueError(f"replaced, yet still in the suite: {still}")
    ours = {t: e for t, e in listed.items() if t.split("::")[0] in header["files"]}
    if ours != header["listed"]:
        raise ValueError("the committed expected-red list is not the one these tests were retested under")
    for s, e in done.items():
        if by_seed[s]["world"] != e["world"]:
            raise ValueError(f"seed {s} was retested on another world")
        kept = {t: o for t, o in e["acceptance"].items() if t not in header["replaces"]}
        e["acceptance"] = {**kept, **by_seed[s]["acceptance"],
                           **{t: o if s == 0 else "seed 0 only" for t, o in (no_world or {}).items()}}
        e["measures"] = {**e["measures"], **by_seed[s]["measures"]}
        added = by_seed[s].get("outcomes", {})
        if set(added) != set(header.get("gates", [])) or set(added) & set(e.get("outcomes", {})):
            raise ValueError(f"seed {s}: the retest's gates are not the ones added since the run")
        if added:
            e["outcomes"] = {**e["outcomes"], **added}
    if set(done[0]["acceptance"]) != suite:
        raise ValueError(f"today's acceptance tests are not the run's: {sorted(set(done[0]['acceptance']) ^ suite)[:5]}")


def new_without_a_world(new: set[str]) -> dict[str, str]:
    """Outcomes of the `new` tests on the proven seed-independent list, run now with no database to reach."""
    import harness
    proven = set(json.loads((ROOT / "tests" / "acceptance" / "seed_independent.json").read_text(encoding="utf-8"))["tests"])
    run_now = sorted(new & proven)
    if not run_now:
        return {}
    return _pytest_outcomes(0, "acceptance", {**harness.harness_values(), "HARNESS_PG_PORT": NO_WORLD_PORT}, what=tuple(run_now))


def acceptance_suite() -> set[str]:
    r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-m", "acceptance and not pages", "tests"],
                       cwd=ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"collecting the acceptance tests: pytest exit {r.returncode}")
    return {line.strip() for line in r.stdout.splitlines() if line.startswith("tests/") and "::" in line}


def _rejudged(progress: Path, retested: Optional[Path] = None) -> RunRecord:
    """A finished run's saved seeds under today's gates and lists. Refused when a file that makes a world changed since
    (world_cache.WORLD_INPUTS), or a seed or the repeat is missing; the other run inputs that changed are named."""
    import truth_store
    import world_cache
    header = json.loads(progress.read_text(encoding="utf-8").splitlines()[0])
    was, gates = header["commit"], _platform_gates()
    added = json.loads(retested.read_text(encoding="utf-8").splitlines()[0]).get("gates", []) if retested else []
    done, repeat = _load_progress(progress, header["inputs"], [g.name for g in gates if g.name not in added])
    missing = [s for s in header["seeds"] if s not in done]
    if missing or repeat is None:
        raise ValueError(f"{progress.name} is not a finished run: seeds {missing} missing, repeat {repeat is not None}")
    moved = _git("diff", "--name-only", was, "--", *world_cache.WORLD_INPUTS).splitlines()
    if moved:
        raise ValueError(f"the worlds changed since {was[:7]}: {', '.join(moved)}; run the seeds again")
    if retested is not None:
        import expected_red
        retest = [json.loads(line) for line in retested.read_text(encoding="utf-8").splitlines()]
        head = retest[0]
        if head["run_inputs"] != header["inputs"]:
            raise ValueError(f"{retested.name} retested another run")
        moved = _git("diff", "--name-only", head["commit"], "--", *head["files"], *head["reads"]).splitlines()
        if moved:
            raise ValueError(f"changed since the retest: {', '.join(moved)}; retest again")
        suite = acceptance_suite()
        extra = new_without_a_world(suite - set(done[0]["acceptance"]) - set(retest[1]["acceptance"]))
        merge_retest(done, retest, json.loads(expected_red.LIST.read_text(encoding="utf-8")), suite, extra)
        print(f"run today with no database: {', '.join(sorted(extra)) or 'none'}")
        print(f"retested at {head['commit'][:7]}: {', '.join(head['files'])}, in place of {', '.join(head['replaces'])}")
    store = truth_store.TruthStore(truth_store.TRUTH_DIR / progress.name.removeprefix("progress-"), _validator_conn)
    rec = RunRecord(commit=_commit(), inputs=header["inputs"], seeds=header["seeds"], outcomes={g.name: [] for g in gates})
    rec = _finish(_judged(rec, [done[s] for s in header["seeds"]], repeat, gates, store))
    rec.mode = f"judged again from the seeds built at {was[:7]}" + (f", {retested.name} merged" if retested else "")
    print("run inputs changed since: " + (", ".join(_git("diff", "--name-only", was, "--", *RUN_INPUTS).splitlines()) or "none"))
    return rec


def _report(rec: RunRecord) -> int:
    path = write_record(rec)
    print(f"record: {path}  ({rec.mode})")
    for name, v in rec.verdicts.items():
        fam = f"  ({shown(v)}; family k={v['family_k']}, z={v['z']})" if "family_k" in v else ""
        word = "FAIL" if not v["passed"] else f"RED until {v['red_until']}" if v.get("gate_failed") else "PASS"
        print(f"  {name:30s} {word}{fam}" + (f": {v['why']}" if "why" in v else ""))
    m = rec.verdicts.get("u2_run_seed")
    if m:
        print(f"  {len(m['built'])} of {len(rec.seeds)} seeds built; deterministic: {m['deterministic']} "
              f"(seed {m['repeat_of']} rebuilt); distinct: {m['distinct']}; seed 0 = baseline: "
              f"{m['seed0_is_baseline']}")
    a = rec.verdicts.get("acceptance")
    if a:
        print(f"  acceptance: {a['tests']} tests at {a['seeds']} of {len(rec.seeds)} seeds; "
              f"{len(a['expected_red'])} red as listed; no result at seeds {a['seeds_not_run']}")
        for t, w in a["wrong"].items():
            print(f"  acceptance wrong: {t}: " + "; ".join(f"{o} at {s}" for o, s in w.items()))
    _print_scan_terms(rec)
    for s, d in sorted(rec.not_built.items()):
        what = (f"{d['retailer']} {d['loss']:.2%} > limit {d['limit']:.1%}" if d.get("guard") == "void_deletion"
                else f"dbt tests failed: {', '.join(d.get('tests', []))}" if d.get("guard") == "dbt_tests"
                else str(d))
        print(f"  guard trip (reported, not a U2 failure): seed {s}: {what}")
    for name, keys in band_spread(rec).items():
        for key, s in keys.items():
            if s["out_of_band_seeds"]:
                seen = "no value" if s["min"] is None else f"{s['min']:.4f}..{s['max']:.4f}"
                print(f"  band out at seeds {s['out_of_band_seeds']}: {name}[{key}] observed "
                      f"{seen} over {s['seeds']} seeds, band {s['band'][0]}..{s['band'][1]}")
    return 0 if rec.passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
