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

    gh workflow run seed-runs.yml --ref <branch> -f tier=mid|close

The 6-seed and 30-seed runs are GitHub's (.github/workflows/seed-runs.yml, tests/ci_seeds.py; owner, 2026-12-19). This
PC builds seed 0 alone:

    python tests/local_db.py start
    gh workflow run seed-runs.yml --ref <branch> -f tier=seed0
"""
from __future__ import annotations

import argparse
import atexit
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
from concurrent.futures import Future, ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "output" / "seed_runs"
RULED_SEED_COUNT = 30  # U18, owner, 2026-10-20
#: Tiers (owner, 2026-12-17): six seeds mid-unit, the ruled thirty at unit close.
TIERS = {"mid": 6, "measure": RULED_SEED_COUNT, "close": RULED_SEED_COUNT}
#: The run stops before it starts when C: has less than this free (owner, 2026-12-17).
MIN_FREE_BYTES = 40 * 1024 ** 3
GATE_WORKERS = 8  # a seed's gates at once on its finished world; the slow ones are five queries
MAX_LANES = 4  # ports 55432, 55434..55436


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
    alone: bool = False  # `apart` gates that also widen no other `apart` gate's width (ruling 20261221-0700, condition 5)
    family: str = ""  # 17(a) gates judged as a family of their own: they widen no other gate's (ruling 20261221-1500, condition 5)
    pooled: bool = False  # truth-side gates whose statistic is (part, whole): the band holds every seed's parts over every seed's wholes
    waiting: str = ""  # why this gate may read no world yet: it is not checked, and it neither passes nor fails
    centre_se: float = 0.0  # 17(a) gates whose centre is itself a mean: its standard error joins the seeds' (ruling 20261220-2200)

    def __post_init__(self):
        if self.kind not in ("hard", "draw", "mean"):
            raise ValueError(f"gate {self.name}: unknown kind {self.kind!r}")
        if self.kind == "draw" and self.min_pass_rate is None:
            raise ValueError(f"gate {self.name}: a draw gate needs its registered min_pass_rate")
        if self.kind == "mean" and (self.band is None) == (self.centre is None):
            raise ValueError(f"gate {self.name}: a mean gate needs its band rule or its registry centre, not both")
        if self.pooled and not (self.truth_side and self.band):
            raise ValueError(f"gate {self.name}: a pooled gate is truth-side and has a band rule")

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


#: The worlds whose plant calendar may change by more than harness.WEEKS_IT_MAY_CHANGE. Owner, 2026-12-26: "World 19: accepted by name, with the two-week
#: limit and the counting unchanged." Any other world past the limit still makes its run a rehearsal.
CALENDAR_ACCEPTED = frozenset({19})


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
    failures: dict[int, dict] = field(default_factory=dict)  # seed -> {failed test: its message}, public tests only
    legs: dict[int, dict] = field(default_factory=dict)  # seed -> disaster 1's legs there (seed_case_pack.record), with its switch on
    calendar: dict[int, str] = field(default_factory=dict)  # seed -> harness.CALENDAR_WORDS, where the lost weeks changed the plant's calendar
    online_waits: dict[int, dict] = field(default_factory=dict)  # seed -> online_waits.py's two words, in the one job alone
    measurement: bool = False  # tier=measure: figures for a decision, never a close (ruling 20261226-0230)

    @property
    def came_back(self) -> list[int]:
        """The seeds whose world was built with disaster 1 off because the script could not be carried out there, but for those the owner accepted."""
        return sorted(s for s, at in self.legs.items() if at["why"] and not _without_disaster_1(s, at["why"]))

    @property
    def past_the_calendars_limit(self) -> list[int]:
        """The seeds whose plant calendar the lost weeks changed by more than two weeks, but for the world the owner accepted by name."""
        import harness
        return sorted(s for s, said in self.calendar.items() if said == harness.CALENDAR_WORDS[1] and s not in CALENDAR_ACCEPTED)

    @property
    def passed(self) -> bool:
        """A run that holds a world that came back is a rehearsal: it never passes (ruling 20261225-0100, section 4), but for the four worlds the owner
        accepted (2026-12-25). Nor does one with a world whose calendar the lost weeks changed by more than two weeks (ruling 20261225-1400,
        tripwire 1), but for world 19, which the owner accepted by name (2026-12-26). Nor does a measurement, whatever its gates say:
        `waiting` gates are left out of this verdict, so without that line a run with them unjudged could pass."""
        return not self.measurement and not self.came_back and not self.past_the_calendars_limit and all(v["passed"] for v in self.verdicts.values() if "waiting" not in v)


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


class Stages:
    """Seconds by stage, one line a seed in the lane's log: where a slow run went is read off it, not worked out."""

    def __init__(self, seed: int):
        self.seed, self.at, self.took = seed, time.time(), []

    def mark(self, stage: str) -> None:
        now = time.time()
        self.took.append(f"{stage} {now - self.at:.0f}")
        self.at = now

    def report(self) -> None:
        print(f"{time.strftime('%H:%M:%S')} seed {self.seed}: seconds by stage: {', '.join(self.took)}", flush=True)


def own_trends(seed: int) -> None:
    """The sigma estimators divide out each product's trend, which seed_config draws from $CINDERHAVEN_RUN_SEED when it is
    imported. Until 2026-12-19 a lane never set it, so seeds 1 to 29 were read with seed 0's trends."""
    import seed_config
    if seed_config.RUN_SEED != seed:
        raise RuntimeError(f"seed {seed}'s world would be read with run seed {seed_config.RUN_SEED}'s product trends")


def once_a_seed(measure: Callable[[], object]) -> Callable[[int], object]:
    """`measure` run once a seed and kept, for gates that read one result between them, on however many threads."""
    kept, lock = {}, threading.Lock()

    def get(seed: int):
        with lock:
            if seed not in kept:
                kept[seed] = measure()
            return kept[seed]
    return get


class Outcomes(dict):
    """{test: outcome}, with the messages of the failed tests that cannot reach truth (tests/public_failures.py)."""
    failures: dict[str, str] = {}


def _accepted(entry: dict, outcomes: dict) -> None:
    entry["acceptance"] = outcomes
    if getattr(outcomes, "failures", None):
        entry["failures"] = outcomes.failures


