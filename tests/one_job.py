"""The 30 worlds in one job, for a build with a disaster on (rulings 20261226-1700 and 20261226-1800). PYTEST_DONT_REWRITE

    python tests/ci_seeds.py whole --tier measure|close|timing      on a GitHub runner; seed-runs.yml's `whole` job

The lanes of seed-runs.yml send every world's own figures to files anyone can read. U10's worlds without the disaster are public too, so with a disaster
on those figures would give its size away. Here the worlds are built side by side on one runner, nothing is uploaded, and the log gets what `check` allows:

- a world: whether it was built, its hard gates and acceptance tests that are not as expected, by name, and one hash of all its tables together;
- across the worlds: each gate's name and a word, and the means of MEANS, with how many worlds they cover and how many have the disaster.

All else is refused in `check`, whoever put it there. What a seeder or a test prints goes to a file on the runner. `timing` runs the same thing and sends
its length alone."""
from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import time
import traceback
from pathlib import Path

import seed_runs

WORKERS = 3
#: The means that may leave with a disaster on (ruling 20261226-1700): 2023 and 2025, never 2024. A new one needs a ruling.
MEANS = frozenset({f"{k}[y{y}]" for k in ("a511_internal_fill", "a518_scored_in_full_owed_u11", "a512_short_ship_owed_u11", "a512_cinderhaven_reduction_owed_u11",
                                          "a521_stockout", "a101_wholesale_invoiced") for y in (1, 3)} | {"order_season_slope[all]"})
GATE_WORDS = ("pass", "fail", "red as listed", "red, but not as listed", "listed red, and it passes", "not judged in this run")
TEST_WORDS = ("failed", "skipped", "not run")
VERDICTS = ("PASS", "FAIL", "A MEASUREMENT, NOT A CLOSE RUN")
WORLD_FIELDS = {"built", "gates failed", "tests not as expected", "hash"}
RUN_FIELDS = {"commit", "worlds", "with disaster 1", "gates", "means", "tests", "judged", "verdict", "waits on the owner"}


class NotAllowed(RuntimeError):
    """Something off the list. Says which kind, never what it held."""


def gate_word(v: dict) -> str:
    if "waiting" in v:
        return GATE_WORDS[5]
    if "red_until" in v:
        return GATE_WORDS[2] if v["passed"] else GATE_WORDS[3] if v["gate_failed"] else GATE_WORDS[4]
    return GATE_WORDS[0] if v["passed"] else GATE_WORDS[1]


def one_hash(world: dict) -> str:
    """One for the whole world: a line a table, set beside a world without the disaster, says which tables it moved and by how many rows."""
    return hashlib.sha256(json.dumps(world, sort_keys=True).encode()).hexdigest()


def gather(rec: seed_runs.RunRecord, gates: list) -> dict:
    """The run in the words the list allows. `check` holds it to them."""
    import harness
    hard = [g.name for g in gates if g.kind == "hard" and not g.waiting and not g.truth_side]
    worlds, wrong = {}, rec.verdicts["acceptance"]["wrong"]
    for s in rec.seeds:
        tests = {t: o for t, at in wrong.items() for o, seeds in at.items() if s in seeds}
        worlds[str(s)] = {"built": s in rec.worlds, "gates failed": [g for g in hard if any(o["seed"] == s and not o["passed"] for o in rec.outcomes[g])],
                          "tests not as expected": tests, "hash": one_hash(rec.worlds[s]) if s in rec.worlds else None}
    return {"commit": rec.commit, "worlds": worlds, "with disaster 1": sum(bool(at["disaster 1"]) and not at["why"] for at in rec.legs.values()),
            "gates": {n: gate_word(v) for n, v in rec.verdicts.items()},
            "means": {n: round(v["mean"], 4) for n, v in rec.verdicts.items() if n in MEANS and "mean" in v},
            "tests": rec.verdicts["acceptance"]["tests"], "judged": len(rec.worlds), "waits on the owner": bool(rec.came_back or harness.CALENDAR_WORDS[1] in rec.calendar.values()),
            "verdict": VERDICTS[2] if rec.measurement else VERDICTS[0] if rec.passed else VERDICTS[1]}


