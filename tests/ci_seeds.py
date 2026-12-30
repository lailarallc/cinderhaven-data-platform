"""Every world build, on GitHub Actions (.github/workflows/seed-runs.yml; owner, 2026-12-19 and 2026-12-24). This PC builds none.

    calibrated  refuses a close run whose store sales are not the ones `bias` was last registered on
    plan   the run's jobs, as the workflow's matrix: a few seeds each, and one more that builds seed 0 again
    lane   one job's seeds: full build, gates, measures and acceptance tests
    truth  every seed's truth-side statistic, on ONE runner, and each gate's cross-seed verdict from them
    judge  the run's verdict, from the lanes' files and the truth job's
    seed0  seed 0 alone: its world against the baseline, the hard gates and every acceptance test. Sends its hashes and
           the canon's keys, so a baseline can be re-recorded; probes too, if named
    probe  a sizing question put to a few worlds: tests/probes/<name>.py's figures, read as the role that cannot read truth
    compare  a change with no switch: each world built at another commit and at this one, on one runner. Sends what moved
           (the probe's `moves`), never a level
    pool   the pool by type and year over the 30 worlds, on one runner of the private repository: the average alone, in whole thousands
           (tests/probes/pool_by_type.py). Refused here
    switch  turns one switch on in the runner's own copy, before seed0 or compare; the file seed0 sends says so
    costing  seed 0 built at two fixed commits, and whether build c moved costing only by moving Amazon orders (tests/probes/costing_moves.py).
           Prints four checks and its counts; nothing uploaded.
    bias   WEEK_BIAS's and DOOR_BIAS's calibrations over thirty worlds' demand, no truth read (tests/week_bias.py,
           tests/door_bias.py); run alone
    plant  the rate the plant's stockouts are drawn at, solved once on run seeds 3000 to 3029 (tests/plant_rate.py).
           Prints it; no truth read, no gate judged, nothing uploaded.

The repository is public, so its logs and its files are too. No truth-derived value leaves a runner:

1. A lane leaves the truth-side gates out. The truth job computes every seed's statistic and judges the cross-seed mean
   on its own runner, and `truth_file` writes one boolean a gate. A value has no field to go in.
2. Every other statistic is read as cinderhaven_reader, which has no USAGE on truth: the database refuses it
   (seed_runs.READER). An undeclared truth read stops the lane.
3. `public_entry` writes named fields only, each checked by type, and raises on any other. A gate that reads truth and
   records a boolean (A7.33) sends the boolean. A refused build sends the guard's name and no figure. A failed
   acceptance test sends its assertion message only when it cannot reach truth (tests/public_failures.py).
4. The truth job, which holds the real values, searches every lane's file and its own for them (`refuse_a_leak`), stops
   the run if one is there, and names the gate. One seed's share in a pooled gate is a small fraction that turns up by
   chance: it is looked for in the job's own file, and in the lanes' the gate's name is (ruling 20261226-0600).
5. Children write to files on the runner, never to the log. After a failure `where_it_failed` prints file, line and
   exception type, never the message, which can quote a row.
6. The workflow uploads those files by exact name. World dumps hold truth: none is uploaded, none goes to the Actions
   cache, and the runner is destroyed at the end of its job.
"""
from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import public_failures  # noqa: E402
from public_failures import planted_on  # noqa: E402
import seed_runs  # noqa: E402
from where_failed import where_it_failed  # noqa: E402

PUBLIC = ROOT / "output" / "public"         # the only folder the workflow uploads from
PRIVATE = ROOT / "output" / "runner_only"   # children's logs and the truth-side store
SEEDS_A_LANE = {"mid": 2, "measure": 3, "close": 3}
#: The last line of a measurement, in place of a verdict.
MEASURED = "A MEASUREMENT, NOT A CLOSE RUN: it closes nothing, and it never passes"
REPEATED = 0
TRUTH_WORKERS = 3   # databases, and builds at once, on the truth job's runner
#: The store sales, which the two calibrations are measured on.
SCAN_WORLD = ("raw.distribution_log", "raw.scan_data", "raw.stores")
#: seed_all's steps down to the setup errors, in its order: all the truth-side gates need (no dbt, no costing), but for A4.01's rate, which reads every
#: channel's sales and every fine and stops on a world built this far. It is judged in the one job alone (tests/one_job.py), where a build with a disaster goes.
TRUTH_STEPS = ("seed_shared", "seed_scan_data", "seed_dtc", "seed_case_pack", "seed_plant_calendar", "seed_retailer",
               "seed_club_stock", "seed_distributor", "seed_over_ship", "seed_item_setup")
#: What those gates read of a world, beside truth. `judge` holds its hashes to the lanes' full builds; no later step changes it.
TRUTH_WORLD = (*SCAN_WORLD, "raw.distributor_deductions", "raw.retailer_deductions")
WORLD_TABLE = re.compile(r"(raw|costing|copack|voidfinder)\.\w+")
PROBE = re.compile(r"[a-z][a-z0-9_]*")
BRANCH = re.compile(r"origin/[a-z0-9][a-z0-9-]*|[0-9a-f]{40}")
WORDS = (*seed_runs.EXPECTED, *seed_runs.HELD_BACK, "failed", "skipped")
GUARDS = ("void_deletion", "dbt_tests", "disaster_1")


class NotPublic(RuntimeError):
    """A field with no place in a public file. Names the field, never its value."""


def calibration_key(world: dict) -> str:
    """What WEEK_BIAS and DOOR_BIAS were measured on: seed 0's store sales, and the code that redraws and reads them."""
    import door_bias
    import scan_draws as d
    import week_bias
    code = (d.y1_pairs, d.pair_rates, d.sigma_week, d.sigma_door, week_bias.design, week_bias.redraw,
            door_bias.layout, door_bias.redraw)
    read = json.dumps([[world[t] for t in SCAN_WORLD], [inspect.getsource(f) for f in code]], sort_keys=True)
    return hashlib.sha256(read.encode()).hexdigest()


def refuse_stale(tier: str, world: dict) -> None:
    """A close run, and a measurement of the same 30, judge week and door sigma only with a calibration of these store sales: on 2026-12-19 one ran, and
    failed, with the old season's (DECISIONS 2026-12-20)."""
    import scan_draws
    if tier in ("close", "measure") and calibration_key(world) != scan_draws.CALIBRATED_ON:
        raise RuntimeError("store sales or their estimator changed since WEEK_BIAS and DOOR_BIAS were measured: run "
                           "-f tier=bias on this commit, register what it prints, then run close")