def seed_entry(seed: int, rebuild, gates: list[Gate], fingerprint=None, measure=None, truth_store=None,
               accept=None, workers: int = 1) -> dict:
    """Rebuild one seed and return its progress line: every gate's outcome, or what refused the build.

    With `workers` over 1 the gates run at once: each only reads the finished world, on its own connection. The world's
    hash and the measures follow, and the acceptance tests start only when all of them are done."""
    clock = Stages(seed)
    try:
        rebuild(seed)
    except SeedNotBuilt as e:
        print(f"seed {seed}: not built, {e.detail}", flush=True)
        entry = {"seed": seed, "commit": _commit(), "not_built": e.detail}
        if measure is not None and e.detail.get("guard") == "dbt_tests":
            entry["measures"] = measure(seed)
        if accept is not None and e.detail.get("guard") == "dbt_tests":
            _accepted(entry, accept(seed))
        return entry
    clock.mark("build")
    gates = [g for g in gates if not g.waiting]
    if workers > 1:
        with ThreadPoolExecutor(workers) as pool:
            checked = list(pool.map(lambda g: g.check(seed), gates))
    else:
        checked = [g.check(seed) for g in gates]
    outcomes = {}
    for g, o in zip(gates, checked):
        stat = o.statistic
        if g.truth_side:
            if stat is None:
                raise ValueError(f"gate {g.name}: a truth-side gate measured nothing at seed {seed}")
            truth_store.write(g.name, seed, stat)
            stat = None
        elif g.reads_truth and stat is not None:
            raise ValueError(f"gate {g.name} reads truth; its record may hold a boolean only")
        outcomes[g.name] = {"seed": seed, "passed": bool(o.passed), "statistic": stat}
    clock.mark("gates")
    entry = {"seed": seed, "commit": _commit(), "outcomes": outcomes}
    if fingerprint is not None:
        entry["world"] = fingerprint(seed)
        clock.mark("hash and save, what was left")
    if measure is not None:
        entry["measures"] = measure(seed)
        clock.mark("measures")
    if accept is not None:  # last: the world is hashed and measured before any test runs on it
        _accepted(entry, accept(seed))
        clock.mark("acceptance")
    clock.report()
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


def family_size(gates: list[Gate], gate: Gate) -> int:
    """k in 17(a)'s family-wise width: every gate of the run with a registry centre, on either side of truth."""
    family = [g for g in gates if g.centre is not None and g.family == gate.family]
    if gate.family:
        return len(family)
    if gate.alone:
        return len(family)
    return max(sum(1 for g in family if not g.alone and (gate.apart or not g.apart)), 1)


def _judged(rec: RunRecord, results: list[dict], repeat: Optional[dict], gates: list[Gate], truth_store,
            truth_verdicts: Optional[dict[str, bool]] = None) -> RunRecord:
    """`truth_verdicts`: the truth-side gates' pass or fail when another machine judged them, so no value is here."""
    for e in results:
        if "outcomes" not in e:
            continue
        for g in gates:
            if not g.waiting and (truth_verdicts is None or not g.truth_side):
                rec.outcomes[g.name].append(e["outcomes"][g.name])
        if "world" in e:
            rec.worlds[e["seed"]] = e["world"]
    rec.built_at = {e["seed"]: e["commit"] for e in results}
    rec.not_built = {e["seed"]: e["not_built"] for e in results if "not_built" in e}
    rec.measures = {e["seed"]: e["measures"] for e in results if "measures" in e}
    rec.acceptance = {e["seed"]: e["acceptance"] for e in results if "acceptance" in e}
    rec.failures = {e["seed"]: e["failures"] for e in results if "failures" in e}
    rec.legs = {e["seed"]: e["disaster_1"] for e in results if "disaster_1" in e}
    rec.calendar = {e["seed"]: e["plant_calendar"] for e in results if "plant_calendar" in e}
    rec.online_waits = {e["seed"]: e["online_waits"] for e in results if "online_waits" in e}
    rec.repeat = repeat
    for g in gates:
        if g.waiting:
            rec.verdicts[g.name] = {"kind": "mean", "truth_side": True, "passed": None, "waiting": g.waiting}
        elif truth_verdicts is not None and g.truth_side:
            rec.verdicts[g.name] = {"kind": "mean", "truth_side": True, "passed": truth_verdicts[g.name] is True}
        else:
            rec.verdicts[g.name] = judge(g, rec.outcomes[g.name], truth_store, k=family_size(gates, g))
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


#: Outcomes that are right: a pass, a listed test failing as listed, or one that a linked check stands in for in a world with disaster 1
#: (tests/expected_red.py's WITHOUT; tests/test_disaster_1_lists.py holds the two together).
JUDGED_WITHOUT = "judged without disaster 1"
EXPECTED = ("passed", "xfailed", "seed 0 only", JUDGED_WITHOUT)


#: The PC's seed-0 run has these; the GitHub record names them as not run there. Test A and its 30-seed check run code
#: from a private repository (Test A reads trial 0's catalogue, the same at every seed, which the second proves). The
#: third searches this PC's files for this PC's truth-side store; on GitHub the truth job searches the lanes' files.
PC_ONLY = ("tests/acceptance/test_pre_registered_gates.py::test_test_a_passes_on_the_replayed_trial",
           "tests/acceptance/test_pre_registered_gates.py::test_test_as_verdict_is_the_same_at_every_one_of_the_30_run_seeds",
           "tests/acceptance/test_truth_leak.py::test_no_public_seed_run_file_carries_a_truth_side_value")