def check(sent: dict, gates: list, tests: set[str]) -> dict:
    """`sent`, or NotAllowed. Every field, name and value is looked for on a list, so a new one is refused until it is put there.
    `tests`: the acceptance tests' names."""
    def need(ok, what: str):
        if not ok:
            raise NotAllowed(what)

    def count(v):
        return isinstance(v, int) and not isinstance(v, bool)
    names = {g.name for g in gates} | {"u2_run_seed", "acceptance"}
    need(set(sent) == RUN_FIELDS, "a field of the run")
    need(re.fullmatch(r"[0-9a-f]{40}|c", sent["commit"]), "the commit")
    need(all(count(sent[k]) for k in ("with disaster 1", "tests", "judged")) and isinstance(sent["waits on the owner"], bool), "a count of worlds or tests")
    need(sent["verdict"] in VERDICTS, "the verdict")
    need(set(sent["gates"]) <= names and set(sent["gates"].values()) <= set(GATE_WORDS), "a gate's name or word")
    need(set(sent["means"]) <= MEANS, "a mean that is not on the list")
    need(all(isinstance(v, float) for v in sent["means"].values()), "a mean that is no number")
    for s, w in sent["worlds"].items():
        need(re.fullmatch(r"\d+", s) and set(w) == WORLD_FIELDS, "a field of a world")
        need(isinstance(w["built"], bool) and (w["hash"] is None or re.fullmatch(r"[0-9a-f]{64}", str(w["hash"]))), "a world's hash")
        need(set(w["gates failed"]) <= names, "a world's gate")
        need(set(w["tests not as expected"]) <= tests and set(w["tests not as expected"].values()) <= set(TEST_WORDS), "a world's test")
    return sent


def lines(sent: dict) -> list[str]:
    n, at = sent["judged"], sent["with disaster 1"]
    out = [f"commit {sent['commit']}: {n} worlds, {at} of them with disaster 1; {sent['tests']} acceptance tests"]
    out += [f"  {name}: {word}" for name, word in sent["gates"].items()]
    out += [f"  mean of {n} worlds, {at} with disaster 1: {name} {v:.4f}" for name, v in sorted(sent["means"].items())]
    out += [f"  mean on the list, and not judged here: {name}" for name in sorted(MEANS - set(sent["means"]))]
    out += ["  every other figure: not shown with disaster 1 on"]
    for s, w in sent["worlds"].items():
        out += [f"world {s}: {'built' if w['built'] else 'NOT BUILT'} {w['hash'] or ''}".rstrip()]
        out += [f"  gate failed: {g}" for g in w["gates failed"]] + [f"  {t}: {o}" for t, o in sorted(w["tests not as expected"].items())]
    if sent["waits on the owner"]:
        out += ["A REHEARSAL: a world here waits on the owner"]
    return [*out, sent["verdict"]]


def _run(tier: str, private: Path) -> seed_runs.RunRecord:
    import harness
    import truth_store
    seed_runs.OUT_DIR = private
    os.environ.update({"CINDERHAVEN_WORLD_CACHE_OFF": "1", seed_runs.ON_GITHUB: "1", seed_runs.ONE_JOB: "1"})
    vals, commit = harness.harness_values(), seed_runs._commit()
    ports = [seed_runs.lane_port(i, vals) for i in range(WORKERS)]
    seed_runs._check_lane_databases(ports)
    store = truth_store.TruthStore(private / "truth.jsonl", seed_runs._validator_conn)
    lanes = [seed_runs.database_lane(i, seed_runs.lane_tree(i, commit), port, store.path) for i, port in enumerate(ports)]
    rec = seed_runs.run_lanes(list(range(seed_runs.TIERS["measure"])), lanes, seed_runs._platform_gates(), private / "progress.jsonl", store)
    rec.measurement = tier != "close"
    return seed_runs._finish(rec)


def whole(tier: str, private: Path, run=_run, say=print) -> int:
    """Everything printed while the worlds are built stays in `private`; `say` gets the lines `check` let by, or how long a timing run took."""
    import ci_seeds
    private.mkdir(parents=True, exist_ok=True)
    t0, sent, failed = time.time(), None, None
    with (private / "one_job.log").open("w", encoding="utf-8") as f, contextlib.redirect_stdout(f), contextlib.redirect_stderr(f):
        try:
            rec = run(tier, private)
            if tier != "timing":
                import truth_store
                ci_seeds.refuse_stale("measure", rec.worlds[0])
                gates = seed_runs._platform_gates()
                sent = check(gather(rec, gates), gates, {t for o in rec.acceptance.values() for t in o if t.startswith("tests/acceptance/")})
                store = truth_store.TruthStore(private / "truth.jsonl", seed_runs._validator_conn)
                ci_seeds.refuse_a_leak("", [(g, list(store.read(g.name).values())) for g in gates if g.truth_side and not g.waiting], "\n".join(lines(sent)))
        except (NotAllowed, ci_seeds.NotPublic) as e:
            failed = f"stopped, nothing sent: {e}"           # names the kind, never the value
        except Exception:  # noqa: BLE001 - reduced to where, the message withheld
            traceback.print_exc()
            at = [ci_seeds.where_it_failed(p.read_text(encoding="utf-8", errors="replace")) for p in sorted(private.glob("lane*.log"))]
            failed = "failed: " + " > ".join(ci_seeds.where_it_failed(traceback.format_exc())) + "".join(f"\n  a lane: {' > '.join(w)}" for w in at)
    if failed:
        say(failed)
        return 1
    if tier == "timing":
        say(f"built and judged in {(time.time() - t0) / 60:.0f} minutes; nothing of it is sent, and it judges nothing")
        return 0
    for line in lines(sent):
        say(line)
    return 0 if sent["verdict"] == VERDICTS[0] else 1
