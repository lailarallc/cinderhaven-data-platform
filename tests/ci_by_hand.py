"""Jobs started by hand on GitHub (.github/workflows/by-hand.yml; owner, 2026-12-24: nothing heavy runs on the owner's PC).

    gh workflow run by-hand.yml --ref <branch> -f jobs="fast; database; docs/sizing/NAME.py ARGS; tests/NAME.py ARGS"

    fast       the fast tier, in FAST_PARTS jobs
    database   seed 0 built, then every database test that is no acceptance test (those run in seed-runs.yml's seed0)
    classify   seed 0 built, then tests/classify_seed_dependence.py. Sends the list it writes, tests/acceptance/seed_independent.json: names and two counts of tests
    rehearse   docs/sizing/check_first.py on two worlds nobody closes on. Says pass, or where it failed, and nothing it read
    errors-on-service   tests/errors_on_service.py: world 0 without U11's errors and with them. One word for each kind of line the survivability check reads
    a script   one offline script: a sizing, or one that writes a fixture. It has no database. `seed=5000 docs/sizing/NAME.py`
               runs it on that run seed: a script that prices made-up orders draws setup errors too, and at run seed 0 those are
               the published world's

Each is its own job, side by side. World builds are seed-runs.yml's.

The repository is public, so its logs and files are too. No drawn value leaves a runner:
1. Everything a job starts writes to output/runner_only, never to the log.
2. A test run says how many ended how, and for a failure its name, file, line and exception type (tests/where_only.py).
3. What a script printed is sent only if no answer-key function ran in it, or in any process it started, at a run seed
   whose world is built (tests/answer_key.py). Else the log names the function, and nothing the script printed or wrote
   is sent, whether it ended well or not.
4. The workflow uploads output/public/by_hand alone.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PUBLIC = ROOT / "output" / "public" / "by_hand"
PRIVATE = ROOT / "output" / "runner_only"
FAST = "not db and not windows and not pages"
FAST_PARTS = 4
SCRIPT = re.compile(r"(?:seed=(\d+) )?((?:docs/sizing|tests)/\w+\.py)((?: [\w./:=,+-]+)*)")
FIXTURES = "tests/fixtures"
KEPT = "output/by_hand"         # where a script puts files it wants sent; the folder it is told to write to


def plan(jobs: str) -> dict:
    """The workflow's matrix. A job that is none of these kinds is refused."""
    out = []
    for job in filter(None, (" ".join(j.split()) for j in re.split(r"[;\n]", jobs))):
        if job == "fast":
            out += [{"job": f"fast {i + 1}", "database": "false"} for i in range(FAST_PARTS)]
        elif job in ("database", "classify", "rehearse", "errors-on-service"):
            out.append({"job": job, "database": "true"})
        elif (m := SCRIPT.fullmatch(job)) and ".." not in job and (ROOT / m[2]).is_file():
            out.append({"job": job, "database": "false"})
        else:
            raise SystemExit(f"no such job: {job!r}")
    if not out:
        raise SystemExit("no job named")
    return {"include": [{**j, "number": i + 1} for i, j in enumerate(out)]}


def _run(cmd: list[str], log: Path, env: dict | None = None) -> int:
    PRIVATE.mkdir(parents=True, exist_ok=True)
    with log.open("w", encoding="utf-8") as f:
        return subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, env={**os.environ, **(env or {})}).returncode


def tests(marks: str, what: list[str]) -> int:
    """A pytest run whose text stays on the runner."""
    where = PRIVATE / "where.json"
    where.unlink(missing_ok=True)
    code = _run([sys.executable, "-m", "pytest", "-q", "-p", "where_only", "-p", "no:cacheprovider", "-m", marks, *what],
                PRIVATE / "pytest.log", {"CINDERHAVEN_WHERE": str(where), "PYTHONIOENCODING": "utf-8"})
    if not where.exists():
        print(f"pytest did not finish (exit {code})", flush=True)
        return 1
    got = json.loads(where.read_text(encoding="utf-8"))
    for f in got["failed"]:
        print(f"{f['test']} ({f['when']}): {' > '.join([*f['at'], f['kind']])}" + (f": {f['said']}" if f["said"] else ""))
    print(f"exit {code}: " + (", ".join(f"{n} {w}" for w, n in sorted(got["ended"].items())) or "no test ran"), flush=True)
    return 1 if code or not got["ended"].get("passed") else 0


def fast(part: int | None) -> int:
    """One part of FAST_PARTS, or the whole tier (ci.yml)."""
    files = sorted(p.relative_to(ROOT).as_posix() for p in (ROOT / "tests").rglob("test_*.py"))
    return tests(FAST, files if part is None else files[part - 1::FAST_PARTS])


def _seed_0_is_built() -> bool:
    code = _run([sys.executable, "tests/harness.py", "rebuild"], PRIVATE / "rebuild.log")
    if code:
        import ci_seeds
        where = ci_seeds.where_it_failed((PRIVATE / "rebuild.log").read_text(encoding="utf-8", errors="replace"))
        print(f"seed 0 was not built: {' > '.join(where)} (messages stay on the runner)", flush=True)
    return not code


