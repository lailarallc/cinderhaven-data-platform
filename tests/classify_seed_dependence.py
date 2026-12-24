"""Which acceptance tests read the world, proven by running them both ways once (owner, 2026-12-17).

At the world the harness database holds (build run seed 0 first), every acceptance test except the live-page ones
runs twice: once against the database, once with no database to reach (a port nothing listens on). A test is
seed-independent when it passes both times and its module never reads the run seed: a test that reads the world
cannot pass where there is none. Every other test stays seed-dependent, expected-red ones included (a test that fails
both ways may still read the world). Writes tests/acceptance/seed_independent.json; tests/seed_runs.py then runs
those tests at seed 0 only, and there with no database, so one that starts reading the world fails.

    python tests/classify_seed_dependence.py
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
OUT = ROOT / "tests" / "acceptance" / "seed_independent.json"
#: A module that reads the run seed can vary by seed without a database.
READS_SEED = re.compile(r"CINDERHAVEN_RUN_SEED|run_seed|init_rng")
MARKS = "acceptance and not pages"


def classify(with_db: dict[str, str], without_db: dict[str, str], module_reads_seed) -> list[str]:
    """The tests that passed with the database and without it, in modules that never read the run seed."""
    return sorted(t for t, o in with_db.items()
                  if o == "passed" and without_db.get(t) == "passed" and not module_reads_seed(t.split("::")[0]))


def main() -> int:
    import harness
    import seed_runs
    vals = harness.harness_values()
    harness.guard(vals)
    both = seed_runs._pytest_outcomes(0, MARKS, vals)
    alone = seed_runs._pytest_outcomes(0, MARKS, {**vals, "HARNESS_PG_PORT": seed_runs.NO_WORLD_PORT})
    reads = lambda mod: bool(READS_SEED.search((ROOT / mod).read_text(encoding="utf-8")))  # noqa: E731
    tests = classify(both, alone, reads)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    OUT.write_text(json.dumps({"commit": commit, "with_db": len(both), "passed_both_ways": len(tests),
                               "tests": tests}, indent=1) + "\n", encoding="utf-8")
    print(f"{len(tests)} of {len(both)} acceptance tests read no world -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    pc_guard.require("the database tests")
    sys.exit(main())