HELD_BACK = ("seed 0 only", "PC only")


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
    pc_only = sorted({t for o in by_seed.values() for t, w in o.items() if w == "PC only"})
    for t in set(pc_only) - set(PC_ONLY):
        wrong.setdefault(t, {})["not run"] = sorted(by_seed)
    return {"kind": "acceptance", "passed": bool(tests) and not wrong and not not_run, "tests": len(tests),
            "seeds": len(by_seed), "seeds_not_run": not_run, "wrong": wrong,
            "pc_only": pc_only, "judged_without_disaster_1": sorted(t for t in tests if any(by_seed[s].get(t) == JUDGED_WITHOUT for s in by_seed)),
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


def judge_truth_side(gate: Gate, outcomes: list[dict], truth_store, k: int = 1) -> dict:
    """The cross-seed mean and its band, computed from the truth-side store. Only pass or fail leaves: the verdict
    names no mean, no band, no seed count. A built seed the store does not hold fails the gate."""
    stats = truth_store.read(gate.name)
    seeds = [o["seed"] for o in outcomes]
    if not seeds or any(s not in stats for s in seeds):
        return {"kind": "mean", "truth_side": True, "passed": False}
    got = [stats[s] for s in seeds]
    if gate.pooled:
        part, whole = map(sum, zip(*got))
        if not whole:
            return {"kind": "mean", "truth_side": True, "passed": False}
        got = [part / whole]
    return {"kind": "mean", "truth_side": True, "passed": bool(judge_mean(gate, got, k)["passed"])}


def family_z(k: int) -> float:
    """17(a) amended (owner, 2026-12-05, spec:DECISIONS#u7-start): the cross-seed mean test is family-wise 95%,
    z for 0.05 / k two-sided, k the number of banded measures the run tests. k = 1 is 1.96."""
    if k < 1:
        raise ValueError("a family needs at least one test")
    return statistics.NormalDist().inv_cdf(1 - 0.05 / (2 * k))


def judge(gate: Gate, outcomes: list[dict], truth_store=None, k: int = 1) -> dict:
    if gate.truth_side:
        return judge_truth_side(gate, outcomes, truth_store, k)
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
    return judge_mean(gate, stats, k)


def judge_mean(gate: Gate, stats: list[float], k: int) -> dict:
    n = len(stats)
    mean = sum(stats) / n
    if gate.centre is None:
        lo, hi = gate.band(n)
    elif n < 2:
        return {"kind": "mean", "passed": False, "error": "a 17(a) band needs at least two seeds"}
    else:  # 17(a): centre from the registry, width z sd / sqrt(n), sd across the seeds, z family-wise over k
        z = family_z(k)
        half = z * math.sqrt(statistics.variance(stats) / n + getattr(gate, "centre_se", 0.0) ** 2)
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
                                "failures": {str(s): f for s, f in rec.failures.items()},
                                "disaster_1": {str(s): at for s, at in rec.legs.items()},
                                "plant_calendar": {str(s): said for s, said in rec.calendar.items()},
                                "band_spread": band_spread(rec)}, indent=2))
    return path


def _print_shelves(rec: RunRecord) -> None:
    """A7.32's and A1.04's signed figures beside what this catalogue's shelves give, at full size, and each seed's reading
    less the expected one: recorded, not judged (ruling 20261220-2200). The owner signs any restatement."""
    import shelf_expectation
    expected = shelf_expectation.centres()
    for k, words in shelf_expectation.gaps().items():
        print(f"  {k}: {words}")
        seen = {o["seed"]: o["statistic"] for o in rec.outcomes.get(k, []) if o.get("statistic") is not None}
        if seen:
            print("    each seed less expected: " + ", ".join(f"{s}: {v - expected[k][0]:+.4f}" for s, v in sorted(seen.items())))


def _print_slowest(rec: RunRecord) -> None:
    """A2.11's share by world, beside its gate: the count over the target is a finding, and goes to U10's close table."""
    import pre_registered_gates
    seen, target = [o["statistic"] for o in rec.outcomes.get(SLOWEST, [])], pre_registered_gates.quartile_target()
    if seen:
        print(f"  slowest quarter of sizes: mean {statistics.fmean(seen):.2%}, highest {max(seen):.2%}, "
              f"{sum(v >= target for v in seen)} of {len(seen)} worlds at or over A2.11's {target:.0%}")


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
    accounts = [m["invoiced_account_terms"] for m in rec.measures.values() if "invoiced_account_terms" in m]
    for key in accounts[0] if accounts else ():
        print(f"  invoiced by account, {key:36s} {statistics.fmean(m[key][0] for m in accounts):,.3f}")
    season = [m["season_as_scanned"] for m in rec.measures.values() if "season_as_scanned" in m]
    for key in season[0] if season else ():
        seen = [m[key][0] for m in season]
        print(f"  {key:44s} {statistics.fmean(seen):.3f}  ({min(seen):.3f}..{max(seen):.3f})")


def band_spread(rec: RunRecord) -> dict:
    """U7's work list (owner, 2026-11-14): each band test's observed range and out-of-band seeds."""
    import band_measures
    return band_measures.spread([{"seed": s, "measures": m} for s, m in sorted(rec.measures.items())])


# ── The platform's gates today ──────────────────────────────────────
# U7 pre-registers the acceptance gates and adds them here. Until then the
# runner judges the two hard gates today's world can answer.

def _harness_conn(role: str):
    """A harness connection running as `role`."""
    import psycopg2
    import harness
    conn = psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5)
    with conn.cursor() as cur:
        cur.execute(f"set role {role}")
    return conn


#: The role every recorded statistic is read with: it has no USAGE on truth (sql/truth_roles.sql), so the database
#: itself refuses a measure that reads truth and was not declared (owner, 2026-12-19).
READER = "cinderhaven_reader"


def _reader_conn():
    return _harness_conn(READER)


SPIKE_CHANNELS = ("distributor", "retailer")
SLOWEST = "a211_slowest_quarter_share"


