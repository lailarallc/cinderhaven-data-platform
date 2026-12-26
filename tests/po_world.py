"""The retailer and distributor seeders run end to end with no database, on made-up sales (plan U10).

`build()` runs each seeder's own main() on a cursor that keeps every COPY, so what a test reads is what the seeder would
have written, columns and all. The sales are test_seed_ladder's: every size at a flat rate a week. So the counts and
dollars are A5.02's and A5.38's, while which size sits on which order is not the world's.
"""
from __future__ import annotations

import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import seed_distributor  # noqa: E402
import seed_orders  # noqa: E402
import seed_plant_calendar  # noqa: E402
import seed_plant_stockouts  # noqa: E402
import seed_retailer  # noqa: E402
import seed_shared  # noqa: E402
from r6_reconciliation import CHANNELS, Line, Revision  # noqa: E402
from seed_config import ALL_PRODUCTS, DISCONTINUED, init_rng  # noqa: E402
from test_seed_ladder import _plan  # noqa: E402

_PLANS: dict = {}


def plans(accounts, price) -> list:
    """seed_orders' plan for the accounts, built once: the search for the year's dollars is the slow part."""
    key = tuple(accounts)
    if key not in _PLANS:
        _PLANS[key] = _plan(list(accounts), price)
    return _PLANS[key]


class Cursor:
    """Keeps each COPY's rows by table and answers the reads the two seeders make."""

    def __init__(self):
        self.tables, self.answer = defaultdict(list), []

    def copy_expert(self, sql, buf):
        table, cols = sql.split(" ")[1], sql[sql.index("(") + 1:sql.index(")")].split(", ")
        for line in buf.read().splitlines():
            cells = line.split("\t")
            assert len(cells) == len(cols), (table, cells)
            self.tables[table].append(dict(zip(cols, (None if c == "\\N" else c for c in cells))))

    def execute(self, sql, args=()):
        reads = {"raw.retailer_deduction_codes": ("code_id", "retailer_id", "code", "name", "deduction_type"),
                 "raw.retailer_rules": ("retailer_id", "deduction_type", "auto_deduct")}
        self.answer = [tuple(r[c] for c in cols) for t, cols in reads.items() if t in sql for r in self.tables[t]]

    def fetchall(self):
        return self.answer

    def close(self):
        pass


class Connection:
    def __init__(self, cur):
        self.cur = cur

    def cursor(self):
        return self.cur

    commit = close = lambda self: None


ONLINE_A_WEEK = 60   # made up: what each size on the grocery shelf sells online a week; a club pack sells none


def online_sales() -> list[dict]:
    return [dict(sku=p["sku"], sold_on=w - timedelta(days=1), channel="dtc", units=ONLINE_A_WEEK)
            for p in ALL_PRODUCTS if p["pack_format"] != "club" for w in seed_orders.week_ends()
            if p["available_from"] < w - timedelta(days=1) and w < DISCONTINUED.get(p["sku"], date.max)]


def settle(monkeypatch) -> dict[str, dict]:
    """The plant's calendar on these made-up sales, seed_plant_calendar's own; its verdicts. The one settled before comes
    back with `monkeypatch`."""
    for name in ("_CALENDAR", "_STANDING"):
        monkeypatch.setattr(seed_plant_stockouts, name, None)
    retailers = [o for _, o in seed_retailer.standing_pos(None, seed_retailer.stale_cells())]
    distributors = [o for _, o in seed_distributor.standing_pos(None)]
    small = [o for _, _, o in seed_retailer.seed_small_accounts.standing_pos(seed_retailer.realism_bundle.load())[2]]
    return seed_plant_calendar.settle(seed_plant_calendar.standing(retailers, distributors, small, online_sales()),
                                      set(seed_orders.week_ends()), [])


def build(monkeypatch) -> dict[str, list[dict]]:
    """{table: rows} as the two seeders write them, cells as COPY's text."""
    cur = Cursor()
    seed_shared.seed_retailer_deduction_codes(cur, init_rng(1))
    seed_shared.seed_retailer_rules(cur, init_rng(2))
    for module in (seed_retailer, seed_distributor):
        monkeypatch.setattr(module.psycopg2, "connect", lambda *_a, **_k: Connection(cur))
        monkeypatch.setattr(module.psycopg2.extras, "execute_values", lambda *_a, **_k: None)
        monkeypatch.setattr(module, "wholesale_orders", lambda _cur, accounts, price: plans(accounts, price))
    monkeypatch.setattr(seed_retailer, "populate_truth", lambda *_a, **_k: None)
    # what a payment carries is written with a database call; tests/test_payment_carry_db.py proves those two writes
    monkeypatch.setattr(seed_retailer.seed_payment_carry, "record", lambda *_a, **_k: None)
    settle(monkeypatch)
    seed_retailer.main()
    seed_distributor.main()
    return dict(cur.tables)


def channel_lines(world: dict, channel: str, key: str) -> tuple[list[Line], dict]:
    """r6_reconciliation.read_channel on the rows in hand: the channel's lines with their shipments, and its revisions."""
    lines = {(r["order_id"], r["sku"]): Line(r["order_id"], r["sku"], int(r["units_originally_requested"]),
                                             int(r["units_current"])) for r in world[f"raw.{channel}_order_lines"]}
    ship = {s["shipment_id"]: s for s in world[f"raw.{channel}_shipments"]}
    for r in world[f"raw.{channel}_shipment_lines"]:
        s = ship[r["shipment_id"]]
        lines[s["order_id"], r["sku"]].shipments.append((date.fromisoformat(s["ship_date"]), int(r["units_shipped"])))
    n = lambda x: None if x is None else int(x)  # noqa: E731
    revs = defaultdict(list)
    for r in world["raw.po_revisions"]:
        if r[key]:
            revs[r[key]].append(Revision(date.fromisoformat(r["revision_date"]), r["sku"], r["initiated_by"],
                                         r["revision_type"], n(r["units_before"]), n(r["units_after"])))
    return list(lines.values()), revs


KEYS = dict(CHANNELS)