def refuse_waiting(tier: str) -> None:
    """A close run closes the unit, so it may not start while a gate waits for its centres."""
    import spike_expectation
    if tier == "close" and (why := spike_expectation.waiting()):
        raise RuntimeError(f"the spike gates are {why}. Draw them (tests/spike_expectation.py), commit the fixture, then run close")


def refuse_measured(tier: str) -> None:
    """A measurement is for the time before the spike gates have centres: they read no world in it. Once they have them, the run to start is close."""
    import spike_expectation
    if tier == "measure" and not spike_expectation.waiting():
        raise RuntimeError("the spike gates have their centres, and a measurement may not read them: run close")


def refuse_lanes(root: Path = ROOT) -> None:
    """The lanes send every world's own figures to public files. With a disaster on, beside the same world without it, they are the disaster's size
    (rulings 20261226-1700 and 20261226-1800): those builds go through tests/one_job.py. A world alone (`seed0`, `worlds`) uploads no lane file."""
    if on := sorted({"seed_case_pack.CASE_PACK_ON", "seed_price_inversion.INVERSION_ON"} & set(public_failures.planted_on(root))):
        raise NotPublic(f"each world's figures, with {', '.join(on)}: run -f tier=whole-measure or whole-close")


def plan(tier: str) -> dict:
    seeds, n = list(range(seed_runs.TIERS[tier])), SEEDS_A_LANE[tier]
    lanes = [{"lane": i // n + 1, "seeds": " ".join(map(str, seeds[i:i + n])), "repeat": "false"}
             for i in range(0, len(seeds), n)]
    return {"include": [*lanes, {"lane": len(lanes) + 1, "seeds": str(REPEATED), "repeat": "true"}]}


# ── What may leave ──────────────────────────────────────────────────

def _keys(d: dict, allowed: set, where: str) -> None:
    extra = sorted(set(d) - allowed)
    if extra:
        raise NotPublic(f"{where}: {extra}")


def _number(v, where: str):
    if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))):
        raise NotPublic(f"{where}: not a number")
    return v


def public_world(world: dict) -> dict:
    out = {}
    for t, x in world.items():
        if not WORLD_TABLE.fullmatch(t):
            raise NotPublic(f"a hash of {t}")
        _keys(x, {"rows", "hash"}, t)
        if not (isinstance(x["rows"], int) and re.fullmatch(r"[0-9a-f]{32}", x["hash"])):
            raise NotPublic(f"{t}: not a row count and an MD5")
        out[t] = {"rows": x["rows"], "hash": x["hash"]}
    return out


def public_refusal(detail: dict) -> dict:
    if detail.get("guard") not in GUARDS:
        raise NotPublic("a refusal by an unknown guard")
    tests = [t for t in detail.get("tests", []) if re.fullmatch(r"[\w.]+", t)]
    return {"guard": detail["guard"], **({"tests": tests} if detail["guard"] == "dbt_tests" else {}),
            **({"why": _reason(detail["why"])} if detail["guard"] == "disaster_1" else {})}


def _reason(why: str) -> str:
    sys.path.append(str(ROOT / "generation"))
    from case_pack_why import WHY       # and not the seeder, which would fix the run seed and the database here
    if why not in WHY:
        raise NotPublic("a reason disaster 1 does not have")
    return why


def public_legs(legs: dict) -> dict:
    """Disaster 1's legs in one world: yes or no each, and why it came back if it did. Never which center, or which it passed over."""
    _keys(legs, {"why", "disaster 1", "Kroger", "Sprouts", "cuts", "Amazon", "a center passed over by the script's rule"}, "disaster 1's legs")
    if any(not isinstance(v, bool) for q, v in legs.items() if q != "why"):
        raise NotPublic("a leg that is not yes or no")
    return {**legs, "why": legs["why"] and _reason(legs["why"])}


def public_entry(entry: dict, gates: list, measures: set[str]) -> dict:
    """A lane's line for one seed, built from named fields. `gates`: the run's, `measures`: the measures' names."""
    if "repeat_of" in entry:
        _keys(entry, {"repeat_of", "world", "not_built", "disaster_1", "plant_calendar"}, "the repeat")
        out = {"repeat_of": entry["repeat_of"]}
    else:
        _keys(entry, {"seed", "commit", "outcomes", "world", "measures", "acceptance", "failures", "not_built", "disaster_1", "plant_calendar"}, "a seed")
        out = {"seed": entry["seed"], "commit": entry["commit"]}
    if "not_built" in entry:
        out["not_built"] = public_refusal(entry["not_built"])
    if "disaster_1" in entry:
        out["disaster_1"] = public_legs(entry["disaster_1"])
    if "plant_calendar" in entry:
        import harness
        if entry["plant_calendar"] not in harness.CALENDAR_WORDS:
            raise NotPublic("words the plant's calendar does not have")
        out["plant_calendar"] = entry["plant_calendar"]
    if "world" in entry:
        out["world"] = public_world(entry["world"])
    if "outcomes" in entry:
        by_name, out["outcomes"] = {g.name: g for g in gates}, {}
        for name, o in entry["outcomes"].items():
            g = by_name.get(name)
            if g is None or g.truth_side:
                raise NotPublic(f"an outcome for {name}")
            _keys(o, {"seed", "passed", "statistic"}, name)
            stat = _number(o["statistic"], name)
            if g.reads_truth and stat is not None:
                raise NotPublic(f"a statistic for {name}, which reads truth")
            out["outcomes"][name] = {"seed": entry["seed"], "passed": bool(o["passed"]), "statistic": stat}
    if "measures" in entry:
        out["measures"] = {}
        for name, rows in entry["measures"].items():
            if name not in measures:
                raise NotPublic(f"a measure called {name}")
            out["measures"][name] = {str(k): [_number(x, name) for x in v] for k, v in rows.items()}
    if "acceptance" in entry:
        bad = sorted(t for t, o in entry["acceptance"].items() if o not in WORDS)
        if bad:
            raise NotPublic(f"an outcome that is no known word: {bad[:3]}")
        out["acceptance"] = dict(entry["acceptance"])
    if "failures" in entry:
        for t, said in entry["failures"].items():
            if entry.get("acceptance", {}).get(t) != "failed" or not public_failures.is_public(t, ROOT):
                raise NotPublic("the message of a test that did not fail or can reach truth")
            if not isinstance(said, str) or said != public_failures.short(said) or public_failures.SECRET.search(said):
                raise NotPublic("a failed test's message that is no short line, or names truth")
        out["failures"] = {} if planted_on() else dict(entry["failures"])
    return out


