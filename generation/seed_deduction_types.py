"""Deductions whose type came later (plan U11 slice 7; A11.11's first family, owner queue 20261223-1848 and 20261223-1927).

A share of deductions arrives unitemized: a short payment with no reason. A4.21 registers it, 20% of deduction dollars. The change day is
the day the partner's own backup named the type, a month's end 60 to 120 days after the deduction (A11.11). Cinderhaven may have worked the
type out from its own papers, and disputed, before it. A change under $250 is not restated. Cinderhaven's
early reading always matches the backup: no rate of wrong guesses is registered.

raw.deduction_type_changes gets one row a change. The deduction tables always show the final type, so nothing else moves. `other` is
what stays unclassified (A4.05), so it arrives unitemized and never changes: no row. A change due after the window ends has no row either.

By account, the chance follows A4.22's backup rates: the fewer backup documents a partner sends, the more arrives unitemized. The rates are
scaled so that A4.21's 20% is the whole pool's, on A5.38's shares. A4.22 names no rate for Costco, which takes A4.21's 20% as it is.

Whether a deduction changes depends on what it is alone: its order's name, type, day, rank among rows alike and account (seed_deductions.deduction_keys;
rulings 20261224-1830 and 20261225-0030). Until then it was keyed on its id, which shifts when a deduction joins. It never reads truth, the ledger or a dispute. A
partner's mistake has the same chance as any other deduction of its account and type.
"""
from __future__ import annotations

from calendar import monthrange
from datetime import date, timedelta

import psycopg2

import realism_bundle
from seed_config import DATABASE_URL, WINDOW_END, keyed_rng
from seed_deductions import read_keys
from seed_ladder import PERCENT, SHARE_ACCOUNT
from seed_shared import copy_rows

TYPE_CHANGE_SEED = 1109             # each deduction's own stream: this seed and its key
A422_BACKUP = {"RET-WALMART": 95, "RET-KROGER": 85, "RET-WHOLEFOODS": 60, "RET-SPROUTS": 55, "RET-REGIONAL": 40,
               "DIST-UNFI": 70, "DIST-KEHE": 70, "DIST-DPI": 70}     # A4.22: % of an account's deductions that come with backup
A1111_LAG_DAYS = (60, 120)          # A11.11: from the deduction to its restatement
A1111_FLOOR = 250                   # A11.11: dollars; a smaller change is not restated
UNITEMIZED, NEVER_NAMED = "unitemized", "other"
TABLE, COLUMNS = "raw.deduction_type_changes", ["deduction_id", "changed_on", "type_before", "type_after"]

#: the deductions' own columns, and nothing else
READ = """SELECT deduction_id, retailer_id, deduction_type, amount, deduction_date FROM raw.retailer_deductions
UNION ALL SELECT deduction_id, distributor_id, deduction_type, amount, deduction_date FROM raw.distributor_deductions ORDER BY 1"""


def implied(b) -> float:
    """The share of the pool's dollars A4.22's rates leave without backup, over the accounts it names: A4.01's pool by year on A5.38's shares."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    pool = [v * r for v, r in zip(g10("GROSS"), g10("OPDED"), strict=True)]
    dollars = {a: sum(p * s for p, s in zip(pool, g10("SHARE")[SHARE_ACCOUNT[a]], strict=True)) for a in A422_BACKUP}
    return sum(d * (1 - A422_BACKUP[a] / PERCENT) for a, d in dollars.items()) / sum(dollars.values())


def chances(b) -> dict[str, float]:
    """{account: the chance one of its deductions arrives unitemized}."""
    rate = b.constant("group10_floors", "A421_UNITEMIZED")
    scale = rate / implied(b)
    return {a: scale * (1 - A422_BACKUP[a] / PERCENT) if a in A422_BACKUP else rate for a in SHARE_ACCOUNT}


def month_ends(first: date, last: date) -> list[date]:
    days = (first + timedelta(days=i) for i in range((last - first).days + 1))
    return [d for d in days if d.day == monthrange(d.year, d.month)[1]]


def arrives_untyped(key: str, kind: str, chance: float, pool) -> bool:
    """Whether the deduction came with no type on its day: drawn at its account's chance, and always for `other`. It is so whether or not raw
    ever shows the change (under the floor, or due after the window, it does not). `pool`: A4.01's types; no other type arrives untyped."""
    return kind in pool and (kind == NEVER_NAMED or keyed_rng(TYPE_CHANGE_SEED, key).random() < chance)


def change_day(key: str, kind: str, amount: float, day: date, chance: float, pool) -> date | None:
    """The day the deduction's type was named, or None when raw shows no change. `pool`: A4.01's types."""
    if not arrives_untyped(key, kind, chance, pool) or kind == NEVER_NAMED or amount < A1111_FLOOR:
        return None
    rng = keyed_rng(TYPE_CHANGE_SEED, key)
    rng.random()                        # the draw arrives_untyped read
    shortest, longest = (day + timedelta(days=n) for n in A1111_LAG_DAYS)
    changed = rng.choice(month_ends(shortest, longest))
    return changed if changed <= WINDOW_END else None


def plan(deductions, b, keys: dict[str, str]) -> list[tuple]:
    """The table's rows. Each deduction is READ's: id, account, type, amount, day; `keys` {its id: its key}."""
    chance, pool = chances(b), b.constant("group10_floors", "A405_SHARE")
    days = ((i, kind, change_day(keys[i], kind, float(amount), day, chance[account], pool)) for i, account, kind, amount, day in deductions)
    return [(i, changed, UNITEMIZED, kind) for i, kind, changed in days if changed]


def main():
    conn = psycopg2.connect(DATABASE_URL)
    cur = conn.cursor()
    cur.execute(READ)
    deductions = cur.fetchall()
    copy_rows(cur, TABLE, COLUMNS, plan(deductions, realism_bundle.load(), read_keys(cur, "retailer") | read_keys(cur, "distributor")))
    conn.commit()
    cur.close()
    conn.close()
    print("Deductions typed after they arrived: recorded.")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