def database() -> int:
    return tests("db and not acceptance and not pages", ["tests"]) if _seed_0_is_built() else 1


def classify() -> int:
    """Which acceptance tests read no world, worked out again. The list alone is sent, to be committed as it is."""
    if not _seed_0_is_built():
        return 1
    code = _run([sys.executable, "tests/classify_seed_dependence.py"], PRIVATE / "classify.log")
    print(f"classify: exit {code}", flush=True)
    if not code:
        PUBLIC.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / "tests" / "acceptance" / "seed_independent.json", PUBLIC)
    return 1 if code else 0


def rehearse() -> int:
    """The check-first test's machinery, proved before its one run. Its figures are truth's, so its own words stay on the runner."""
    log = PRIVATE / "rehearse.log"
    code = _run([sys.executable, "docs/sizing/check_first.py", "rehearse"], log)
    said = log.read_text(encoding="utf-8", errors="replace")
    where = re.findall(r"(?m)^seed \d+ failed: [\w.:<> ,-]+(?= \(messages)", said)       # ci_seeds.where_it_failed's words, no message
    if code and not where:
        import ci_seeds
        where = [" > ".join(ci_seeds.where_it_failed(said))]
    print(f"rehearse: {'fail: ' + '; '.join(where) if code else 'pass'}", flush=True)
    return 1 if code else 0


def errors_on_service() -> int:
    """Its words alone, one for each kind of line, and only if every one is there."""
    import errors_on_service as service
    log = PRIVATE / "errors_on_service.log"
    code = _run([sys.executable, "tests/errors_on_service.py"], log, {"PYTHONIOENCODING": "utf-8"})
    said = log.read_text(encoding="utf-8", errors="replace")
    allowed = {f"{kind}: {word}" for kind in service.KINDS for word in ("same" + service.BY_CONSTRUCTION * (kind == service.SUPPLIERS), "not the same")}
    found = [line for line in said.splitlines() if line in allowed]
    if code or len(found) != len(service.KINDS):
        import ci_seeds
        print(f"errors-on-service: did not finish: {' > '.join(ci_seeds.where_it_failed(said))} (messages stay on the runner)", flush=True)
        return 1
    print("world 0 only, both disasters off, the hold in both, every row left on its own line:", found[0], sep="\n", flush=True)
    return 0


def _written() -> list[Path]:
    """The fixtures the script wrote, and its files in KEPT."""
    r = subprocess.run(["git", "status", "--porcelain", "-uall", "--", FIXTURES], cwd=ROOT, capture_output=True, text=True, check=True)
    fixtures = [ROOT / line[3:].strip('"') for line in r.stdout.splitlines()]
    return [p for p in [*fixtures, *(ROOT / KEPT).rglob("*")] if p.is_file()]


def script(job: str) -> int:
    """One offline script, watched. Its text and the fixtures it wrote are sent only if it drew no answer key."""
    drew, log, t0 = PRIVATE / "answer_key.log", PRIVATE / "script.log", time.time()
    drew.unlink(missing_ok=True)
    at_start = os.pathsep.join([str(ROOT / "tests" / "at_start"), str(ROOT / "tests")])
    seed, name, args = SCRIPT.fullmatch(job).groups()
    code = _run([sys.executable, name, *args.split()], log,
                {**({"CINDERHAVEN_RUN_SEED": seed} if seed else {}), "PYTHONPATH": at_start, "CINDERHAVEN_ANSWER_KEY_LOG": str(drew), "PYTHONIOENCODING": "utf-8"})
    seen = drew.read_text(encoding="utf-8").split("\n") if drew.exists() else []
    drawn = sorted({line[5:] for line in seen if line.startswith("drew ")})
    print(f"{job}: exit {code}, {time.time() - t0:.0f} s", flush=True)
    if "armed" not in seen or drawn:
        print(f"nothing it printed or wrote is sent: {', '.join(drawn) or 'the answer-key watch never started'}", flush=True)
        return 1
    said = log.read_text(encoding="utf-8", errors="replace")
    PUBLIC.mkdir(parents=True, exist_ok=True)
    (PUBLIC / "printed.txt").write_text(f"$ {job}\n{said}", encoding="utf-8")
    for path in _written():
        shutil.copy(path, PUBLIC / path.name)
    print(said, flush=True)
    return 1 if code else 0


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="do", required=True)
    for name, arg in (("plan", "--jobs"), ("run", "--job")):
        sub.add_parser(name).add_argument(arg, required=True)
    a = p.parse_args(argv)
    if a.do == "plan":
        print(json.dumps(plan(a.jobs)))
        return 0
    if a.job.split()[0] == "fast":
        return fast(int(a.job.split()[1]) if " " in a.job else None)
    return {"database": database, "classify": classify, "rehearse": rehearse, "errors-on-service": errors_on_service}.get(a.job, lambda: script(a.job))()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