def public_figures(found: dict, where: str) -> dict:
    """A probe's or the canon's figures: a name and a number each, and nothing else."""
    return {str(k): _number(v, where) for k, v in found.items()}


def leaked(text: str, values) -> int:
    """How many of the truth-side `values` `text` holds, to 8 significant digits. The count says nothing of their size."""
    digits = [f"{v:.12f}".lstrip("0.").replace(".", "")[:8] for v in values]
    return sum(d in text.replace(".", "") for d in digits if d)


def searched(gate, stats: list) -> tuple[list[float], list[float]]:
    """A truth-side gate's figures as `leaked` looks for them: (each seed's and the one across the seeds, looked for everywhere; those looked for in the
    truth job's own output alone). A pooled gate's share in one seed is the second kind: a half or two fifths is in any long file by chance, so its digits
    cannot tell a leak (ruling 20261226-0600). With one seed read, the share across the seeds IS that seed's, and goes the same way."""
    if gate.pooled:
        part, whole = map(sum, zip(*stats))
        return [part / whole] if whole and len(stats) > 1 else [], [p / n for p, n in stats if n]
    return [*stats, sum(stats) / len(stats)], []


def refuse_a_leak(public: str, read: list[tuple], own: str = "") -> None:
    """Stops the job if a truth-side figure is in `public`, what other jobs or readers wrote, or in `own`, the truth job's output. `read`: (gate, its
    statistic in each seed). It names the gates and says nothing of a value, a seed or how many."""
    found = []
    for gate, stats in read:
        everywhere, here = searched(gate, stats)
        if leaked(public + own, everywhere) or leaked(own, here) or (gate.pooled and gate.name in public):
            found.append(gate.name)
    if found:
        raise NotPublic(", ".join(found))


def measure_names() -> set[str]:
    import band_measures
    return {*band_measures.MEASURES, "scan_revenue_terms", "trade_share_terms", "production_terms", "invoiced_account_terms",
            "season_as_scanned"}


def truth_file(verdicts: dict[str, dict], worlds: dict[int, dict]) -> dict:
    """The truth job's whole output: a boolean a gate, and the hashes proving which worlds it read."""
    return {"passed": {g: v["passed"] is True for g, v in verdicts.items()},
            "worlds": {str(s): public_world(w) for s, w in worlds.items()}}


# ── The jobs ────────────────────────────────────────────────────────

def lane(number: int, seeds: list[int], repeat: bool) -> int:
    import harness
    os.environ["CINDERHAVEN_WORLD_CACHE_OFF"] = "1"
    os.environ[seed_runs.ON_GITHUB] = "1"
    seed_runs.OUT_DIR = PRIVATE
    port = harness.harness_values()["HARNESS_PG_PORT"]
    build = seed_runs.database_lane(0, ROOT, port, PRIVATE / "no_truth_side_gate_runs_here.jsonl")
    gates, names, lines = seed_runs._platform_gates(), measure_names(), []
    PUBLIC.mkdir(parents=True, exist_ok=True)
    for s in seeds:
        try:
            lines.append(json.dumps(public_entry(build(s, repeat), gates, names)))
        except NotPublic:
            raise
        except Exception:  # noqa: BLE001 - reduced to where, the message withheld
            log = PRIVATE / "lane1.log"
            found = where_it_failed(log.read_text(encoding="utf-8", errors="replace") if log.exists() else "")
            print(f"seed {s} failed: {' > '.join(found)} (messages stay on the runner)", flush=True)
            return 1
        (PUBLIC / f"lane-{number}.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


def _build_scan_world(modules: tuple[str, ...] = ("seed_shared", "seed_scan_data", "seed_case_pack"), keys: bool = True) -> None:
    """The run seed's stores, authorizations and scan rows, on this process's database, disaster 1's weeks in them when it is on. `modules`: more of seed_all's steps,
    in its order; `keys` False drops the foreign keys first, as seed_all does before it loads. A world disaster 1 comes back from is built again with it
    wholly off, as tests/harness.py does; run seed 0 stops."""
    import harness
    vals = harness.harness_values()
    harness.guard(vals)
    harness.apply_roles(vals)
    sys.path.insert(0, str(ROOT / "generation"))
    os.environ["DATABASE_URL"] = harness.dsn(vals)  # this child's own; seed_config reads it on import
    import seed_case_pack
    import seed_config
    os.environ.pop(harness.DISASTER_1_OFF, None)
    try:
        _run_modules(modules, keys)
    except seed_case_pack.ComesBack as e:
        if not seed_config.RUN_SEED:
            raise
        why = e.why
    else:
        return
    # out of the except, so the failed build's connections are let go before its tables are dropped
    os.environ[harness.DISASTER_1_OFF] = why
    print(seed_case_pack.first_line(), flush=True)
    _forget_the_seeders()
    _run_modules(modules, keys)


def _forget_the_seeders() -> None:
    """The next import of each seeder is a fresh one: several keep what the build before them settled."""
    import gc
    for name, m in list(sys.modules.items()):
        if (getattr(m, "__file__", None) or "").startswith(str(ROOT / "generation")):
            del sys.modules[name]
    gc.collect()


def _run_modules(modules: tuple[str, ...], keys: bool) -> None:
    import harness
    import psycopg2
    import seed_all
    with_ddl = psycopg2.connect(harness.dsn(harness.harness_values()))
    with_ddl.autocommit = True
    seed_all.execute_ddl(with_ddl)
    if not keys:
        seed_all.detach_foreign_keys(with_ddl)
    with_ddl.close()
    for module in modules:
        seed_all.run_generator(module)


def _probed(names: list[str]) -> dict:
    """Each named probe's figures on the world in this process's database, read as the role that cannot read truth."""
    import importlib
    found = {}
    for name in names:
        if not PROBE.fullmatch(name):
            raise NotPublic("a probe's name")
        with seed_runs._reader_conn() as conn, conn.cursor() as cur:
            found[name] = public_figures(importlib.import_module(f"probes.{name}").measure(cur), name)
    return found


def _truth_read(seed: int) -> list[tuple]:
    """(gate, [its statistic]) for each truth-side gate, off the world in this process's database, kept on the runner to search what is sent for."""
    import truth_store
    PRIVATE.mkdir(parents=True, exist_ok=True)
    store = truth_store.TruthStore(PRIVATE / f"truth-check-{seed}.jsonl", seed_runs._validator_conn)
    gates = [g for g in seed_runs._platform_gates() if g.truth_side and not g.waiting]
    for g in gates:
        store.write(g.name, seed, g.check(seed).statistic)
    return [(g, list(store.read(g.name).values())) for g in gates]


def _canon_keys() -> dict:
    """sql/canonical_gather.sql's keys on seed 0, as verify_canonical reads them."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import verify_canonical
    keys = {}
    with seed_runs._reader_conn() as conn, conn.cursor() as cur:
        for sql in verify_canonical.gather_statements((ROOT / "sql" / "canonical_gather.sql").read_text(encoding="utf-8")):
            cur.execute(sql)
            for (line,) in cur.fetchall():
                key, _, value = line.partition("|")
                keys[key] = value
    return keys


def _costing() -> dict:
    """The costing fixture's hashes on seed 0, the recorded damage taken back in a transaction that is never committed."""
    import costing_world
    import harness
    import psycopg2
    conn = psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5)      # the validator reads only, and this puts values back
    try:
        return public_world(costing_world.read(conn))
    finally:
        conn.rollback()
        conn.close()


