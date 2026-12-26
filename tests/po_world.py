"""The retailer and distributor seeders run end to end with no database, on made-up sales (plan U10).

`build()` runs each seeder's own main() on a cursor that keeps every COPY, so what a test reads is what the seeder would
have written, columns and all. The sales are test_seed_ladder's: every size at a flat rate a week. So the counts and
dollars are A5.02's and A5.38's, while which size sits on which order is not the world's.
"""
from __future__ import annotations

import re
import sqlite3
import sys
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import seed_deductions  # noqa: E402
import seed_distributor  # noqa: E402
import seed_orders  # noqa: E402
import seed_payment_carry  # noqa: E402
import seed_plant_calendar  # noqa: E402
import seed_plant_stockouts  # noqa: E402
import seed_price_inversion  # noqa: E402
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


#: made up, near A8.01's: what the own site and Amazon sold by year, built before the two seeders run
ONLINE_GROSS = {2023: 3_250_000.0, 2024: 4_060_000.0, 2025: 4_670_000.0}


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
        if sql == seed_deductions.ONLINE_SQL:
            self.answer = sorted(ONLINE_GROSS.items())
            return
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
    monkeypatch.setattr(seed_plant_calendar.seed_case_pack, "CASE_PACK_ON", False)      # settled on the stores' scans, and there are none here
    monkeypatch.setattr(seed_plant_calendar.seed_over_ship, "ON", False)      # these worlds ship nothing over: tests/test_over_ship.py has its own that does
    for name in ("_CALENDAR", "_STANDING"):
        monkeypatch.setattr(seed_plant_stockouts, name, None)
    retailers = [o for _, o in seed_retailer.standing_pos(None, seed_retailer.stale_cells())]
    distributors = [o for _, o in seed_distributor.standing_pos(None)]
    small = [o for _, _, o in seed_retailer.seed_small_accounts.standing_pos(seed_retailer.realism_bundle.load())[2]]
    return seed_plant_calendar.settle(seed_plant_calendar.standing(retailers, distributors, small, online_sales()),
                                      set(seed_orders.week_ends()), [])


def settle_loaded(monkeypatch, b=None, chance=None) -> dict[str, list[dict]]:
    """settle() with loads shipping over, by the build's own step. `chance(n)` {kind: chance} is the nth line's that may ship over, made up; None: the rows'
    own rates, at this process's run seed. Returns the sales the calendar was settled on. A test puts it in settle()'s place, before build()."""
    so, cal, b = seed_plant_calendar.seed_over_ship, seed_plant_calendar, b or seed_retailer.realism_bundle.load()
    monkeypatch.setattr(cal.seed_case_pack, "CASE_PACK_ON", False)
    monkeypatch.setattr(so, "ON", True)
    monkeypatch.delenv(so.seed_error_injection.WORLD_VAR, raising=False)
    for module, name in ((seed_plant_stockouts, "_CALENDAR"), (seed_plant_stockouts, "_STANDING"), (so, "_SETTLED")):
        monkeypatch.setattr(module, name, None)
    orders = ([(cal.SHARE_ACCOUNT[a], o) for a, o in seed_retailer.standing_pos(None, seed_retailer.stale_cells())],
              [(cal.SHARE_ACCOUNT[a], o) for a, o in seed_distributor.standing_pos(None)],
              [("small", o) for _, _, o in seed_retailer.seed_small_accounts.standing_pos(b)[2]])
    lines = cal.over_shipped(orders)
    for i, x in enumerate(lines if chance else ()):
        x.chance.update(chance(i))
    sales = cal.standing(*([o for _, o in some] for some in orders), online_sales())
    cal.settle(sales, set(seed_orders.week_ends()), [], so.draw(lines, b))
    return sales


def build(monkeypatch, updates: list | None = None) -> dict[str, list[dict]]:
    """{table: rows} as the two seeders write them, cells as COPY's text. `updates` gets each UPDATE they run: (its SQL, its rows)."""
    monkeypatch.setattr(seed_price_inversion, "INVERSION_ON", False)     # its shops come off the own site's rows, and there is no own site here
    monkeypatch.setattr(seed_plant_calendar.seed_case_pack, "CASE_PACK_ON", False)      # as settle() has it, for a test with a settle of its own
    cur = Cursor()
    seed_shared.seed_retailer_deduction_codes(cur, init_rng(1))
    seed_shared.seed_retailer_rules(cur, init_rng(2))
    for module in (seed_retailer, seed_distributor):
        monkeypatch.setattr(module.psycopg2, "connect", lambda *_a, **_k: Connection(cur))
        monkeypatch.setattr(module.psycopg2.extras, "execute_values", lambda _cur, sql, rows, **_k: None if updates is None else updates.append((sql, rows)))
        monkeypatch.setattr(module, "wholesale_orders", lambda _cur, accounts, price: plans(accounts, price))
        monkeypatch.setattr(module, "populate_truth", lambda _conn, table, columns, rows: cur.tables[f"truth.{table}"].extend(
            dict(zip(columns, r)) for r in rows))
    # which payment took a deduction is on its row already (where_taken), so record()'s UPDATE writes nothing new; its truth rows are kept
    monkeypatch.setattr(seed_payment_carry, "execute_values", lambda *_a, **_k: None)
    monkeypatch.setattr(seed_payment_carry, "populate_truth", seed_retailer.populate_truth)
    settle(monkeypatch)
    seed_retailer.main()
    seed_distributor.main()
    return dict(cur.tables)


def keys(world: dict) -> dict[str, str]:
    """{deduction id: seed_deductions.deduction_keys} of both channels, off the rows in hand."""
    out = {}
    for ch in ("retailer", "distributor"):
        names = seed_deductions.order_names((o["order_id"], o[f"{ch}_id"], o["po_date"]) for o in world[f"raw.{ch}_orders"])
        out |= seed_deductions.deduction_keys(names, ((d["deduction_id"], d["order_id"], d["deduction_type"], d["deduction_date"], d["amount"])
                                                      for d in world[f"raw.{ch}_deductions"]))
    return out


class Sql:
    """A cursor over tables in hand, so a query that reads `raw` or `truth` runs as it is written. Cells are text, as COPY's: a day comes back a date."""

    def __init__(self, tables: dict):
        self.cur = sqlite3.connect(":memory:").cursor()
        for schema in sorted({t.split(".")[0] for t in tables}):
            self.cur.execute(f"attach ':memory:' as {schema}")
        for table, rows in tables.items():
            cols = list(rows[0])
            typed = ", ".join(f"{c} {'real' if c.startswith('units_') else 'text'}" for c in cols)
            self.cur.execute(f"create table {table} ({typed})")
            self.cur.executemany(f"insert into {table} values ({', '.join('?' * len(cols))})", [[None if r[c] is None else str(r[c]) for c in cols] for r in rows])

    def execute(self, sql):
        self.cur.execute(re.sub(r"(\w+)::float", r"cast(\1 as real)", sql))

    def fetchall(self):
        return [tuple(date.fromisoformat(x) if isinstance(x, str) and re.fullmatch(r"\d{4}-\d\d-\d\d", x) else x for x in r) for r in self.cur.fetchall()]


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