def _platform_gates() -> list[Gate]:
    def costing_integrity(seed: int) -> Outcome:
        sql = (ROOT / "tests" / "test_costing_integrity.sql").read_text()
        with _reader_conn() as conn:
            with conn.cursor() as cur:
                cur.execute(sql)
                return Outcome(passed=cur.fetchall() == [])

    import band_measures

    def read(of: Callable, connect: Callable = _reader_conn) -> Callable[[], object]:
        def measure():
            with connect() as conn:
                with conn.cursor() as cur:
                    return of(cur)
        return measure

    def recovery_rates(cur) -> dict:
        cur.execute(band_measures.MEASURES["dispute_recovery_rate"][1])
        return {k: float(v) for k, v, _, _ in cur.fetchall()}
    rates = once_a_seed(read(recovery_rates))

    def recovery(tier: str):  # one seed's rate is recorded, never failed (17(a))
        return lambda seed: Outcome(passed=True, statistic=rates(seed)[tier])

    import door_math
    import shelf_expectation
    shares = once_a_seed(read(door_math.no_sales_share))

    def no_sales(t: int):  # A7.32, Door Math (a): one seed's share is recorded, never failed (17(a))
        return lambda seed: Outcome(passed=True, statistic=shares(seed)[t])

    def gap_free(seed: int) -> Outcome:  # A7.33, Door Math (b): a count, hard at every seed
        with _validator_conn() as conn:
            with conn.cursor() as cur:
                return Outcome(passed=door_math.longest_gap_free_run(cur) == 0)

    import scan_draws  # puts generation/ on the path, as door_math does
    import realism_bundle
    bundle = realism_bundle.load()
    draws = once_a_seed(read(lambda cur: scan_draws.measure(cur, bundle)))
    spreads = once_a_seed(read(scan_draws.measure_truth_side, _validator_conn))

    def scan_draw(key: str):  # U9's draw arms (close-out, 2026-12-15): recorded, never failed (17(a))
        def check(seed: int) -> Outcome:
            own_trends(seed)
            return Outcome(passed=True, statistic=(spreads if key in scan_draws.TRUTH_SIDE else draws)(seed)[key])
        return check

    def on_shelves(name: str):  # A7.32 and A1.04 on the shelves this catalogue has (ruling 20261220-2200, for owner review)
        t = int(name[-2]) - 1
        if name.startswith(shelf_expectation.NO_SALES):
            return no_sales(t)
        return scan_draw(f"{shelf_expectation.SIGNED[shelf_expectation.REVENUE]}[y{t + 1}]")
    expected = shelf_expectation.centres()

    import recovery_blend

    def blended(seed: int) -> Outcome:  # A4.07's blend, every dispute counted: recorded, never failed (17(a))
        with _reader_conn() as conn, conn.cursor() as cur:
            return Outcome(passed=True, statistic=recovery_blend.measure(cur))

    import bucket3
    import order_plan
    import order_slopes
    import pre_registered_gates
    # bucket 3 with the partners' own errors, on the types no event is charged as: this login cannot read which rows are errors. bucket3_alone_spike can
    b3_rows = once_a_seed(read(lambda cur: {c: bucket3.calendar_rows(bundle, bucket3.read_rows(cur, c)) for c in SPIKE_CHANNELS}))
    slopes = once_a_seed(read(lambda cur: order_plan.season_slopes(*order_plan.units_by_month(cur))))

    def spike(channel: str, year: int):  # a channel's single year scatters too far to judge at one seed (17(a))
        return lambda seed: Outcome(passed=True, statistic=bucket3.spike(b3_rows(seed)[channel], (year,))[0])

    def slope(what: str):
        return lambda seed: Outcome(passed=True, statistic=slopes(seed)[what])

    def slowest(seed: int) -> Outcome:  # A2.11: a draw at one seed, the target on the mean; seed 0 also has its own test
        with _reader_conn() as conn:
            return Outcome(passed=True, statistic=pre_registered_gates.bottom_quartile_share(
                pre_registered_gates.read_velocity(conn), pre_registered_gates.read_revenue(conn)))
    under = math.nextafter(pre_registered_gates.quartile_target(), 0)
    season = {w: b for w, b in order_slopes.bands(order_slopes.load()).items() if b}
    import season_expectation
    months = once_a_seed(read(season_expectation.measure))

    def month_index(name: str):  # A7.19 by category and month: one seed's reading is recorded, never failed (17(a))
        def check(seed: int) -> Outcome:
            own_trends(seed)
            return Outcome(passed=True, statistic=months(seed)[name])
        return check
    ruled = [Gate(f"bucket3_spike[{c} {y}]", "mean", spike(c, y), centre=bundle.constant("group10_floors", "A719_SPIKE"), apart=True)
             for c in SPIKE_CHANNELS for y in bucket3.SPIKE_YEARS] + [
        Gate(f"order_season_slope[{w}]", "mean", slope(w), band=lambda n, b=b: b) for w, b in season.items()] + [
        Gate(SLOWEST, "mean", slowest, band=lambda n: (0.0, under))] + [  # ruling 20261220-1230, for owner review
        Gate(k, "mean", month_index(k), centre=c, centre_se=se, apart=True, alone=True)  # ruling 20261221-0400, for owner review
        for k, (c, se) in season_expectation.centres().items()]

    import po_terms
    terms = once_a_seed(read(po_terms.measure))

    def po_term(key: str):  # A5.12's levels: one seed's reading is recorded, never failed (17(a))
        return lambda seed: Outcome(passed=True, statistic=terms(seed)[key])
    ruled += [Gate(k, "mean", po_term(k), centre=c, family=po_terms.FAMILY) for k, c in po_terms.centres(bundle).items()]

    import plant_terms
    plant = once_a_seed(read(plant_terms.measure))

    def plant_term(key: str):  # A5.21's share and the fill it causes: one seed's reading is recorded, never failed (17(a))
        return lambda seed: Outcome(passed=True, statistic=plant(seed)[key])
    ruled += [Gate(k, "mean", plant_term(k), centre=c, family=plant_terms.FAMILY)  # U10, for owner review
              for k, c in plant_terms.centres(bundle).items()]

    import scored_terms
    scored = once_a_seed(read(scored_terms.measure))
    ruled += [Gate(k, "mean", lambda seed, k=k: Outcome(passed=True, statistic=scored(seed)[k]), centre=c,
                   family=scored_terms.FAMILY)  # the retailers' score and the short-ship: recorded at one seed, never failed (17(a))
              for k, c in scored_terms.centres(bundle).items()]

    import stock_terms
    stocked = once_a_seed(read(stock_terms.measure))
    ruled += [Gate(k, "mean", lambda seed, k=k: Outcome(passed=True, statistic=stocked(seed)[k]), centre=c,
                   family=stock_terms.FAMILY)  # the plant's stock beside the ledger's: recorded at one seed, never failed (17(a); owner, 2026-12-24)
              for k, c in stock_terms.centres(bundle).items()]

    import invoiced_terms
    invoiced = once_a_seed(read(invoiced_terms.measure))

    def invoiced_term(key: str):  # A1.01's wholesale level, shipped and invoiced: recorded at one seed, never failed (17(a))
        return lambda seed: Outcome(passed=True, statistic=invoiced(seed)[key])
    ruled += [Gate(k, "mean", invoiced_term(k), centre=c, family=invoiced_terms.FAMILY)  # owner, 2026-12-21, for review
              for k, c in invoiced_terms.centres(bundle).items()]

    import trade_terms
    traded = once_a_seed(read(trade_terms.measure))
    ruled += [Gate(k, "mean", lambda seed, k=k: Outcome(passed=True, statistic=traded(seed)[k]), centre=c,
                   family=trade_terms.FAMILY)  # A4.14's share: recorded at one seed, never failed (17(a); owner, 2026-12-21)
              for k, c in trade_terms.centres(bundle).items()]

    import spike_expectation
    alone = once_a_seed(read(lambda cur: bucket3.alone_spikes(bundle, {c: bucket3.structural_rows(cur, c) for c in SPIKE_CHANNELS}),
                             _validator_conn))

    wait = spike_expectation.waiting()

    def alone_spike(name: str):  # what the four bucket3_spike gates cannot see from raw: recorded in the truth-side store
        def check(seed: int) -> Outcome:
            if wait:
                raise RuntimeError(f"{name} may read no world: {wait}")
            return Outcome(passed=True, statistic=alone(seed)[name])
        return check
    ruled += [Gate(k, "mean", alone_spike(k), reads_truth=True, waiting=wait, centre=c, centre_se=se, family=spike_expectation.FAMILY)
              for k, (c, se) in spike_expectation.centres().items()]       # owner queue 20261223-2358, for owner review

    import setup_error_share

    def setup_share(seed: int) -> Outcome:  # A6.16 on the setup errors: recorded in the truth-side store, judged over every seed
        own_trends(seed)                    # the worst-kept sizes are this seed's file's
        with _validator_conn() as conn, conn.cursor() as cur:
            return Outcome(passed=True, statistic=setup_error_share.measure(cur))
    ruled += [Gate(setup_error_share.GATE, "mean", setup_share, reads_truth=True, pooled=True, band=lambda n: setup_error_share.BAR)]

    import rate_queries
    deducted = once_a_seed(lambda: _with(_validator_conn, rate_queries.a401_measure))
    ruled += [Gate(k, "mean", lambda seed, k=k: Outcome(passed=True, statistic=deducted(seed)[k]), reads_truth=True, band=lambda n, b=b: b)
              for k, b in rate_queries.a401_bands(bundle.constant("group10_floors", "OPDED")).items()]  # A4.01's rate, on the average alone (owner, 2026-12-30)

    import copack_terms
    copacked = once_a_seed(read(copack_terms.measure))
    ruled += [Gate(k, "mean", lambda seed, k=k: Outcome(passed=True, statistic=copacked(seed)[k]), centre=c,
                   family=copack_terms.FAMILY)  # A5.22's share: recorded at one seed, never failed (17(a); owner, 2026-12-24)
              for k, c in copack_terms.centres(bundle).items()]

    import cancel_terms
    from seed_ladder import SHARE_ACCOUNT
    cancels = once_a_seed(read(lambda cur: cancel_terms.measure(cur, bundle, SHARE_ACCOUNT)))
    ruled += [Gate(name, "mean", lambda seed, k=name: Outcome(passed=True, statistic=cancels(seed)[k]), band=band)
              for name, band in ((cancel_terms.FLOORS, lambda n: cancel_terms.floor_band(bundle, n)),  # U10, for owner review
                                 (cancel_terms.LATE, lambda n: poisson_band(cancel_terms.late_mean(bundle), n)))]

    centres = band_measures.registry_centre("dispute_recovery_rate")
    return [Gate("costing_integrity", "hard", costing_integrity)] + [
        Gate(f"dispute_recovery_rate[{t}]", "mean", recovery(t), centre=c) for t, c in sorted(centres.items())] + [
        Gate(k, "mean", on_shelves(k), centre=c, centre_se=se, apart=k.startswith(shelf_expectation.REVENUE))
        for k, (c, se) in expected.items()] + [
        Gate("a733_longest_gap_free_run", "hard", gap_free, reads_truth=True)] + [
        Gate(k, "mean", scan_draw(k), centre=c, apart=k.startswith("a104_"),  # reviewer, 2026-12-18
             reads_truth=k in scan_draws.TRUTH_SIDE)
        for k, c in scan_draws.centres(bundle).items() if not k.startswith("a104_")] + [
        Gate(recovery_blend.GATE, "mean", blended, centre=recovery_blend.registered(), apart=True)] + ruled  # owner, 2026-12-18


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