def _online_waits() -> dict:
    """tests/online_waits.py's two words on the world just built."""
    import harness
    import online_waits
    import psycopg2
    conn = psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5)
    try:
        with conn.cursor() as cur:
            return online_waits.read(cur)
    finally:
        conn.close()


def switch(name: str, root: Path | None = None) -> int:
    """Turns `seed_module.SOME_ON` on in this checkout, or the one at `root`. For a runner, whose copy goes with it: no commit holds the switch on."""
    module, _, flag = name.partition(".")
    path = (root or ROOT) / "generation" / f"{module}.py"
    if os.environ.get("GITHUB_ACTIONS") != "true":
        raise RuntimeError("a switch is turned on in a runner's copy only")
    if not re.fullmatch(r"seed_\w+\.[A-Z_]+_ON", name) or not path.exists():
        raise RuntimeError("no such switch")
    text, n = re.subn(rf"(?m)^{flag} = False\b", f"{flag} = True", path.read_bytes().decode("utf-8"))
    if n != 1:
        raise RuntimeError("no such switch, or it is on")
    path.write_bytes(text.encode("utf-8"))
    print(f"on in this run only: {name}", flush=True)
    return 0


def switched_on() -> list[str]:
    """The switches this checkout turns on and its commit does not, so a run's file cannot pass for the commit's."""
    r = subprocess.run(["git", "diff", "-U0", "--", "generation"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True)
    return re.findall(r"(?m)^\+([A-Z_]+_ON) = True\b", r.stdout)


def _seed0_may_send() -> str:
    """What seed 0's run sends, by the build's switches (ruling 20261226-1500): "hashes" and pass or fail with a disaster on, the costing fixture's hashes
    among them (ruling 20261227-0300), "keys" alone with both off in a build that has the misprints, and "all" in any other."""
    import one_job
    planted = set(planted_on())
    return "hashes" if planted & one_job.DISASTERS else "keys" if "seed_lot_errors.LOT_ERRORS_ON" in planted else "all"


def seed0(probes: list[str]) -> int:
    """Seed 0 on one runner. The world's hashes and the canon's keys are sent whether or not they moved, less what _seed0_may_send holds back."""
    may = _seed0_may_send()
    if probes and may != "all":
        _refuse_with_a_plant(probes)
        raise NotPublic(f"a probe beside a run that sends its {may} alone")
    _refuse_levels(probes)
    if lane(1, [REPEATED], False):
        return 1
    entry = json.loads((PUBLIC / "lane-1.jsonl").read_text(encoding="utf-8"))
    not_here = [t for t in seed_runs.PC_ONLY if entry.get("acceptance", {}).get(t) == "PC only"]     # named, as in a close run
    judged = {**entry, "acceptance": {t: o for t, o in entry.get("acceptance", {}).items() if t not in not_here}}
    problems = seed_runs.seed0_problems(judged, [g for g in seed_runs._platform_gates() if not g.truth_side])
    if "not_built" not in entry:
        import harness
        os.environ["DATABASE_URL"] = harness.dsn(harness.harness_values())   # seed_config reads it when a probe imports it
        sys.path.insert(0, str(ROOT / "generation"))
        sent = {"commit": entry["commit"], "switched_on": switched_on()}
        if may != "keys":
            sent["tables"] = entry["world"]
            sent["costing"] = _costing()
        if may != "hashes":
            sent["keys"] = _canon_keys()
        if may == "all":
            sent["probes"] = _probed(probes)
        for line in seed_runs.legs_table({REPEATED: entry["disaster_1"]} if "disaster_1" in entry else {}):
            print(line)
        refuse_a_leak(json.dumps([sent, entry] if may == "all" else sent), _truth_read(REPEATED))
        (PUBLIC / "seed0.json").write_text(json.dumps(sent, indent=1), encoding="utf-8")
        for what, word in (_online_waits() if may != "keys" else {}).items():
            print(f"  {what}: {word}")
        if may == "keys":
            print("both disasters off: the canon's keys alone; the build with them on is the one judged")
            return 0
        print(json.dumps(sent.get("probes", {}), indent=1))
    for line in problems or ["seed 0: world as the baseline, hard gates and every acceptance test as expected"]:
        print(f"  {line}")
    for t in not_here:
        print(f"  not run here, it needs the PC: {t}")
    for t, o in sorted(entry.get("acceptance", {}).items()):
        if o == seed_runs.JUDGED_WITHOUT:
            print(f"  judged on the switch-off build, here by its linked check: {t}")
    return 1 if problems else 0


def worlds(seeds: list[int]) -> int:
    """Each named world's own gates and acceptance tests, by name alone: no figure, no message, no file sent. What only many worlds can judge, and
    what reads truth, is not judged here, so this closes nothing (ruling 20261225-2200, condition 4)."""
    if lane(1, seeds, False):
        return 1
    each, red = [g for g in seed_runs._platform_gates() if g.kind != "mean" and not g.truth_side], False
    for entry in map(json.loads, (PUBLIC / "lane-1.jsonl").read_text(encoding="utf-8").splitlines()):
        found = ["not built"] if "not_built" in entry else [
            f"gate failed: {g.name}" for g in each if not entry["outcomes"][g.name]["passed"]] + [
            f"{t}: {o}" for t, o in sorted(entry["acceptance"].items()) if o not in seed_runs.EXPECTED and t not in seed_runs.PC_ONLY]
        said = f", {entry['plant_calendar']}" if "plant_calendar" in entry else ""
        print(f"WORLD {entry['seed']}: {len(found)} not as expected, {len(each)} gates and {len(entry.get('acceptance', {}))} tests{said}", flush=True)
        for line in found:
            print(f"  {line}", flush=True)
        red |= bool(found)
    return int(red)


def _said_of(seed: int) -> dict:
    """What the world just built says of itself: disaster 1's legs, yes or no, with its switch on, and the plant calendar's fixed words."""
    import harness
    legs, word = harness.LEGS.get(seed, {}).get("legs"), harness.CALENDAR.get(seed)
    if word and word not in harness.CALENDAR_WORDS:
        raise NotPublic("words the plant's calendar does not have")
    return {**({"disaster_1": public_legs(legs)} if legs else {}), **({"plant_calendar": word} if word else {})}


def _probe_child(seed: int, out: Path, names: list[str]) -> int:
    sys.path.insert(0, str(ROOT / "generation"))
    try:
        seed_runs._platform_rebuild_fresh(seed)
        found = _probed(names) | _said_of(seed)
        refuse_a_leak(json.dumps(found), _truth_read(seed))
    except seed_runs.SeedNotBuilt as e:
        found = {"not_built": public_refusal(e.detail)}
    out.write_text(json.dumps(found), encoding="utf-8")
    return 0


def probe(seeds: list[int], names: list[str]) -> int:
    """Prints each world's figures. No gate is judged and nothing is uploaded."""
    _refuse_levels(names)
    worlds = _each_world(seeds, lambda i: ["probe-child", "--names", " ".join(names)], "world probed", workers=1)
    if worlds is None:
        return 1
    for s in seeds:
        print(f"PROBE {s} {json.dumps(worlds[s])}", flush=True)
    return 0


def pool() -> int:
    """Prints the 30-world average of the pool by type and year (tests/probes/pool_by_type.py). No world's own figure is printed or uploaded."""
    from probes import pool_by_type
    try:
        _refuse_with_a_plant(["pool_by_type"])
        pool_by_type.refuse_off(planted_on(), DISASTER_1.exists())
    except ValueError as e:
        raise NotPublic(str(e)) from None
    seeds = list(range(seed_runs.TIERS["close"]))
    worlds = _each_world(seeds, lambda i: ["probe-child", "--names", pool_by_type.WORLD], "world read", workers=1)
    if worlds is None:
        return 1
    if left := [s for s in seeds if "not_built" in worlds[s]]:
        print(f"not averaged: seeds {left} did not build", flush=True)
        return 1
    print(f"POOL {json.dumps(public_figures(pool_by_type.average(worlds), 'pool_by_type'))}", flush=True)
    return 0


def _module(name: str):
    import importlib
    if not PROBE.fullmatch(name):
        raise NotPublic("a probe's name")
    return importlib.import_module(f"probes.{name}")


#: The readings of the pool by type. On a commit that has disaster 1's switch, on or off, none runs outside the private repository: figures with it off are
#: public for good, and beside them any with it on show the disaster (ruling 20261226-0100).
BY_TYPE = {"deduction_types", "pool_by_type"}
DISASTER_1 = ROOT / "generation" / "seed_case_pack.py"
PRIVATE_REPO = "lailarallc/cinderhaven-data-realism"

#: The probes read and allowed on a world with a switch of PLANTS on, each with what it sends. Any other could print a disaster's size or weeks, as the
#: deleted log did, and no search of its figures would know them. Add one only after a review of what it prints.
WITH_A_PLANT = {
    "dollars_a_door": "a year's scan dollars and doors, the whole company's",
    "pool_by_type": "the pool and each type by year, as the average over 30 worlds in whole thousands; `pool` alone runs it, in the private repository (BY_TYPE)",
    "inversion_moves": "three rules as pass or fail, and counts of rows by year (ruling 20261225-1200)",
    "short_dated": "what moved in the pool by year, in whole thousands and tens of rows, no type named; one rule read off truth as pass or fail (rulings 20261225-1130 and -2345)",
    "case_pack_moves": "four rules as pass or fail, counts of POs of 2023 and 2025, every account's, and of the accounts judged (rulings 20261225-1230, 1300 and 1500)",
    "late_claims": "a world at a time, what moved that may not, and no figure; the figures as averages of 30 worlds, from draw_checks.py `late` (ruling 20261226-1000)",
}


def _refuse_with_a_plant(names: list[str], on: str = "") -> None:
    """`on`: a switch that will be turned on in another checkout. Every reading passes here, so BY_TYPE is refused here, whatever is on."""
    if (by_type := sorted(set(names) & BY_TYPE)) and DISASTER_1.exists() and os.environ.get("GITHUB_REPOSITORY") != PRIVATE_REPO:
        raise NotPublic(f"the pool by type, {', '.join(by_type)}: it is read in {PRIVATE_REPO} alone")
    if (on or planted_on()) and (others := sorted(set(names) - set(WITH_A_PLANT))):
        raise NotPublic(f"with an error or a disaster on, the figures of {', '.join(others)}")


def _refuse_levels(names: list[str]) -> None:
    """A probe with `moves` reads levels that may not be sent: `compare` alone runs it."""
    if any(hasattr(_module(n), "moves") for n in names):
        raise NotPublic("the levels of a probe that sends only what moved")
    if not all(hasattr(_module(n), "measure") for n in names):
        raise NotPublic("a reading that goes out as an average alone")
    _refuse_with_a_plant(names)


def compare(before: str, seeds: list[int], name: str) -> int:
    """Each world built at the commit `before` and here, by each one's own code, read by the same probe. The levels stay in PRIVATE; what
    moved is printed. Red when something the probe says must stand still has moved."""
    probe_, there = _module(name), PRIVATE / "before"
    if not BRANCH.fullmatch(before):
        raise NotPublic("a branch's name")
    _refuse_with_a_plant([name])
    PRIVATE.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "worktree", "add", "--detach", str(there), before], cwd=ROOT, check=True, capture_output=True)
    if not (theirs := there / "tests" / "probes" / f"{name}.py").exists():       # written after that commit: it is lent this one's
        shutil.copy(ROOT / "tests" / "probes" / f"{name}.py", theirs)
    sides = [_each_world(seeds, lambda i: ["probe-child", "--names", name], say, workers=1, root=root)
             for root, say in ((there, "world before"), (ROOT, "world after"))]
    if None in sides:
        return 1
    bad = False
    for s in seeds:
        if refused := [w[s]["not_built"] for w in sides if "not_built" in w[s]]:
            print(f"COMPARE {s} not built: {json.dumps(refused)}", flush=True)
            bad = True
            continue
        found, problems = probe_.moves(*(w[s][name] for w in sides))
        print(f"COMPARE {s} {json.dumps(public_figures(found, name))} {'; '.join(problems) or 'the rest stood still'}", flush=True)
        bad |= bool(problems)
    return 1 if bad else 0


