"""Do U11's errors reach a line the survivability check reads? World 0 built twice, without the errors and with them, disasters off and the hold in both
(ruling 20261226-1730, question 3: one run, no rerun).

    gh workflow run by-hand.yml --ref <the commit with both disasters off> -f jobs="errors-on-service"

It prints a word for each kind of line and no value, account or period. A supplier's line can't differ: its paid dates are the spec's ledger's, so its
word proves nothing, and the output says so. One world shows how the build is wired, not chance.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))

#: The kinds of line, by A10.02's metrics.
KINDS = {"fill or in full": ("fill", "in-full"), "on time": ("on-time",), "sell-through": ("sell-through",), "supplier days": ("days past terms",)}
SUPPLIERS = "supplier days"
BY_CONSTRUCTION = " by construction: paid dates are the ledger's"
WORLDS = ("pre_injection", "pre_corruption")
#: {what must be in truth for the comparison to mean anything: (its rows, may the world without errors have any?)}
THERE = {"the hold": ("SELECT count(*) FROM truth.hold_moves", True), "the errors": ("SELECT count(*) FROM truth.setup_errors", False)}


def words(plain: dict, errors: dict) -> list[str]:
    """One line for each kind: `plain` and `errors` are survivability_series.measured's series of the two worlds."""
    out, seen = [], set(plain) | set(errors)
    if unread := {metric for _who, metric in seen} - {m for names in KINDS.values() for m in names}:
        raise RuntimeError(f"no kind of line holds {sorted(unread)}")
    for kind, metrics in KINDS.items():
        keys = [k for k in seen if k[1] in metrics]
        if not keys:
            raise RuntimeError(f"{kind}: no line was read")
        same = all(plain.get(k) == errors.get(k) for k in keys)
        out.append(f"{kind}: " + ("same" + BY_CONSTRUCTION * (kind == SUPPLIERS) if same else "not the same"))
    return out


def refuse(planted: dict) -> None:
    if on := sorted(name for name, is_on in planted.items() if is_on):
        raise SystemExit(f"{' and '.join(on)}: on. Both disasters are off in both builds")


def check_there(world: str, counts: dict) -> None:
    for what, n in counts.items():
        if bool(n) != (THERE[what][1] or world != WORLDS[0]):
            raise RuntimeError(f"{world}: {what} should{' not' * bool(n)} be there")


def read(world: str) -> dict:
    import psycopg2

    import harness
    import realism_bundle
    import survivability_check as sc
    import survivability_series
    if world == WORLDS[1]:                         # the world with the errors: every row on its own line (ruling 20261226-2230). Never merged
        harness.SEED_STEPS = [(label, [sys.executable, "tests/errors_in_place.py"], cwd) for label, _cmd, cwd in harness.SEED_STEPS]
    harness.run_seed(0, world)
    conn = psycopg2.connect(harness.dsn(harness.harness_values()), connect_timeout=5)
    try:
        with conn.cursor() as cur:
            counts = {}
            for what, (sql, _) in THERE.items():
                cur.execute(sql)
                counts[what] = cur.fetchone()[0]
            check_there(world, counts)
            cur.execute(sc.SUPPLIERS_SQL)
            return survivability_series.measured(cur, realism_bundle.load(), [s for s, in cur.fetchall()])
    finally:
        conn.close()


def main() -> int:
    import seed_case_pack
    import seed_price_inversion
    refuse({"disaster 1": seed_case_pack.CASE_PACK_ON, "disaster 2": seed_price_inversion.INVERSION_ON})
    for line in words(*(read(world) for world in WORLDS)):
        print(line, flush=True)
    return 0


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    sys.exit(main())