#: A built world being hashed and saved while the gates read it, {seed: future}: `_platform_world` waits for it, and
#: no acceptance test starts before that. A hash or a save that fails raises there.
_SAVING: dict[int, Future] = {}


def _hash_and_save(cache, seed: int, tripped: Optional[dict]) -> dict:
    """The world's hashes, with the dump taken at the same time: both only read it."""
    with ThreadPoolExecutor(1) as pool:
        world = pool.submit(_hash_world)
        cache.save(seed, world.result, tripped, _commit())
        return world.result()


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
        if tripped is None:
            pool = ThreadPoolExecutor(1)
            _SAVING[seed] = pool.submit(_hash_and_save, cache, seed, None)
            pool.shutdown(wait=False)
            _COLLECTING[seed] = _collect(seed)
        elif tripped.get("guard") == "dbt_tests":
            _JUST_HASHED[seed] = _hash_and_save(cache, seed, tripped)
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
    import band_measures
    with _reader_conn() as conn:
        import scan_revenue  # puts generation/ on the path
        import realism_bundle
        bundle = realism_bundle.load()
        with conn.cursor() as cur:
            found = scan_revenue.measure(scan_revenue.read(cur, bundle), scan_revenue.identity(bundle))
            trade = trade_terms(cur)
            produced = production_terms(cur)
            import invoiced_terms
            by_account = invoiced_terms.accounts(cur, bundle)
            import season_expectation
            season = {k: v for k, v in season_expectation.measure(cur).items() if k.startswith(season_expectation.SCANNED)}
        return {**band_measures.measure(conn), "scan_revenue_terms": {k: [v, None, None] for k, v in found.items()},
                "trade_share_terms": trade, "production_terms": produced,
                "invoiced_account_terms": {k: [v, None, None] for k, v in by_account.items()},
                "season_as_scanned": {k: [v, None, None] for k, v in season.items()}}


#: What A5.29's minimum moves, by seed (ruling 20261221-0230, condition 10). Costing tables only.
PRODUCTION_SQL = """
    SELECT 'runs', count(*)::float8 FROM costing.fct_production_runs
    UNION ALL SELECT 'runs under 10,000 units', count(*) FROM costing.fct_production_runs WHERE units_produced < 10000
    UNION ALL SELECT 'units sold after expiry', coalesce(sum(s.units), 0) FROM costing.fct_lot_shipments s
        JOIN costing.dim_inventory_lots l USING (lot_code) WHERE s.sold_on > l.expiry_date
    UNION ALL SELECT 'stockout share ' || extract(year FROM snapshot_date), avg((units_on_hand = 0)::int)
        FROM costing.fct_inventory_snapshot GROUP BY extract(year FROM snapshot_date)
    UNION ALL SELECT 'year-end units on hand ' || extract(year FROM snapshot_date), sum(units_on_hand)
        FROM costing.fct_inventory_snapshot WHERE snapshot_date IN
            (SELECT max(snapshot_date) FROM costing.fct_inventory_snapshot GROUP BY extract(year FROM snapshot_date))
        GROUP BY extract(year FROM snapshot_date)
    UNION ALL SELECT 'cost of goods ' || extract(year FROM s.sold_on), sum(s.units * r.lot_cost / r.units_produced)
        FROM costing.fct_lot_shipments s JOIN costing.dim_inventory_lots l USING (lot_code)
        JOIN costing.fct_production_runs r USING (run_id) GROUP BY extract(year FROM s.sold_on)
    UNION ALL SELECT w.what || coalesce(' ' || extract(year FROM r.completed_date), ', the window'),
            sum(w.v) FILTER (WHERE s.supplier_type = 'copacker') / sum(w.v)
        FROM costing.fct_production_runs r JOIN costing.dim_suppliers s USING (supplier_id)
        CROSS JOIN LATERAL (VALUES ('co-packed share of cost', r.lot_cost::float8),
                                   ('co-packed share of units', r.units_produced::float8)) w(what, v)
        WHERE r.completed_date BETWEEN '2023-01-01' AND '2025-12-31'
        GROUP BY GROUPING SETS ((w.what), (w.what, extract(year FROM r.completed_date)))"""