def _built_at(commit: str, vals: dict, reads, on: str = "") -> dict:
    """What the comparison `reads` of seed 0 as `commit` builds it, in that commit's own checkout beside this one, on this runner's one database.
    `on`: a switch turned on in that checkout alone."""
    import harness
    side = commit[:7] + ("-on" if on else "")
    tree, log = ROOT.parent / f"{ROOT.name}-{side}", PRIVATE / f"costing-{side}.log"
    seed_runs._git("worktree", "add", "--detach", str(tree), commit)
    if on:
        switch(on, tree)
    t0 = time.time()
    with log.open("w", encoding="utf-8") as f:
        r = subprocess.run([sys.executable, "tests/harness.py", "rebuild"], cwd=tree, stdout=f, stderr=subprocess.STDOUT,
                           env=harness.child_env(vals, REPEATED))
    if r.returncode != 0:
        print(f"{side} failed: {' > '.join(where_it_failed(log.read_text(encoding='utf-8', errors='replace')))} (messages stay on the runner)", flush=True)
        raise RuntimeError("a build failed")
    with seed_runs._reader_conn() as conn, conn.cursor() as cur:
        world = reads.read(cur)
    print(f"{side}: seed {REPEATED} built and read in {time.time() - t0:.0f}s", flush=True)
    return world


