"""Run named test files on a finished run's cached worlds, one restore a seed: after a fix to tests alone, rerun only what
the fix can affect (owner, 2026-12-17). `seed_runs.py --judge RUN --retested OUT` then judges the run again with these
outcomes in place of the tests they replace. A cross-seed gate added since the run is measured here too.

    python tests/retest.py --run output/seed_runs/progress-<inputs>-30seeds.jsonl --files tests/acceptance/test_x.py
        --reads tests/x.py --replaces <old test id> --expected-red proposed.json --lanes 2

Nothing is built: a world the cache does not hold stops the run, and every restore is proven by its own table hashes.
Resumable: a seed already in the output is skipped. `--expected-red` is the list the tests are judged under; the judge
refuses unless the committed list then says the same of these tests.
"""
from __future__ import annotations

import argparse
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
import seed_runs  # noqa: E402


def one_seed(seed: int, files: list[str], red: Path, added: list[str]) -> dict:
    """In a lane's child process, on HARNESS_PG_PORT's database."""
    import harness
    import psycopg2
    vals = harness.harness_values()
    harness.guard(vals)
    cache = seed_runs._world_cache()
    if cache is None or not cache.has(seed):
        raise RuntimeError(f"seed {seed}: no cached world under today's key; run the seeds again")
    harness.apply_roles(vals)
    world = cache.restore(seed, seed_runs._hash_world)["world"]
    outcomes = seed_runs._pytest_outcomes(seed, "acceptance and not pages", vals, what=(*files, "--expected-red", str(red)))
    with psycopg2.connect(harness.dsn(vals), connect_timeout=5) as conn, conn.cursor() as cur:
        found = seed_runs.trade_terms(cur)
    gates = {g.name: g for g in seed_runs._platform_gates()}
    if any(gates[n].reads_truth for n in added):
        raise ValueError("a gate that reads truth needs a run, not a retest")
    measured = {n: gates[n].check(seed) for n in added}
    return {"seed": seed, "world": world, "acceptance": outcomes,
            "outcomes": {n: {"seed": seed, "passed": bool(o.passed), "statistic": o.statistic} for n, o in measured.items()},
            "measures": {"trade_share_terms": found}}


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--run", type=Path)
    p.add_argument("--files", nargs="+", required=True)
    p.add_argument("--reads", nargs="*", default=[])
    p.add_argument("--replaces", nargs="*", default=[])
    p.add_argument("--expected-red", type=Path, required=True)
    p.add_argument("--lanes", type=int, default=1)
    p.add_argument("--gates", nargs="*", default=[], help=argparse.SUPPRESS)
    p.add_argument("--one", type=int, help=argparse.SUPPRESS)
    p.add_argument("--out", type=Path, help=argparse.SUPPRESS)
    a = p.parse_args(argv)
    if a.one is not None:
        a.out.write_text(json.dumps(one_seed(a.one, a.files, a.expected_red.resolve(), a.gates)), encoding="utf-8")
        return 0
    if seed_runs._dirty_inputs():
        print(f"refusing: uncommitted changes in {', '.join(seed_runs._dirty_inputs())}", file=sys.stderr)
        return 2
    import harness
    run = json.loads(a.run.read_text(encoding="utf-8").splitlines()[0])
    listed = json.loads(a.expected_red.read_text(encoding="utf-8"))
    header = {"run_inputs": run["inputs"], "run_commit": run["commit"], "commit": seed_runs._commit(), "files": a.files,
              "gates": [g.name for g in seed_runs._platform_gates() if g.name not in run["gates"]], "reads": a.reads, "replaces": a.replaces,
              "listed": {t: e for t, e in listed.items() if t.split("::")[0] in a.files}}
    out = a.run.with_name(a.run.name.replace("progress-", f"retest-{header['commit'][:7]}-"))
    done: set[int] = set()
    if out.exists():
        lines = out.read_text(encoding="utf-8").splitlines()
        if json.loads(lines[0]) != header:
            raise ValueError(f"{out.name} was written for another retest; move it aside")
        done = {json.loads(x)["seed"] for x in lines[1:]}
    else:
        out.write_text(json.dumps(header) + "\n", encoding="utf-8")
    todo: queue.SimpleQueue = queue.SimpleQueue()
    for s in run["seeds"]:
        if s not in done:
            todo.put(s)
    vals = harness.harness_values()
    ports = [seed_runs.lane_port(i, vals) for i in range(a.lanes)]
    seed_runs._check_lane_databases(ports)
    lock, failed = threading.Lock(), []

    def lane(i: int) -> None:
        while not failed:
            try:
                seed = todo.get_nowait()
            except queue.Empty:
                return
            tmp, t0 = out.with_name(f"retest-lane{i + 1}.json"), time.time()
            tmp.unlink(missing_ok=True)
            with out.with_name(f"retest-lane{i + 1}.log").open("a", encoding="utf-8") as log:
                r = subprocess.run([sys.executable, "tests/retest.py", "--one", str(seed), "--out", str(tmp), "--files",
                                    *a.files, "--expected-red", str(a.expected_red.resolve()), "--gates", *header["gates"]],
                                   cwd=ROOT,
                                   env={**os.environ, "HARNESS_PG_PORT": ports[i], "CINDERHAVEN_RUN_SEED": str(seed)}, stdout=log, stderr=subprocess.STDOUT)
            if r.returncode != 0 or not tmp.exists():
                failed.append(seed)
                print(f"seed {seed}: exit {r.returncode}; see {log.name}", flush=True)
                return
            entry = json.loads(tmp.read_text(encoding="utf-8"))
            with lock:
                seed_runs._save(out, entry)
            print(f"seed {seed}: {sorted(entry['acceptance'].values())} in {time.time() - t0:.0f}s", flush=True)

    threads = [threading.Thread(target=lane, args=(i,)) for i in range(a.lanes)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    print(f"{out}: {'stopped at ' + str(failed) if failed else 'every seed retested'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    pc_guard.require("a run over restored worlds")
    sys.exit(main(sys.argv[1:]))
