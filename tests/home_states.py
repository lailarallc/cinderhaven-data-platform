"""The one confirmation run of A8.20's state check (tests/own_site_after.state_problems), on GitHub only.

    python tests/home_states.py --confirm   # the ledger's seeds, once their registration is on main (DECISIONS)

Seed 25 read Kentucky red in run 51442821926. The standing confirmation rule covers per-seed families since 2026-12-23 (owner):
one run on fresh seeds, registered first; a red in any state there is a finding. Each world is the seeder's own stores and
own-site plan, read by the check itself. No database is built, so no truth is written or read. Before any fresh seed is drawn,
seeds 0 and 25 must read here as they did on their built worlds.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT / "generation", ROOT / "tests", ROOT / "scripts"):
    if str(p) not in sys.path:
        sys.path.append(str(p))
CONFIRM = range(3030, 3060)  # contract: not a registry value -- the standing rule's ledger, registered before they are drawn
BUILT = {0: [], 25: ["KY: 783 of 64,574 is 1.21%, want 1.05% within 0.16%"]}  # what run 51442821926 read on the built worlds
FIRST_RUN = {"KY": -0.03, "TX": 0.17, "FL": 0.52}  # the same averages at seeds 0 to 29, in standard errors
FL_ASKS = 0.4  # contract: not a registry value -- owner, 2026-12-23: above it again, a question to the reviewer before the merge
AT_ONCE = 4  # contract: not a registry value -- a standard runner's cores


class Refused(RuntimeError):
    """The run may not start, or its reader does not read what the built worlds did."""


class _Rows:
    """A cursor that keeps what the store steps load."""
    def __init__(self):
        self.rows = {}

    def copy_expert(self, sql, buf):
        self.rows[sql.split()[1]] = [line.split("\t") for line in buf.read().splitlines()]


def doors() -> list[tuple]:
    """own_site_after.DOORS_SQL's rows, from the seeder's two store steps at CINDERHAVEN_RUN_SEED."""
    import seed_shared
    from seed_config import SHARED_STREAMS, init_rng
    cur, first = _Rows(), {}
    stores = seed_shared.seed_stores(cur, init_rng(SHARED_STREAMS["stores"]))
    seed_shared.seed_distribution_log(cur, init_rng(SHARED_STREAMS["distribution_log"]), stores)
    at = {r[0]: (None if r[1] == "\\N" else r[1], r[5]) for r in cur.rows["raw.stores"]}
    for _sku, store, since, _gone in cur.rows["raw.distribution_log"]:
        key, day = at[store], date.fromisoformat(since)
        first[key] = min(first.get(key, day), day)
    return [(r, s, d) for (r, s), d in first.items()]


def reading() -> dict:
    """The check on this process's run seed: what it says, and each state's distance from its due share in standard errors."""
    import own_site_after as after
    import realism_bundle
    import seed_own_site
    from seed_config import ALL_SKUS, LAUNCH_SKUS, SKU_PACKAGING
    bundle, where = realism_bundle.load(), doors()
    reg = after.registry(bundle, ALL_SKUS + LAUNCH_SKUS, SKU_PACKAGING)
    orders = {o["order_id"]: {"email": o["email"], "state": o["state"], "day": o["at"].date(), "subscription": bool(o["subscription"])}
              for o in seed_own_site.plan(bundle, where)["orders"]}
    home = {o["email"]: o["state"] for o in orders.values()}
    n, got = len(home), list(home.values())
    due = after.homes([o["day"] for o in orders.values() if not o["subscription"]], where, reg, n)
    return {"customers": n, "problems": after.state_problems({"orders": orders, "doors": where}, reg),
            "off": {s: round((got.count(s) - n * p) / (n * p * (1 - p)) ** 0.5, 2) for s, p in due.items()}}


def _world(seed: int) -> dict:
    r = subprocess.run([sys.executable, __file__, "--world"], capture_output=True, text=True,
                       env=os.environ | {"CINDERHAVEN_RUN_SEED": str(seed)})
    if r.returncode:
        raise RuntimeError(f"seed {seed}: {r.stderr[-800:]}")
    return json.loads(r.stdout.splitlines()[-1])


def readings(seeds) -> dict[int, dict]:
    with ThreadPoolExecutor(AT_ONCE) as pool:
        return dict(zip(seeds, pool.map(_world, seeds)))


def refuse_start(env, commit: str, decisions: str) -> None:
    """`decisions` is main's DECISIONS. Its registration names this commit and these seeds, or nothing is drawn."""
    if env.get("GITHUB_ACTIONS") != "true":
        raise Refused("this runs on GitHub only: seed-runs.yml, tier=states")
    if commit not in decisions or f"{CONFIRM[0]} to {CONFIRM[-1]}" not in decisions:
        raise Refused(f"no registration on main names commit {commit} and seeds {CONFIRM[0]} to {CONFIRM[-1]}")


def confirm(read=readings) -> int:
    seen = {s: r["problems"] for s, r in read(list(BUILT)).items()}
    if seen != BUILT:
        raise Refused(f"seeds {list(BUILT)} do not read as their built worlds did: {seen}")
    print(f"seeds {list(BUILT)} read as their built worlds did", flush=True)
    got = read(list(CONFIRM))
    for seed, r in got.items():
        print(f"seed {seed}: {r['customers']:,} customers; KY {r['off']['KY']:+.2f}, TX {r['off']['TX']:+.2f}, FL {r['off']['FL']:+.2f}; "
              + ("; ".join(r["problems"]) or "every state in"), flush=True)
    for s, first in FIRST_RUN.items():
        z = [r["off"][s] for r in got.values()]
        print(f"{s} averages {sum(z) / len(z):+.2f} standard errors ({first:+.2f} in the first run), {sum(x > 0 for x in z)} of {len(z)} seeds above")
    florida = sum(r["off"]["FL"] for r in got.values()) / len(got)
    print(f"FLORIDA: {'above' if florida > FL_ASKS else 'not above'} {FL_ASKS:+.1f}" +
          (": a question to the reviewer before the merge, red or not" if florida > FL_ASKS else ""))
    red = {s: r["problems"] for s, r in got.items() if r["problems"]}
    print(f"CONFIRMATION: {'RED, a finding for the owner: ' + json.dumps(red) if red else 'GREEN, no state is red'}")
    return 1 if red else 0


def main(argv: list[str]) -> int:
    if argv == ["--world"]:
        print(json.dumps(reading()))
        return 0
    if argv != ["--confirm"]:
        print(__doc__)
        return 2
    git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout  # noqa: E731
    try:
        if os.environ.get("GITHUB_ACTIONS") == "true":
            git("fetch", "--quiet", "--depth=1", "origin", "+refs/heads/main:refs/remotes/origin/main")
        refuse_start(os.environ, git("rev-parse", "HEAD").strip(), git("show", "origin/main:DECISIONS.md"))
        return confirm()
    except Refused as e:
        print(f"REFUSED: {e}")
        return 2


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    pc_guard.require("a confirmation run over 30 seeds")
    sys.exit(main(sys.argv[1:]))