def costing(name: str = "") -> int:
    """Seed 0 before and at build c (ruling 20261225-0330, condition 1); or with `name`, a disaster's switch, at this commit with it off and on (rulings
    20261225-1200, condition 2, and 20261225-1230, condition 3). Red unless all the checks hold. No gate is judged and nothing is uploaded."""
    import harness
    from probes import case_pack_moves, costing_moves, inversion_moves
    rules = {"": costing_moves, "seed_price_inversion.INVERSION_ON": inversion_moves, "seed_case_pack.CASE_PACK_ON": case_pack_moves}
    if name not in rules:
        raise RuntimeError("no rule is written for that switch")
    reads = rules[name]
    _refuse_with_a_plant([reads.__name__.split(".")[-1]], name)
    vals = harness.harness_values()
    PRIVATE.mkdir(parents=True, exist_ok=True)
    here = seed_runs._git("rev-parse", "HEAD").strip() if name else ""
    sides = [(here, ""), (here, name)] if name else [(costing_moves.BEFORE, ""), (costing_moves.AFTER, "")]
    os.environ["DATABASE_URL"] = harness.dsn(vals)      # seed_config reads it when a rule or a gate imports it
    sys.path.insert(0, str(ROOT / "generation"))
    was, now = (_built_at(commit, vals, reads, on) for commit, on in sides)
    found = public_figures(reads.figures(was, now), "costing")
    refuse_a_leak(json.dumps(found), _truth_read(REPEATED))
    failed = [check for check in reads.CHECKS if not found[check]]
    for what, n in found.items():
        print(f"  {('FAIL' if what in failed else 'pass') if what in reads.CHECKS else n}: {what}")
    print(f"VERDICT: {'FAIL' if failed else 'PASS'}")
    return 1 if failed else 0


def _bias_child(seed: int, out: Path) -> int:
    """One world's redraws (tests/week_bias.py, tests/door_bias.py), read as the role that cannot read truth."""
    _build_scan_world()      # puts generation/ on the path
    import door_bias
    import realism_bundle
    import seed_config
    import week_bias
    F = lambda n: realism_bundle.load().constant("group10_floors", n)  # noqa: E731
    week, door = F("SIGMA_WEEK"), F("SIGMA_DOOR")
    outage = F("A714_NOT_ON_SHELF")[0] * F("supplier_share")(0)   # y1's supplier-caused weeks off shelf
    out.write_text(json.dumps({"centre": week, "readings": week_bias.readings(seed, week), "door_centre": door,
                               "door": door_bias.readings(seed, door, week, outage),
                               "acv_sd": seed_config.STORE_ACV_LOG_SD}), encoding="utf-8")
    return 0


def _plant_child(seed: int, out: Path, rates: str | None) -> int:
    """One calibration world of the plant's rate. Without `rates` it is built and its design kept on the runner; with them,
    the design is redrawn at them and no database is touched."""
    import plant_rate
    plant_rate.refuse_seed(seed)
    kept, known = PRIVATE / f"plant-{seed}.json", PRIVATE / f"plant-known-{seed}.json"
    if rates is None:
        _build_scan_world(("seed_shared", "seed_scan_data", "seed_dtc"), keys=False)
        with seed_runs._reader_conn() as conn:       # a role that cannot read truth
            kept.write_text(json.dumps(plant_rate.design(conn)), encoding="utf-8")
        known.unlink(missing_ok=True)
        out.write_text("{}", encoding="utf-8")
        return 0
    world = plant_rate.World(json.loads(kept.read_text(encoding="utf-8")),
                             json.loads(known.read_text(encoding="utf-8")) if known.exists() else None)
    out.write_text(json.dumps(plant_rate.world_mean(world, [float(r) for r in rates.split(",")], seed)), encoding="utf-8")
    known.write_text(json.dumps(world.known), encoding="utf-8")
    return 0


