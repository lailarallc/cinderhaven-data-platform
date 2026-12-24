"""Take back every change truth.corruption_ledger records, the last first (plan U11's reversal test).

It uses the ledger and the seam's key and nothing else, so what it leaves is what the ledger says the pass did.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import seed_corruption_pass as pass_  # noqa: E402


def revert(conn) -> None:
    """In the caller's transaction. Never commits."""
    cur = conn.cursor()
    cur.execute("SELECT seam, target_table, target_pk, target_column, original_value, corrupted_value, mutation "
                "FROM truth.corruption_ledger ORDER BY corruption_id DESC")
    for seam, table, pk, column, said, says, mutation in cur.fetchall():
        if mutation != "value":
            raise ValueError("a duplicated row has no reversal yet: no seam makes one")
        pass_.change_one(cur, table, pass_.SEAMS[seam][1], column, pk, says, said)
    cur.close()
