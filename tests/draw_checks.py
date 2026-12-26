"""The one record of the dispute draws on seeds 0 to 29, where one job must see all thirty (ruling 20261225-0030, sections 3 and 9; owner, 2026-12-24).
seed-runs.yml, tier `draws`, two jobs side by side:

    recovery --before origin/NAME   each world at that commit and at this one. A4.07's four gates, as the close run judges them: pass or fail on each
                                    side, red if one is newly red. A4.02's three buckets by year, at the whole points the row prints: stood still or
                                    moved. The shares the pack records are drawn at, before and after, held to the typed rates.
    residual                        this commit with A4.19's switch on in the runner's copy. Ruling 20261224-1830, section 4: the payments' lump is 1.5
                                    to 2.5% of their gross, whole and each year, or it goes to the owner. An account outside is named and passes.

Then the standing rule's one confirmation of A4.07's red evidence tier (owner, 2026-12-24), tier `a407`, on this commit alone:

    first       seeds 0 to 29 read again. The rule's registration needs the red gate's mean, band, k and z, and `recovery` printed none.
    confirm     seeds 3164 to 3193 less 3177, once, and only when main's DECISIONS names this commit and those seeds. No tier red, or a finding.
                Its first start (run 51689064657) stopped at 3177, which the own site's step cannot build, before any reading. A world that stops for that
                same reason is left out and named; more than three left out, or any other failure, is no verdict (owner, 2026-12-24).

Tier `late` (ruling 20261226-1000): `late --before origin/NAME`, the payment that takes a late claim, before and after (tests/probes/late_claims.py).

`first` and `confirm` print each tier's reading at full size, by the rule. They read one key only, so nothing compares two.

Neither `recovery` nor `residual` can print its figures. A4.02's buckets are read from truth, the lump's floor is drawn beside the answer key, and nobody may compare what two
keys recover. So each says pass or fail, and its figures stay in output/runner_only. The pack records' shares are typed rates and raw's own columns: they
are printed. A world is built as far as its deductions' types, with no costing and no dbt.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests")]
import ci_seeds  # noqa: E402
import seed_runs  # noqa: E402

STEPS = (*ci_seeds.TRUTH_STEPS, "seed_disputes", "seed_deduction_types")
SEEDS = tuple(range(seed_runs.TIERS["close"]))
CONFIRM = range(3164, 3194)     # contract: not a registry value -- the owner's note of 2026-12-24 names them; 3060 to 3089 stay held for a close run
UNBUILT = 3177                  # run 51689064657: the first start stopped there
LEFT_OUT_AT_MOST = 3            # 3177 among them (owner's choice, 2026-12-24)
NOT_BUILT = re.compile(r"\d{4}: subscribers hold more of a size than the year sells")          # seed_own_site.plan's words at c46352a, the registered commit; it builds seed 3177 since
RED = {"dispute_recovery_rate[moderate]"}       # run 51670158560, seeds 0 to 29
FIRST = {"dispute_recovery_rate[moderate]": 0.31912, "dispute_recovery_rate[strong]": 0.63156, "dispute_recovery_rate[weak]": 0.12576}   # run 51684584316
ASKS_ABOVE = 0.30               # owner, 2026-12-24: moderate above it goes to the reviewer before anything is recorded, green or not
YEARS = (2023, 2024, 2025)
CARRIERS = ("retailer", "distributor")
#: seed_retailer.generate_pack_records' rates, as typed there: no row holds them
PACK = {"mispick": 0.03, "label scans": 0.95, **{f"check: {k}": 1 / 3 for k in ("scan_verified", "manual_count", "weight_check")},
        **{f"format: {k}": 1 / 3 for k in ("photo", "scan_log", "checklist")}}
PACK_SQL = """SELECT count(*), sum((units_packed < units_picked)::int), sum(label_scannable::int), {} FROM raw.retailer_pack_records""".format(
    ", ".join(f"sum(({c} = '{k.split(': ')[1]}')::int)" for c, what in (("pack_verification", "check"), ("evidence_format", "format"))
              for k in PACK if k.startswith(what)))
LUMP_SQL = " UNION ALL ".join(f"""SELECT {c}_id, extract(year FROM received_date)::int, sum(timing_residual), sum(gross_amount)
    FROM raw.{c}_remittances GROUP BY 1, 2""" for c in CARRIERS)
LOW, HIGH = 1.5, 2.5            # A4.19: 2% of remittance gross, within half a point


# ---------------------------------------------------------------- what is read of a world
def gates() -> list:
    """A4.07's: each tier's recovery, and the blend."""
    import recovery_blend
    return [g for g in seed_runs._platform_gates() if g.name.startswith("dispute_recovery_rate[") or g.name == recovery_blend.GATE]


def recovery(cur) -> dict:
    """{gate: this world's reading}, by the gates' own queries. No dbt ran, and staging takes these columns from raw as they are."""
    import band_measures
    import recovery_blend
    sql = band_measures.MEASURES["dispute_recovery_rate"][1]
    if "public_staging.stg_" not in sql:
        raise RuntimeError("the tiers' query reads another place now")
    cur.execute(sql.replace("public_staging.stg_", "raw."))
    return {f"dispute_recovery_rate[{tier}]": float(v) for tier, v, *_ in cur.fetchall()} | {recovery_blend.GATE: recovery_blend.measure(cur)}


def pack(cur) -> dict:
    cur.execute(PACK_SQL)
    n, *hits = map(int, cur.fetchone())
    return {"records": n, **dict(zip(PACK, hits))}


def buckets(cur) -> dict:
    """{year and bucket: share of the pool}, off truth."""
    import a402_split
    import realism_bundle
    import seed_trade_claims
    b = realism_bundle.load()
    got = a402_split.read(cur, frozenset(b.constant("group10_floors", "A1017_MEAN")), seed_trade_claims.overbilled(b))
    return {f"{y} {k}": v for y, by in got.items() for k, v in by.items()}


def child(what: str, seed: int, out: Path) -> None:
    try:
        ci_seeds._build_scan_world(STEPS, keys=False)       # puts generation/ on the path
    except ValueError as e:
        if not NOT_BUILT.fullmatch(str(e)):
            raise
        out.write_text(json.dumps({"not_built": True}), encoding="utf-8")
        return
    if what == "late":
        from probes import late_claims
        late_claims.refuse_off(ci_seeds.planted_on())       # this side's own checkout
        with seed_runs._reader_conn() as conn, conn.cursor() as cur:
            found = late_claims.measure(cur)
    elif what == "residual":
        import seed_remittance_residual
        if not seed_remittance_residual.RESIDUAL_ON:
            raise RuntimeError("A4.19's switch is off")
        with seed_runs._reader_conn() as conn, conn.cursor() as cur:
            cur.execute(LUMP_SQL)
            found = [[a, y, float(lump), float(gross)] for a, y, lump, gross in cur.fetchall()]
    else:
        with seed_runs._reader_conn() as conn, conn.cursor() as cur:
            found = {"recovery": recovery(cur), "pack": pack(cur)}
        with seed_runs._validator_conn() as conn, conn.cursor() as cur:
            found["buckets"] = buckets(cur)
    out.write_text(json.dumps(found), encoding="utf-8")


# ---------------------------------------------------------------- what is said of thirty
def a407(before: dict, after: dict) -> tuple[list[str], bool]:
    """(a line for each gate and side in words alone, no gate is newly red)."""
    lines, fine, every = [], True, seed_runs._platform_gates()
    for g in gates():
        k = seed_runs.family_size(every, g)
        was, now = (seed_runs.judge(g, [{"seed": s, "passed": True, "statistic": w["recovery"][g.name]} for s, w in side.items()], k=k)["passed"]
                    for side in (before, after))
        fine &= now or not was
        lines.append(f"A4.07 {g.name}: before {'pass' if was else 'fail'}, after {'pass' if now else 'fail'}{'' if now or not was else ', NEWLY RED'}")
    return lines, fine


def tiers(worlds: dict) -> tuple[list[str], set[str], dict[str, float]]:
    """(each gate's reading at full size, the evidence tiers that are red, each gate's mean). The blend was red before the redeal: shown, not judged."""
    lines, red, means, every = [], set(), {}, seed_runs._platform_gates()
    for g in gates():
        got = seed_runs.judge(g, [{"seed": s, "passed": True, "statistic": w["recovery"][g.name]} for s, w in worlds.items()], k=seed_runs.family_size(every, g))
        judged = g.name.startswith("dispute_recovery_rate[")
        if judged and not got["passed"]:
            red.add(g.name)
        means[g.name] = got["mean"]
        lo, hi = got["band"]
        out = max(lo - got["mean"], got["mean"] - hi, 0)
        lines.append(f"{g.name}: mean {got['mean']:.5f}, band {lo:.5f} to {hi:.5f}, centre {g.centre:.5f}, k {got['family_k']}, z {got['z']}: "
                     f"{'pass' if got['passed'] else f'RED, outside by {out:.5f}'}{'' if judged else ' (shown, not judged)'}")
    return lines, red, means


def refuse_start(env, commit: str, decisions: str) -> None:
    """`decisions` is main's DECISIONS. Its registration names this commit and these seeds, or nothing is drawn."""
    if env.get("GITHUB_ACTIONS") != "true":
        raise Refused("this runs on GitHub only: seed-runs.yml, tier a407")
    if not any(commit in entry and f"{CONFIRM[0]} to {CONFIRM[-1]} less {UNBUILT}" in entry for entry in decisions.split("\n### ")):
        raise Refused(f"no registration on main names commit {commit} and seeds {CONFIRM[0]} to {CONFIRM[-1]} less {UNBUILT}")


def a402(before: dict, after: dict) -> tuple[list[str], bool]:
    """A bucket at the whole points its row prints, in every world. A year that moved is named, and which way or how far is not."""
    moved = {k[:4] for s in before for k in before[s]["buckets"].keys() | after[s]["buckets"].keys()
             if round(100 * before[s]["buckets"].get(k, 0)) != round(100 * after[s]["buckets"].get(k, 0))}
    return [f"A4.02 {y}: {'MOVED, TO THE OWNER' if str(y) in moved else 'stood still'}" for y in YEARS], not moved


def pack_shares(before: dict, after: dict) -> tuple[list[str], bool]:
    """Seed 0 and the thirty together. After, each share within the draw's own error of its typed rate, 95% over all of them."""
    lines, fine, z = [], True, seed_runs.family_z(2 * len(PACK))
    for name, seeds in (("seed 0", [0]), (f"{len(after)} worlds", list(after))):
        was, now = ({k: sum(side[s]["pack"][k] for s in seeds) for k in ("records", *PACK)} for side in (before, after))
        for k, p in PACK.items():
            a, b = was[k] / was["records"], now[k] / now["records"]
            good = abs(b - p) <= z * math.sqrt(p * (1 - p) / now["records"])
            fine &= good
            lines.append(f"pack records, {name}, {k}: typed {100 * p:.2f}%, before {100 * a:.2f}%, after {100 * b:.2f}%{'' if good else ', OUTSIDE THE DRAW'}")
    return lines, fine


def share(rows) -> float:
    return 100 * sum(r[2] for r in rows) / sum(r[3] for r in rows)


def a419(worlds: dict) -> tuple[list[str], bool]:
    """Ruling 20261224-1830, section 4, on seed 0, on the thirty together and on each world alone ("for seed 0 and for the 30 worlds alike")."""
    inside = lambda rows: LOW <= share(rows) <= HIGH  # noqa: E731
    lines, fine = [], True
    for name, rows in (("seed 0", worlds[0]), (f"{len(worlds)} worlds together", [r for w in worlds.values() for r in w])):
        for what, part in (("whole", rows), *((str(y), [r for r in rows if r[1] == y]) for y in YEARS)):
            good = inside(part)
            fine &= good
            lines.append(f"A4.19 {name}, {what}: {'pass' if good else 'OUTSIDE, TO THE OWNER'}")
        if out := sorted(a for a in {r[0] for r in rows} if not inside([r for r in rows if r[0] == a])):
            lines.append(f"A4.19 {name}, accounts outside, named and passed: {', '.join(out)}")
    alone = {what: sorted(s for s, w in worlds.items() if not inside([r for r in w if what in ("whole", str(r[1]))])) for what in ("whole", *map(str, YEARS))}
    for what, seeds in alone.items():
        fine &= not seeds
        lines.append(f"A4.19 each world alone, {what}: {'pass' if not seeds else f'OUTSIDE, TO THE OWNER: seeds {seeds}'}")
    return lines, fine


def late(before: dict, after: dict) -> tuple[list[str], bool]:
    """Each world in words alone, then the averages over all of them."""
    from probes import late_claims
    found = {s: late_claims.problems(before[s], after[s]) for s in after}
    return [f"world {s}: {'; '.join(bad) or 'the rest stood still'}" for s, bad in found.items()] + late_claims.average(before, after), not any(found.values())


# ---------------------------------------------------------------- the jobs
class Refused(RuntimeError):
    """The confirmation may not start. Its message is ours and is printed."""


def one_key(what: str) -> int:
    """`first` or `confirm`: A4.07's tiers on this commit's own worlds."""
    if what == "confirm":
        git = lambda *a: subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout  # noqa: E731
        git("fetch", "--quiet", "origin", "+refs/heads/main:refs/remotes/origin/main")
        refuse_start(os.environ, git("rev-parse", "HEAD").strip(), git("show", "origin/main:DECISIONS.md"))
    worlds = _worlds("recovery", "world done", seeds=tuple(s for s in CONFIRM if s != UNBUILT) if what == "confirm" else SEEDS)
    if what == "confirm":
        left = sorted([UNBUILT, *(s for s, w in worlds.items() if "not_built" in w)])
        print(f"left out, the own site's step cannot build them: {left}", flush=True)
        if len(left) > LEFT_OUT_AT_MOST:
            print("CONFIRMATION: NO VERDICT, too many worlds are left out. To the owner", flush=True)
            return 1
        worlds = {s: w for s, w in worlds.items() if s not in left}
    lines, red, means = tiers(worlds)
    print("\n".join(lines), flush=True)
    if what == "first":
        print(f"first: {'reads as the first run did' if red == RED else 'DOES NOT READ AS THE FIRST RUN DID: stop'}", flush=True)
        return int(red != RED)
    print("\n".join(f"{name}: first run {was:.5f}, confirmation {means[name]:.5f}, over {len(worlds)} worlds" for name, was in FIRST.items()), flush=True)
    asks = means["dispute_recovery_rate[moderate]"] > ASKS_ABOVE
    print(f"moderate {'ABOVE' if asks else 'not above'} {ASKS_ABOVE:.3f}{': to the reviewer before anything is recorded' if asks else ''}", flush=True)
    print(f"CONFIRMATION: {'RED, a finding for the owner: ' + ', '.join(sorted(red)) if red else 'GREEN, no evidence tier is red'}", flush=True)
    return int(bool(red) or asks)


def _worlds(what: str, say: str, root: Path = ROOT, seeds: tuple = SEEDS) -> dict:
    got = ci_seeds._each_world(list(seeds), lambda i: ["child", "--what", what], say, root=root, script=root / "tests" / Path(__file__).name)
    if got is None:
        raise SystemExit(1)
    return dict(sorted(got.items()))


def run(what: str, before: str) -> int:
    if what == "residual":
        results = [a419(_worlds(what, "world read"))]
    else:
        if not ci_seeds.BRANCH.fullmatch(before):
            raise ci_seeds.NotPublic("a branch's name")
        there = ci_seeds.PRIVATE / "before"
        ci_seeds.PRIVATE.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "worktree", "add", "--detach", str(there), before], cwd=ROOT, check=True, capture_output=True)
        shutil.copy(__file__, there / "tests")          # written after that commit: it is lent this one's
        if what == "late":
            from probes import late_claims
            try:
                for root in (there, ROOT):
                    late_claims.refuse_off(ci_seeds.planted_on(root))
            except ValueError as e:
                raise ci_seeds.NotPublic(str(e)) from None
            shutil.copy(late_claims.__file__, there / "tests" / "probes")
        sides = _worlds(what, "world before", there), _worlds(what, "world after")
        results = [check(*sides) for check in ((late,) if what == "late" else (a407, a402, pack_shares))]
    for lines, _ in results:
        print("\n".join(lines), flush=True)
    good = all(fine for _, fine in results)
    print(f"{what}: {'PASS' if good else 'FAIL, and it goes to the owner: no other key is tried'}", flush=True)
    return 0 if good else 1


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("do", choices=("recovery", "residual", "late", "first", "confirm", "child"))
    p.add_argument("--before", default="")
    p.add_argument("--what", choices=("recovery", "residual", "late"))
    p.add_argument("--seed", type=int)
    p.add_argument("--out", type=Path)
    a = p.parse_args(argv)
    if a.do == "child":
        child(a.what, a.seed, a.out)            # its log stays on the runner
        return 0
    try:
        return one_key(a.do) if a.do in ("first", "confirm") else run(a.do, a.before)
    except Refused as e:
        print(f"REFUSED: {e}", flush=True)
    except ci_seeds.NotPublic as e:
        print(f"stopped: {e}", flush=True)
    except Exception:  # noqa: BLE001 - this log is public
        print("failed: " + " > ".join(ci_seeds.where_it_failed(traceback.format_exc())), flush=True)
    return 1


if __name__ == "__main__":
    sys.path.append(str(ROOT / "generation"))
    import pc_guard
    pc_guard.require("sixty world builds")
    sys.exit(main(sys.argv[1:]))