def _truth_child(seed: int, out: Path, store_path: Path) -> int:
    """One seed's world, built as far as the truth-side gates read it, and their statistics, on this process's database."""
    import truth_store
    _build_scan_world(TRUTH_STEPS, keys=False)
    world = seed_runs._hash_world()
    store = truth_store.TruthStore(store_path, seed_runs._validator_conn)
    for g in seed_runs._platform_gates():
        if g.truth_side and not g.waiting:
            store.write(g.name, seed, g.check(seed).statistic)
    out.write_text(json.dumps({t: world[t] for t in TRUTH_WORLD}), encoding="utf-8")
    return 0


def built_seeds(done: dict[int, dict]) -> list[int]:
    """The seeds a cross-seed gate counts: those with gate outcomes, as in a run on one machine. A refused build has
    none."""
    return sorted(s for s, e in done.items() if "outcomes" in e)


def _each_world(seeds: list[int], child, say: str = "scan world read", workers: int = TRUTH_WORKERS, root: Path = ROOT,
                script: Path | None = None) -> dict[int, dict] | None:
    """Every seed's scan world built by `child(lane)`'s command on one of this runner's databases, `workers` at
    once (a full build runs dbt in this one tree, so one): {seed: what it wrote}, or None once one fails. `say`: what a finished seed's line calls it, "" for no line.
    `root`: the checkout whose code builds it. `script`: whose command it is, when not this file's."""
    import harness
    vals = harness.harness_values()
    PRIVATE.mkdir(parents=True, exist_ok=True)
    ports = [seed_runs.lane_port(i, vals) for i in range(workers)]
    free, failed, worlds = list(range(workers)), [], {}

    def one(seed: int) -> None:
        if failed:
            return
        i = free.pop()      # as many threads as databases, so one is always free
        out, log = PRIVATE / f"world-{seed}.json", PRIVATE / f"truth-{seed}.log"
        t0 = time.time()
        with log.open("w", encoding="utf-8") as f:
            r = subprocess.run([sys.executable, str(script or root / "tests" / "ci_seeds.py"), *child(i), "--seed", str(seed), "--out", str(out)], cwd=root, stdout=f, stderr=subprocess.STDOUT,
                               env={**os.environ, **harness.child_env({**vals, "HARNESS_PG_PORT": ports[i]}, seed)})
        free.append(i)
        if r.returncode != 0:
            failed.append(seed)
            where = " > ".join(where_it_failed(log.read_text(encoding="utf-8", errors="replace")))
            print(f"seed {seed} failed: {where} (messages stay on the runner)", flush=True)
            return
        worlds[seed] = json.loads(out.read_text(encoding="utf-8"))
        if say:
            print(f"seed {seed}: {say} in {time.time() - t0:.0f}s", flush=True)
        for word in sorted(set(log.read_text(encoding="utf-8", errors="replace").splitlines()) & set(harness.CALENDAR_WORDS)):
            print(f"seed {seed}: {word}", flush=True)

    with ThreadPoolExecutor(workers) as pool:
        list(pool.map(one, seeds))
    return None if failed else worlds


def bias() -> int:
    """Prints the calibrations. No gate is judged and nothing is uploaded."""
    import door_bias
    import week_bias
    worlds = _each_world(list(range(seed_runs.TIERS["close"])), lambda i: ["bias-child"])
    if worlds is None:
        return 1
    got = [tuple(r) for w in worlds.values() for r in w["readings"]]
    one = next(iter(worlds.values()))
    family = sum(g.centre is not None for g in seed_runs._platform_gates())   # the widest band any family gives
    print(json.dumps({"week": week_bias.summary(got, one["centre"]),
                      "door": door_bias.summary([w["door"] for w in worlds.values()], one["door_centre"], one["acv_sd"], family)},
                     indent=1))
    return 0


def plant(spec_commit: str) -> int:
    """Solves the plant's stockout rate and prints it. No gate is judged, nothing is uploaded, no close seed is read."""
    import plant_rate
    seeds = list(plant_rate.CALIBRATION_SEEDS)
    try:
        bundle = plant_rate.refuse_start(spec_commit)
        if _each_world(seeds, lambda i: ["plant-child"], "calibration world read") is None:
            return 1

        def read(rates: list[float]) -> list[dict]:
            got = _each_world(seeds, lambda i: ["plant-child", "--rates", ",".join(map(repr, rates))], "")
            if got is None:
                raise plant_rate.CalibrationError("a world could not be redrawn")
            return [got[s] for s in seeds]
        solved = plant_rate.solve(plant_rate.target_fill(), read, lambda line: print(line, flush=True))
    except plant_rate.CalibrationError as e:      # its message holds public figures only
        print(f"not calibrated: {e}", flush=True)
        return 1
    got = plant_rate.registration(solved, bundle, seed_runs._commit())
    print(json.dumps(got, indent=1))
    print(f"STOCKOUT_RATE = {tuple(round(r / 100, 6) for r in got['rate'])}")
    print(f"STOCKOUT_RATE_FROM = {got!r}")
    return 0


def truth(tier: str, folder: Path) -> int:
    import truth_store
    seeds = built_seeds(read_lanes(tier, folder)[0])
    PRIVATE.mkdir(parents=True, exist_ok=True)
    PUBLIC.mkdir(parents=True, exist_ok=True)
    store = truth_store.TruthStore(PRIVATE / "truth.jsonl", seed_runs._validator_conn)
    worlds = _each_world(seeds, lambda i: ["truth-child", "--store", str(store.path.with_name(f"truth.lane{i + 1}.jsonl"))])
    if worlds is None:
        return 1
    gates = seed_runs._platform_gates()
    verdicts = {g.name: seed_runs.judge(g, [{"seed": s} for s in seeds], store, k=seed_runs.family_size(gates, g))
                for g in gates if g.truth_side and not g.waiting}
    sent = json.dumps(truth_file(verdicts, worlds))
    refuse_a_leak("".join(p.read_text(encoding="utf-8") for p in sorted(folder.rglob("lane-*.jsonl"))),
                  [(g, list(store.read(g.name).values())) for g in gates if g.truth_side and not g.waiting], sent)
    (PUBLIC / "truth.json").write_text(sent, encoding="utf-8")
    return 0