def production_terms(cur) -> dict[str, list]:
    """Findings, with no band of their own. The last: empty size-weeks the production-timing test passes only on an order
    still waiting at the window's end (owner, 2026-12-22: more than a handful over 30 seeds goes back to them)."""
    acceptance = str(ROOT / "tests" / "acceptance")
    if acceptance not in sys.path:
        sys.path.append(acceptance)
    import test_production_runs as rule
    cur.execute(PRODUCTION_SQL)
    found = {k: [float(v), None, None] for k, v in cur.fetchall()}
    args, waiting = rule.read_rule(cur)
    return {**found, "empty weeks excused by a waiting order": [float(len(rule.excused_by_waiting(*args, waiting=waiting))), None, None]}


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
    if seed in _SAVING:
        return _SAVING.pop(seed).result()
    return _JUST_HASHED.pop(seed, None) or _hash_world()


#: Where a seed-independent test runs at seed 0: a port nothing listens on, so a test on the list that reads the
#: world fails there instead of passing on it (tests/acceptance/seed_independent.json).
NO_WORLD_PORT = "1"


class PytestRun:
    """One pytest run of `marks` over `what` against `vals`' database. It collects at once and runs no test until
    `outcomes()` says go. The output is dropped, because a failure's text can hold a truth value; the plugin hands over
    the messages of failed tests that cannot reach truth."""

    def __init__(self, seed: int, marks: str, vals: dict, may_be_empty: bool = False,
                 what: tuple[str, ...] = ("tests",), extra: dict[str, str] | None = None):
        import harness
        self.seed, self.marks, self.ok = seed, marks, (0, 5) if may_be_empty else (0,)
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        self.tmp = tempfile.TemporaryDirectory(dir=OUT_DIR)  # not %TEMP%: Storage Sense empties it on a full disk
        self.out, self.go = Path(self.tmp.name) / "outcomes.json", Path(self.tmp.name) / "go"
        self.said = Path(self.tmp.name) / "failures.json"
        self.child = subprocess.Popen(
            [sys.executable, "-m", "pytest", "-q", "-p", "acceptance_outcomes", "-m", marks, *what], cwd=ROOT,
            env={**harness.child_env(vals, seed), **(extra or {}), "CINDERHAVEN_OUTCOMES": str(self.out),
                 "CINDERHAVEN_FAILURES": str(self.said),
                 "CINDERHAVEN_WAIT_FOR": str(self.go)}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def start(self) -> None:
        self.go.touch()

    def stop(self) -> None:
        """Ends this run's own pytest if it is still going, and clears its folder."""
        if self.child.poll() is None:
            self.child.kill()
        self.child.wait()
        self.tmp.cleanup()

    def outcomes(self) -> dict[str, str]:
        """{test: outcome}. Collecting nothing (pytest exit 5) is a stop unless `may_be_empty`."""
        seed, ok = self.seed, self.ok
        self.start()
        try:
            code = self.child.wait()
            if code not in (*ok, 1) or not self.out.exists():
                raise RuntimeError(f"seed {seed}: the acceptance run did not finish (pytest exit {code}); run "
                                   f'pytest -m "{self.marks}" tests on this world to see why')
            outcomes = Outcomes(json.loads(self.out.read_text(encoding="utf-8")))
            if self.said.exists():
                outcomes.failures = json.loads(self.said.read_text(encoding="utf-8"))
        finally:
            self.stop()
        ran = {t: o for t, o in outcomes.items() if o not in HELD_BACK}
        if (code in ok) != all(o in EXPECTED for o in ran.values()):
            raise RuntimeError(f"seed {seed}: pytest exit {code} does not match the outcomes it reported")
        return outcomes


def _pytest_outcomes(seed: int, marks: str, vals: dict, may_be_empty: bool = False,
                     what: tuple[str, ...] = ("tests",)) -> dict[str, str]:
    return PytestRun(seed, marks, vals, may_be_empty, what).outcomes()


def _platform_acceptance(seed: int) -> dict[str, str]:
    """Every acceptance test on this lane's world: {test: outcome}. Live-page tests are left out: no seed moves a
    page. A test marked seed0 compares with run seed 0's recorded world and runs there only. A test marked
    seed_independent reads no world (proven by tests/classify_seed_dependence.py): it runs at seed 0 only, and
    there with no database to reach, so one that starts reading the world fails instead of passing on it."""
    runs = _COLLECTING.pop(seed, None) or _collect(seed)
    try:
        for r in runs:  # seed 0's two run side by side: the second has no database
            r.start()
        first = runs[0].outcomes()
        outcomes = Outcomes(first)
        outcomes.failures = dict(getattr(first, "failures", {}))
        for alone in runs[1:]:
            more = alone.outcomes()
            outcomes.update({t: o for t, o in more.items() if o not in HELD_BACK})
            outcomes.failures.update(getattr(more, "failures", {}))
    finally:
        for r in runs:
            r.stop()
    return outcomes


#: Acceptance runs collecting while a built world is hashed, saved and measured, {seed: runs}.
_COLLECTING: dict[int, list[PytestRun]] = {}


def _no_disaster_1(seed: int) -> dict[str, str]:
    """What this seed's acceptance run is told when its world was built with disaster 1's switch on and has no disaster: it came back, or no size fits."""
    import expected_red
    import harness
    legs = harness.LEGS.get(seed, {}).get("legs")
    if not legs or legs["disaster 1"]:
        return {}
    return {expected_red.NOT_HERE: "1", **({harness.DISASTER_1_OFF: legs["why"]} if legs["why"] else {})}


def _collect(seed: int) -> list[PytestRun]:
    import harness
    vals = harness.harness_values()
    harness.guard(vals)
    these = "acceptance and not pages" + (" and not pc_only" if os.environ.get(ON_GITHUB) == "1" else "")
    if seed != 0:
        return [PytestRun(seed, f"{these} and not seed0 and not seed_independent", vals, extra=_no_disaster_1(seed))]
    return [PytestRun(0, f"{these} and not seed_independent", vals),
            PytestRun(0, f"{these} and seed_independent",
                      {**vals, "HARNESS_PG_PORT": NO_WORLD_PORT}, may_be_empty=True)]


@atexit.register
def _stop_collecting() -> None:
    for runs in _COLLECTING.values():  # a seed that stopped before its tests leaves no pytest waiting
        for r in runs:
            r.stop()


def _with(connect: Callable, of: Callable):
    with connect() as conn:
        return of(conn)


def _validator_conn():
    """A harness connection running as the validator role: the only role the truth-side store answers."""
    import truth_store
    return _harness_conn(truth_store.VALIDATOR)


# ── Lanes: one database and one checkout each ───────────────────────

def lane_port(i: int, vals: dict[str, str]) -> str:
    """Lane 0 is HARNESS_PG_PORT, the single-database run's. Lane i is HARNESS_PG_PORT_<i+1>."""
    import harness
    from dotenv import dotenv_values
    if i == 0:
        return vals["HARNESS_PG_PORT"]
    key = f"HARNESS_PG_PORT_{i + 1}"
    file_vals = dotenv_values(harness.HARNESS_ENV) if harness.HARNESS_ENV.exists() else {}
    return os.environ.get(key) or file_vals.get(key) or str(55433 + i)  # 55434, 55435, 55436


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
                r = subprocess.run(cmd, cwd=tree, env={**env, "CINDERHAVEN_RUN_SEED": str(seed)}, stdout=f,
                                   stderr=subprocess.STDOUT)  # the draw gates read this seed's product trends
            if r.returncode != 0 or not out.exists():
                raise RuntimeError(f"lane {i + 1}, seed {seed}: exit {r.returncode}; see {log}")
            entry = json.loads(out.read_text(encoding="utf-8"))
        print(f"lane {i + 1}: seed {seed}{' (repeat)' if world_only else ''} "
              f"{'not built' if 'not_built' in entry else 'done'} in {time.time() - t0:.0f}s", flush=True)
        return entry

    return lane


#: "1" on a GitHub lane: the truth-side gates are the workflow's truth job's (tests/ci_seeds.py), the `pc_only` tests the PC's.
ON_GITHUB = "CINDERHAVEN_ON_GITHUB"
#: "1" beside it in the one job that builds and judges every world (tests/one_job.py): there the truth-side gates are the lanes'.
ONE_JOB = "CINDERHAVEN_ONE_JOB"


def _lane_child(args) -> int:
    """One seed on this lane's database; its line goes to --lane-out, never the progress file."""
    import truth_store
    if args.lane_world_only:
        entry = repeat_entry(args.lane_seed, _platform_rebuild_fresh, _platform_world)
    else:
        store = truth_store.TruthStore(Path(args.lane_truth), _validator_conn)
        gates = [g for g in _platform_gates() if not (g.truth_side and os.environ.get(ON_GITHUB) == "1" and os.environ.get(ONE_JOB) != "1")]
        entry = seed_entry(args.lane_seed, _platform_rebuild, gates, _platform_world,
                           _platform_measures, store, _platform_acceptance, workers=GATE_WORKERS)
        if os.environ.get(ON_GITHUB) != "1" and "not_built" not in entry:      # a reading, no gate: it stays in the truth-side store
            import a402_split
            a402_split.record(args.lane_seed, _validator_conn, store)
        if os.environ.get(ONE_JOB) == "1" and "not_built" not in entry:         # yes or no twice, for this job's log alone
            import ci_seeds
            entry["online_waits"] = ci_seeds._online_waits()
    if "outcomes" in entry:      # this child's output is the lane's log, which stays on the runner
        import rate_queries
        print(rate_queries.a401_line(args.lane_seed, _with(_reader_conn, rate_queries.a401_measure)), flush=True)
    import harness
    if args.lane_seed in harness.LEGS:                   # disaster 1 is on. Which center, and which it passed over, stay on the runner
        entry["disaster_1"] = harness.LEGS[args.lane_seed]["legs"]
    if args.lane_seed in harness.CALENDAR:
        entry["plant_calendar"] = harness.CALENDAR[args.lane_seed]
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


# Seed 0 as U10's store sales leave it (DECISIONS 2026-12-19). Each earlier unit's fixture stays, held to the one
# before it by a fast test.
U2_BASELINE = ROOT / "tests" / "fixtures" / "world_hashes_u11.json"


DISK = Path(ROOT.anchor or "C:\\")


def disk_free() -> int:
    import shutil
    return shutil.disk_usage(DISK).free


@contextmanager
def awake():
    """Windows does not go to sleep on its own while a run is going: on 2026-12-18 it slept 5 minutes into the close run
    and nothing ran for 9.5 hours. A closed lid or a flat battery still wins."""
    if sys.platform != "win32":
        yield
        return
    import ctypes
    continuous, system_required = 0x80000000, 0x00000001
    ctypes.windll.kernel32.SetThreadExecutionState(continuous | system_required)
    try:
        yield
    finally:
        ctypes.windll.kernel32.SetThreadExecutionState(continuous)


def main(argv: list[str]) -> int:
    sys.path.insert(0, str(ROOT / "tests"))
    import truth_store
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group()
    g.add_argument("--seeds", type=int, default=None)
    g.add_argument("--tier", choices=sorted(TIERS), help="mid: 6 seeds; close: the ruled 30; measure: the same 30, which close nothing")
    g.add_argument("--repeat", type=int, metavar="N",
                   help="N rebuilds of run seed 0 (determinism), recorded as repeats, not seeds")
    for flag, kind in (("--lane-seed", int), ("--lane-out", str), ("--lane-truth", str)):
        p.add_argument(flag, type=kind, help=argparse.SUPPRESS)  # a lane's child process
    p.add_argument("--lane-world-only", action="store_true", help=argparse.SUPPRESS)
    g.add_argument("--judge", type=Path, metavar="PROGRESS",
                   help="judge a finished run's saved seeds again under today's red lists; builds and tests nothing")
    p.add_argument("--retested", type=Path, metavar="RETEST", help="with --judge: tests/retest.py's outcomes, put in "
                   "place of the tests they replace")
    args = p.parse_args(argv)
    if args.lane_seed is not None:
        return _lane_child(args)
    if args.judge:
        return _report(_rejudged(args.judge, args.retested))
    args.seeds = TIERS[args.tier] if args.tier else (args.seeds or RULED_SEED_COUNT)
    import pc_guard
    seed_0_alone = not args.repeat and args.seeds == 1
    if not (os.environ.get(ON_GITHUB) == "1" and (args.repeat or seed_0_alone)
            or os.environ.get(pc_guard.CHILD) and seed_0_alone):  # a reason given and logged: seed 0, never more
        print("refusing: this PC builds no world, seed 0 included (owner, 2026-12-24). Run it on GitHub: "
              "gh workflow run seed-runs.yml --ref <branch> -f tier=seed0|mid|close", file=sys.stderr)
        return 2
    free = disk_free()
    if free < MIN_FREE_BYTES and args.repeat:  # one seed may run below it
        print(f"refusing: {free / 1024 ** 3:.1f} GB free on {DISK}, under the {MIN_FREE_BYTES / 1024 ** 3:.0f} GB the "
              "run needs (owner, 2026-12-17). Nothing started.", file=sys.stderr)
        return 2
    with awake():
        return _main_run(args)


def seed0_problems(entry: dict, gates: list[Gate]) -> list[str]:
    """What one seed can show: its world against the baseline, the hard gates, every acceptance test. A cross-seed mean
    is judged on GitHub."""
    if "not_built" in entry:
        why = entry["not_built"]
        return [f"not built: {why.get('guard')} {why.get('why', '')}{', '.join(why.get('tests', []))}".strip()]
    base = json.loads(U2_BASELINE.read_text())["tables"]
    moved = sorted(t for t in set(base) | set(entry["world"]) if base.get(t) != entry["world"].get(t))
    return ([f"moved from the baseline: {', '.join(moved)}"] if moved else []) + [
        f"gate failed: {g.name}" for g in gates if g.kind == "hard" and not entry["outcomes"][g.name]["passed"]] + [
        f"{t}: {o}" + (f": {entry['failures'][t]}" if t in entry.get("failures", {}) else "")
        for t, o in sorted(entry["acceptance"].items()) if o not in EXPECTED]


def _main_run(args) -> int:
    import harness
    import truth_store
    if args.repeat:  # determinism: every rebuild is a real one, never the cache's
        rec = run([0] * args.repeat, _platform_rebuild_fresh, _platform_gates() + [_repeat_gate()])
        rec.mode = f"repeat: {args.repeat} rebuilds of run seed 0; not a multi-seed run"
        return _report(rec)
    dirty = _dirty_inputs()
    if dirty:
        print("refusing: uncommitted changes in files the run reads, so its results would not be "
              f"the committed inputs': {', '.join(dirty)}", file=sys.stderr)
        return 2
    key = inputs_key()[:12]
    lane = database_lane(0, ROOT, harness.harness_values()["HARNESS_PG_PORT"], truth_store.TRUTH_DIR / f"{key}-seed0.jsonl")
    entry = lane(0, False)
    path = OUT_DIR / f"seed0-{key}.json"
    path.write_text(json.dumps(entry), encoding="utf-8")
    problems = seed0_problems(entry, _platform_gates())
    print(f"record: {path}")
    for g in _platform_gates():
        if g.waiting:
            print(f"  {g.name}: {g.waiting}")
    for line in problems or ["seed 0: world as the baseline, hard gates and every acceptance test as expected"]:
        print(f"  {line}")
    return 1 if problems else 0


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
        if "failures" in e:  # a replaced test's message goes with it
            e["failures"] = {t: m for t, m in e["failures"].items() if t in kept}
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


def _without_disaster_1(seed: int, why: str) -> bool:
    """Whether the owner accepted this world without disaster 1, for this reason."""
    sys.path.append(str(ROOT / "generation"))
    from case_pack_why import ACCEPTED
    return ACCEPTED.get(seed) == why


def legs_table(legs: dict[int, dict]) -> list[str]:
    """Disaster 1's legs by run seed, the worlds it came back from first. Yes or no, and a reason: nothing drawn."""
    if not legs:
        return []
    sys.path.append(str(ROOT / "generation"))
    from case_pack_why import WHY
    back = {s: WHY[at["why"]] for s, at in sorted(legs.items()) if at["why"]}
    asks = [q for q in next(iter(legs.values())) if q != "why"]
    new = [s for s in back if not _without_disaster_1(s, legs[s]["why"])]
    said = [f"A REHEARSAL, NOT A CLOSE RUN: disaster 1 came back in {len(new)} worlds the owner has not accepted without it"] if new else []
    said += [f"disaster 1 is wholly off in {len(back)} of {len(legs)} worlds: an average of its figures is over {len(legs) - len(back)} worlds"] if back else []
    return said + [
        f"  seed {s}: {why}" for s, why in back.items()] + ["disaster 1's legs"] + [
        f"  {q}: seeds {', '.join(str(s) for s, at in sorted(legs.items()) if at[q]) or 'none'}" for q in asks]


def _report(rec: RunRecord) -> int:
    for line in [*legs_table(rec.legs), *(f"  seed {s}: {said}" + (" (accepted by the owner, 2026-12-26)" if s in CALENDAR_ACCEPTED else "")
                                          for s, said in sorted(rec.calendar.items()))]:
        print(line)
    path = write_record(rec)
    print(f"record: {path}  ({rec.mode})")
    for name, v in rec.verdicts.items():
        fam = f"  ({shown(v)}; family k={v['family_k']}, z={v['z']})" if "family_k" in v else ""
        word = v["waiting"] if "waiting" in v else "FAIL" if not v["passed"] else f"RED until {v['red_until']}" if v.get("gate_failed") else "PASS"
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
        for t in a["pc_only"]:
            print(f"  not run here, needs the PC's seed-0 run: {t}")
        for t, w in a["wrong"].items():
            print(f"  acceptance wrong: {t}: " + "; ".join(f"{o} at {s}" for o, s in w.items()))
            for s, said in sorted(rec.failures.items()):
                if t in said:
                    print(f"    seed {s}: {said[t]}")
    _print_scan_terms(rec)
    _print_shelves(rec)
    _print_slowest(rec)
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
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    if not any(a.startswith("--judge") for a in sys.argv):
        pc_guard.require("a world build")
    sys.exit(main(sys.argv[1:]))
