"""The corruption pass (plan U11, R7b): correct records damaged on their way between two systems. The last generation step.

A damaged record is nobody's mistake and sets nothing off: an error with consequences is seed_error_injection's. The pass
changes what a field says, in the shares A6.25 registers and no other, and records every change in the truth schema with
what the field said before, so that taking them all back gives the pre-corruption world, row for row.

What it may touch (u7-start 13(a), start rulings 10 and 11): identifiers, strings and row counts, never money or units,
never a table's key, and never a lot code or a run. Only two of A6.25's seams are ruled into it:
- co-packer to ERP lot data, in costing.dim_inventory_lots: the produced date arrives with its day and month swapped, as a
  spreadsheet leaves it (ruling 20261223-1300). A day above 12 makes no date, is refused at load and is keyed again, so it
  never arrives wrong. The lot's run still has the true date, which is how the damage can be found;
- ERP to EDI translator, refused here: it waits on U10's 855 and 856 documents.

Each record draws on its own stream, keyed by the seam and what the record is (never its code: that is its place among every size's lots), so
the pass moves no other draw. Nothing here
prints, or puts in a message, a count, a key or a value.
"""
from __future__ import annotations

import os
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date

import psycopg2

import prod_guard
from seed_config import A625_SEAM_LOSS, CORRUPTION_SEED, DATABASE_URL, keyed_rng
from seed_error_injection import WORLD_VAR
from seed_ladder import PERCENT
from truth_writer import populate_truth

COPACKER_LOTS = "copacker_lot_data"

#: The seams the pass may damage: the table each one's records land in, and that table's key.
SEAMS = {COPACKER_LOTS: ("costing.dim_inventory_lots", "lot_code")}
#: Ruled into the pass, and not built: what each one waits on.
WAITING = {"erp_edi_translator": "it waits on U10's 855 and 856 documents"}
NEVER = ("lot_code", "run_id")           # in any table, key or not: start ruling 10, and ruling 20261223-1300


@dataclass(frozen=True)
class Damage:
    """What a seam does to a record. `change` gets the record and returns what the field says afterwards, or None where
    this record cannot be damaged that way."""
    root_cause: str
    defect_type: str
    dama_dimension: str
    column: str
    change: Callable[[dict], str | None]


def day_month_swapped(lot: dict) -> str | None:
    """The produced date with its day and month swapped, where that is a date and falls before the lot expires."""
    made = lot["produced_date"]
    try:
        swapped = made.replace(month=made.day, day=made.month)
    except ValueError:
        return None
    return str(swapped) if swapped < lot["expiry_date"] else None


#: {seam: Damage}. A seam is named here in the commit that applies its ruling, and is off until then.
DAMAGES = {COPACKER_LOTS: Damage("rc1", "date_auto_format", "consistency", "produced_date", day_month_swapped)}

LEDGER_COLUMNS = ("seam", "root_cause", "defect_type", "dama_dimension", "target_table", "target_pk", "target_column",
                  "original_value", "corrupted_value", "mutation")


def check(seam: str, damage: Damage) -> None:
    if seam in WAITING:
        raise ValueError(f"{seam} is not built: {WAITING[seam]}")
    if seam not in SEAMS:
        raise ValueError(f"{seam} is not a seam ruled into the corruption pass")
    if damage.column in (SEAMS[seam][1], *NEVER):
        raise ValueError(f"{seam}: the pass never changes {damage.column}")


def mutations(seam: str, damage: Damage, records: Sequence[dict]) -> list[tuple]:
    """The ledger rows of the records this seam damages, in LEDGER_COLUMNS' order. Writes nothing.

    A6.25's share is of the records crossing the seam. Where only some can be damaged this way, those carry the whole
    share: each at a higher chance, so the expected share of all records is still the row's."""
    check(seam, damage)
    table, key = SEAMS[seam]
    able = []
    for r in records:
        said, says = r[damage.column], damage.change(r)
        if says is None or said is None or str(said) == says:
            continue
        if not isinstance(said, (str, date)):
            raise ValueError(f"{seam}: {damage.column} holds a number, and the pass never moves money or units")
        able.append((str(r[key]), str(said), says, str(r.get("sku", ""))))
    if not able:
        return []
    # drawn on the size, the field as it stood and its place among the lots alike in both: a lot's code is its place among every size's
    seen, drawn = Counter(), {}
    for pk, said, _, sku in sorted(able):
        seen[sku, said] += 1
        drawn[pk] = sku, said, seen[sku, said]
    chance = A625_SEAM_LOSS[seam] / PERCENT * len(records) / len(able)
    if chance > 1:
        raise ValueError(f"{seam}: too few records can be damaged this way to carry A6.25's share")
    return [(seam, damage.root_cause, damage.defect_type, damage.dama_dimension, table, pk, damage.column, said, says, "value")
            for pk, said, says, _ in able if keyed_rng(CORRUPTION_SEED, seam, *drawn[pk]).random() < chance]


def change_one(cur, table: str, key: str, column: str, pk: str, said: str, says: str) -> None:
    """Make one field that says `said` say `says`, or refuse. The database's own message would print the row."""
    try:
        cur.execute(f"UPDATE {table} SET {column} = %s WHERE {key} = %s AND CAST({column} AS TEXT) = %s", (says, pk, said))
    except psycopg2.Error:
        raise RuntimeError(f"{table} refuses a changed {column}") from None
    if cur.rowcount != 1:
        raise RuntimeError(f"{table}: a record to change does not say what it should")


def damage_records(conn) -> None:
    """Damage every seam in DAMAGES and write the record, in the caller's transaction. Never commits."""
    if os.environ.get(WORLD_VAR, "final") != "final":
        raise RuntimeError("only the final world has records damaged in transit")
    for seam, damage in DAMAGES.items():
        check(seam, damage)
        table, key = SEAMS[seam]
        cur = conn.cursor()
        cur.execute(f"SELECT * FROM {table} ORDER BY {key}")
        columns = [d[0] for d in cur.description]
        ledger = mutations(seam, damage, [dict(zip(columns, r)) for r in cur.fetchall()])
        for *_, pk, column, said, says, _ in ledger:
            change_one(cur, table, key, column, pk, said, says)
        cur.close()
        populate_truth(conn, "corruption_ledger", LEDGER_COLUMNS, ledger)


def main():
    prod_guard.check(DATABASE_URL)  # refuses a fly tunnel to production
    conn = psycopg2.connect(DATABASE_URL)
    try:
        damage_records(conn)
        conn.commit()
    finally:
        conn.close()
    print("  Done.")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