def read_lanes(tier: str, folder: Path) -> tuple[dict[int, dict], dict]:
    """(entries by seed, the repeat) from the lanes' files; refused unless each seed is there once, and the repeat."""
    done, repeat = {}, None
    for path in sorted(folder.rglob("lane-*.jsonl")):
        for line in path.read_text(encoding="utf-8").splitlines():
            e = json.loads(line)
            if "repeat_of" in e:
                repeat = e
            elif e["seed"] in done:
                raise RuntimeError(f"seed {e['seed']} is there twice")
            else:
                if planted_on():        # record.json and the verdict are made from these
                    e.pop("failures", None)
                done[e["seed"]] = e
    missing = sorted(set(range(seed_runs.TIERS[tier])) - set(done))
    if missing or repeat is None:
        raise RuntimeError(f"unfinished run: seeds {missing} missing, repeat {repeat is not None}")
    return done, repeat


def gather(tier: str, folder: Path) -> tuple[dict[int, dict], dict, dict]:
    """The lanes' entries and the truth job's verdicts, refused unless it read the same worlds, and no others."""
    done, repeat = read_lanes(tier, folder)
    side = json.loads(next(folder.rglob("truth.json")).read_text(encoding="utf-8"))
    if sorted(map(int, side["worlds"])) != built_seeds(done):
        raise RuntimeError("the truth job counted other seeds than the lanes built")
    for s, e in done.items():
        if "outcomes" in e and side["worlds"].get(str(s)) != {t: e["world"][t] for t in TRUTH_WORLD}:
            raise RuntimeError(f"seed {s}: the truth job read another world than the lane built")
    return done, repeat, side["passed"]


def judge(tier: str, folder: Path) -> int:
    done, repeat, truth_passed = gather(tier, folder)
    refuse_stale(tier, done[0]["world"])
    gates, seeds = seed_runs._platform_gates(), sorted(done)
    rec = seed_runs.RunRecord(commit=seed_runs._commit(), inputs=seed_runs.inputs_key(), seeds=seeds,
                              outcomes={g.name: [] for g in gates}, mode=f"GitHub Actions, {tier}: {len(seeds)} seeds", measurement=tier == "measure")
    rec = seed_runs._judged(rec, [done[s] for s in seeds], repeat, gates, None, truth_verdicts=truth_passed)
    if rec.measurement:
        for v in rec.verdicts.values():
            if "waiting" in v:
                v["waiting"] = f"not judged in this run, {v['waiting']}"
    code = seed_runs._report(seed_runs._finish(rec))
    PUBLIC.mkdir(parents=True, exist_ok=True)
    newest = max(seed_runs.OUT_DIR.glob("*.json"))
    (PUBLIC / "record.json").write_bytes(newest.read_bytes())
    print(MEASURED if rec.measurement else f"VERDICT: {'PASS' if code == 0 else 'FAIL'}")
    return code


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="do", required=True)
    sub.add_parser("whole").add_argument("--tier", choices=("timing", "measure", "close"), required=True)
    for name in ("calibrated", "plan", "truth", "judge"):
        sub.add_parser(name).add_argument("--tier", choices=sorted(seed_runs.TIERS), required=True)
    for name in ("truth", "judge"):
        sub.choices[name].add_argument("--folder", type=Path, required=True)
    q = sub.add_parser("lane")
    q.add_argument("--number", type=int, required=True)
    q.add_argument("--seeds", required=True)
    q.add_argument("--repeat", choices=("true", "false"), required=True)
    sub.add_parser("seed0").add_argument("--probes", default="")
    sub.add_parser("worlds").add_argument("--seeds", required=True)
    q = sub.add_parser("probe")
    q.add_argument("--seeds", required=True)
    q.add_argument("--names", required=True)
    q = sub.add_parser("compare")
    q.add_argument("--before", required=True)
    q.add_argument("--seeds", required=True)
    q.add_argument("--name", required=True)
    sub.add_parser("switch").add_argument("--name", required=True)
    sub.add_parser("bias")
    sub.add_parser("pool")
    sub.add_parser("costing").add_argument("--switch", default="")
    sub.add_parser("plant").add_argument("--spec-commit", required=True)
    for name in ("truth-child", "bias-child", "plant-child", "probe-child"):
        q = sub.add_parser(name)
        q.add_argument("--seed", type=int, required=True)
        q.add_argument("--out", type=Path, required=True)
    sub.choices["truth-child"].add_argument("--store", type=Path, required=True)
    sub.choices["plant-child"].add_argument("--rates")
    sub.choices["probe-child"].add_argument("--names", required=True)
    a = p.parse_args(argv)
    if a.do == "calibrated":
        refuse_waiting(a.tier)
        refuse_measured(a.tier)
        refuse_stale(a.tier, json.loads(seed_runs.U2_BASELINE.read_text(encoding="utf-8"))["tables"])
        return 0
    if a.do in ("plan", "lane", "truth", "judge"):
        try:
            refuse_lanes()
        except NotPublic as e:
            print(f"refused: {e}", file=sys.stderr)
            return 1
    if a.do == "whole":
        import one_job
        return one_job.whole(a.tier, PRIVATE)
    if a.do == "plan":
        print(json.dumps(plan(a.tier)))
        return 0
    if a.do == "probe-child":
        return _probe_child(a.seed, a.out, a.names.split())
    if a.do == "truth-child":
        return _truth_child(a.seed, a.out, a.store)
    if a.do == "bias-child":
        return _bias_child(a.seed, a.out)
    if a.do == "plant-child":
        return _plant_child(a.seed, a.out, a.rates)
    try:
        if a.do == "seed0":
            return seed0(a.probes.split())
        if a.do == "worlds":
            return worlds([int(s) for s in a.seeds.split()])
        if a.do == "probe":
            return probe([int(s) for s in a.seeds.split()], a.names.split())
        if a.do == "judge":
            return judge(a.tier, a.folder)
        if a.do == "bias":
            return bias()
        if a.do == "pool":
            return pool()
        if a.do == "compare":
            return compare(a.before, [int(s) for s in a.seeds.split()], a.name)
        if a.do == "switch":
            return switch(a.name)
        if a.do == "costing":
            return costing(a.switch)
        if a.do == "plant":
            return plant(a.spec_commit)
        return truth(a.tier, a.folder) if a.do == "truth" else lane(a.number, [int(s) for s in a.seeds.split()], a.repeat == "true")
    except NotPublic as e:
        print(f"stopped, nothing more written: {e}", flush=True)   # names the field, never the value
    except Exception:  # noqa: BLE001 - this process's own log is public too
        print("failed: " + " > ".join(where_it_failed(traceback.format_exc())), flush=True)
    return 1


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    pc_guard.require("a world build")
    sys.exit(main(sys.argv[1:]))
