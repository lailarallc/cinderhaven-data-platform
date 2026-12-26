"""One account's orders move no other account's draws, in either wholesale channel (rule 11; owner, 2026-12-25; ruling 20261226-0500).

A made-up plan of three accounts is put through the seeders' own functions twice: as it is, and with one account's orders moved, one order
added, or an order in a month it had none. Every row written for the other accounts must be the same. No database.
"""
from __future__ import annotations

import ast
import importlib
import sys
import zlib
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generation"))
import keyed_draws as kd  # noqa: E402
import realism_bundle  # noqa: E402
import seed_deductions  # noqa: E402
import seed_disputes  # noqa: E402
import seed_distributor as sdist  # noqa: E402
import seed_plant_stockouts  # noqa: E402
import seed_retailer as sr  # noqa: E402
from seed_config import (  # noqa: E402
    ALL_SKUS, WINDOW_END, WINDOW_START,
)
from seed_po_revisions import Line, Order  # noqa: E402

ACCOUNTS = {"retailer": ("RET-KROGER", "RET-WALMART", "RET-WHOLEFOODS"), "distributor": ("DIST-DPI", "DIST-KEHE", "DIST-UNFI")}
MOVED = {"retailer": "RET-KROGER", "distributor": "DIST-KEHE"}
EVERY, LEAD, TRANSIT, LATE = 5, 7, 4, 25     # days: between an account's orders, to ship, to arrive, and a late one's
EMPTY = (2023, 6)                            # the month the moved account has no order in


def _pick(*key) -> int:
    return zlib.crc32(":".join(map(str, key)).encode())


def _order(account: str, day: date) -> Order:
    n = _pick(account, day)
    lines = [Line(p["sku"], 120 + 12 * (n % 40), 500) for p in (ALL_SKUS[(n + 7 * i) % len(ALL_SKUS)] for i in range(4))]
    for ln in lines:
        ln.current = ln.original = ln.planned
    asked = day + timedelta(days=LEAD)
    return Order(day, 0, lines, asked, TRANSIT, asked, asked + timedelta(days=TRANSIT), asked,
                 asked + timedelta(days=TRANSIT + (LATE if n % 3 == 0 else 0)))


def _days(channel: str) -> dict[str, list[date]]:
    span = (WINDOW_END - WINDOW_START).days
    out = {a: [WINDOW_START + timedelta(days=d) for d in range(i, span, EVERY)] for i, a in enumerate(ACCOUNTS[channel])}
    out[MOVED[channel]] = [d for d in out[MOVED[channel]] if (d.year, d.month) != EMPTY]
    return out


def _plan(days: dict[str, list[date]]) -> list[tuple[str, Order]]:
    return [(a, _order(a, d)) for d, a in sorted((d, a) for a, ds in days.items() for d in ds)]


def _earlier(days: list[date]) -> list[date]:
    return [d - timedelta(days=40) if d.year == 2025 else d for d in days]


CHANGES = {"its orders come earlier": _earlier,
           "it places one order more": lambda days: [*days, date(2023, 2, 1)],
           "it orders in a month it had none": lambda days: [*days, date(*EMPTY, 14)]}


@pytest.fixture(autouse=True)
def calendar(monkeypatch):
    """A quarter of the size-weeks are out at the plant, whoever orders."""
    monkeypatch.setattr(seed_plant_stockouts, "out", lambda sku, day: _pick(sku, day.isocalendar()[:2]) % 4 == 0)


def _names(orders) -> dict[str, tuple]:
    """{order id: (account, day, its number that day)}: what an order is, whatever its place in the list."""
    seen, out = Counter(), {}
    for o in orders:
        seen[o[1], o[3]] += 1
        out[o[0]] = (o[1], o[3], seen[o[1], o[3]])
    return out


def _joined(lines, shipment_lines, shipments):
    price = {(o, s): p for o, s, _u, p, _t in lines}
    by_ship, billed = defaultdict(list), defaultdict(float)
    order = {s[0]: s[1] for s in shipments}
    for sid, sku, units, shipped, why, *_ in shipment_lines:
        if sid in order:
            by_ship[sid].append((sku, units, shipped, why))
            billed[order[sid]] += shipped * price[order[sid], sku]
    return price, by_ship, billed, order


def _retailer(plan) -> dict[str, list[tuple]]:
    lives = [o for _, o in plan]
    orders, lines = sr.generate_orders_and_lines(plan)
    name, keyed = _names(orders), seed_deductions.order_names((o[0], o[1], o[3]) for o in orders)
    ships, slines, key = sr.generate_shipments(orders, lives, keyed, None, None)
    receipts = sr.generate_receipt_lines(slines, key, {s[0]: keyed[s[1]] for s in ships})
    price, by_ship, billed, order = _joined(lines, slines, ships)
    left = [s for s in ships if s[6]]            # a load with every size out never leaves, as the seeder's main has it
    here = {s[0] for s in left}
    paid, rem_of, months = sr.generate_remittances(orders, billed, {s[1]: s[2] for s in ships})
    billbacks = sr.generate_deductions(orders, keyed, rem_of, {})
    events, _ = sr.generate_event_deductions(keyed, orders, left, by_ship, [r for r in receipts if r[0] in here], key, price, rem_of, {})
    fines = sr.generate_operational_chargebacks(keyed, orders, left, by_ship, [r for r in receipts if r[0] in here], key, price, {})
    ordered = defaultdict(Counter)
    for l in lines:
        ordered[name[l[0]][0]][l[1]] += 1
    rows = {**{r["retailer_id"]: {ALL_SKUS[0]["sku"]: 1} for r in sr.RETAILERS}, **{a: dict(sorted(n.items())) for a, n in ordered.items()}}
    defects = [r for r in sr.generate_chargebacks(rows) if r[5]]
    audited = [(f"RD-{i:06d}", o[1], o[0], None, "post_audit", None, 10.0, o[3]) for i, o in enumerate(orders, 1)]
    claims = sr.generate_post_audit_claims(audited, seed_deductions.deduction_keys(keyed, [(d[0], d[2], d[4], d[7], d[6]) for d in audited]))
    of = {d[0]: name[d[2]] for d in audited}
    settled, *_ = sr.finalize_remittances(paid, months, [], [])
    pack = sr.generate_pack_records(keyed, orders, ships, {o[0]: sum(ln.placed for ln in p.lines) for o, p in zip(orders, lives)})
    return {"carrier": [(*name[s[1]], s[4]) for s in ships], "ship notice": [(*name[s[1]], s[8], s[9]) for s in ships],
            "fill reason": [(*name[order[l[0]]], *l[1:5]) for l in slines], "receipt": [(*name[order[r[0]]], *r[1:]) for r in receipts],
            "payment format": [(*months[r[0]], r[3]) for r in paid], "payment clarity": [(*months[r[0]], r[7]) for r in paid],
            "payment residual": [(*months[r[0]], r[10]) for r in settled],
            "promo billback": [(*name[d[2]], *d[6:]) for d in billbacks], "event deduction": [(*name[d[2]], d[4], *d[6:]) for d in events],
            "event chargeback": [(r[1], r[0], *r[2:]) for r in fines], "data-defect chargeback": [(r[1], r[0], *r[2:]) for r in defects],
            "post-audit claim": [(*of[c[1]], *c[2:]) for c in claims], "pack record": [(*name[r[0]], *r[2:]) for r in pack]}


def _distributor(plan) -> dict[str, list[tuple]]:
    lives = [o for _, o in plan]
    orders, lines = sdist.generate_orders_and_lines(plan)
    name, keyed = _names(orders), seed_deductions.order_names((o[0], o[1], o[3]) for o in orders)
    ships, slines = sdist.generate_shipments(orders, lives, keyed, None, None)
    price, by_ship, billed, order = _joined(lines, slines, ships)
    due = {o[0]: p.due for o, p in zip(orders, lives)}
    paid, rem_of, months = sdist.generate_remittances(orders, billed, {s[1]: s[2] for s in ships})
    billbacks = sdist.generate_deductions(orders, keyed, rem_of)
    events = sdist.generate_event_deductions(keyed, orders, ships, by_ship, price, rem_of, due)
    fines = sdist.generate_operational_chargebacks(keyed, orders, ships, by_ship, price, due)
    ordered = defaultdict(set)
    for l in lines:
        ordered[name[l[0]][0]].add(l[1])
    defects = [r for r in sdist.generate_chargebacks({a: sorted(s) for a, s in ordered.items()}) if r[2] in ("damaged", "pricing_error")]
    settled, *_ = sdist.finalize_remittances(paid, months, [], [])
    return {"carrier": [(*name[s[1]], s[4]) for s in ships], "fill reason": [(*name[order[l[0]]], *l[1:5]) for l in slines],
            "payment residual": [(*months[r[0]], r[8]) for r in settled],
            "promo billback": [(*name[d[2]], *d[5:]) for d in billbacks], "event deduction": [(*name[d[2]], *d[4:]) for d in events],
            "event chargeback": [(r[1], r[0], *r[2:]) for r in fines], "data-defect chargeback": [(r[1], r[0], *r[2:]) for r in defects]}


WRITTEN = {"retailer": _retailer, "distributor": _distributor}


@pytest.mark.parametrize("change", CHANGES)
@pytest.mark.parametrize("channel", WRITTEN)
def test_no_other_accounts_rows_move(channel, change):
    days, who = _days(channel), MOVED[channel]
    before = WRITTEN[channel](_plan(days))
    after = WRITTEN[channel](_plan({**days, who: CHANGES[change](days[who])}))
    assert kd.moved_rows(before, after, who) == {}


def _disputes(days, monkeypatch) -> dict[str, list[tuple]]:
    """Every deduction filed on the day it is ready, at its own hours: the filing queue and a year's mean hours are shared on purpose."""
    monkeypatch.setattr(seed_disputes, "file_queue", lambda queue, capacity: [(d, d["ready"]) for d in queue])
    monkeypatch.setattr(seed_disputes, "labor_by_year", lambda filings, hours: {f["id"]: round(f["hours"], 2) for f in filings})
    rows, of = {"retailer": [], "distributor": []}, {}
    for channel, letter in (("retailer", "R"), ("distributor", "D")):
        plan = _plan(days[channel])
        name = seed_deductions.order_names((i, a, o.day) for i, (a, o) in enumerate(plan, 1))
        for i, (account, o) in enumerate(plan, 1):
            d = dict(id=f"{letter}D-{i:06d}", key=f"{name[i]}:short_ship:1", account=account, type="short_ship", amount=100.0, day=o.day, delivered=True,
                     carrier="UPS" if _pick(account, o.day) % 2 else "LTL Freight", sku=o.lines[0].sku)
            if channel == "retailer":
                d.update(asn_sent=True, asn_late=False, pack_ver="scan_verified")
            of[d["id"]] = (account, o.day)
            rows[channel].append(d)
    out = seed_disputes.plan(rows["retailer"], rows["distributor"], realism_bundle.load())
    filed = [r for t in ("raw.retailer_disputes", "raw.distributor_disputes") for r in out[t]]
    dispute = {r[0]: of[r[1]] for r in filed}
    return {"dispute": [(*of[r[1]], *r[2:]) for r in filed], "evidence": [(*dispute[r[0]], *r[1:]) for r in out["raw.retailer_dispute_evidence"]]}


@pytest.mark.parametrize("change", CHANGES)
def test_no_other_accounts_disputes_move(change, monkeypatch):
    """Both channels in one list, as seed_disputes reads them: a retailer's order more moves no distributor's dispute."""
    days, who = {c: _days(c) for c in ACCOUNTS}, MOVED["retailer"]
    after = {**days, "retailer": {**days["retailer"], who: CHANGES[change](days["retailer"][who])}}
    assert kd.moved_rows(_disputes(days, monkeypatch), _disputes(after, monkeypatch), who) == {}


#: every draw behind a wholesale row that is written after its PO stands: {seed: (what it decides, what it is keyed on)}. `order` is
#: seed_deductions.order_names' name (account, day, number that day); `deduction` is deduction_keys', which starts with it.
MECHANISMS = {
    "CARRIER_SEED": ("who carries the load", "order"),
    "ASN_SEED": ("the ship notice sent, late or never", "order"),
    "FULFILLMENT_SEED": ("why the plant shorted a line", "order, size"),
    "RECEIPT_SEED": ("what the dock counts", "order, size"),
    "PACK_SEED": ("the pack record", "order, what is drawn"),
    "BILLBACK_SEED": ("the promo billbacks, their dollars, day and audit flag", "order"),
    "EVENT_DEDUCTION_SEED": ("a deduction for a short, late or miscounted load", "order, event, size"),
    "EVENT_CHARGEBACK_SEED": ("a chargeback for a short, late or damaged load", "order, event, size"),
    "DEFECT_CHARGEBACK_SEED": ("the data-defect chargebacks: how many, then each one", "account, month, its number"),
    "PAYMENT_SEED": ("a payment's format and clarity", "account, month"),
    "REMITTANCE_SEED": ("a payment's residual", "account, month"),
    "CODE_SEED": ("a structural deduction's reason code, a post-audit claim", "deduction"),
    "EVIDENCE_SEED": ("proof, filing delay, outcome, share, close, hours, phone, papers", "deduction, what is drawn"),
    "LOT_STORE_SEED": ("the store a size went to", "order, size"),
}
#: the structural deductions' two streams, by channel: init_rng makes one draw off each, and every row is keyed from that draw, its type, its year
#: and its number (seed_deductions.bucket3; tests/test_bucket3.py)
STRUCTURAL = {"DEDUCTION_SEED": "seed_retailer", "DISTRIBUTOR_SEED": "seed_distributor"}
SEEDERS = ("seed_retailer", "seed_distributor", "seed_deductions", "seed_disputes")


def _keyed_by(module: str) -> set[str]:
    """The seed constants a seeder opens keyed streams on; bucket 3's own, whose first part is its stream's draw, are not constants."""
    tree = ast.parse((ROOT / "generation" / f"{module}.py").read_text(encoding="utf-8"))
    first = [c.args[0] for c in ast.walk(tree) if isinstance(c, ast.Call) and getattr(c.func, "id", None) == "keyed_rng"]
    names = {getattr(a, "id", getattr(a, "attr", "")) for a in first}
    return {n for n in names if n.endswith("_SEED")}


def _opened(module: str) -> list[str]:
    tree = ast.parse((ROOT / "generation" / f"{module}.py").read_text(encoding="utf-8"))
    return [getattr(c.args[0], "attr", getattr(c.args[0], "id", "")) for c in ast.walk(tree)
            if isinstance(c, ast.Call) and getattr(c.func, "id", None) == "init_rng"]


def test_the_structural_streams_are_the_only_ones_not_keyed_from_the_start():
    """A stream init_rng opens on the way to a wholesale row's paperwork is one of these two. STALE_PRICE_SEED's is the price file's, before any order."""
    for seed, module in STRUCTURAL.items():
        assert sorted(set(_opened(module)) - {"STALE_PRICE_SEED"}) == [seed]


def test_a_reason_code_stays_when_another_account_orders_more():
    codes = [f"C{i}" for i in range(9)]
    orders = [(f"RO-{n}", account, "2024-03-01") for n, account in enumerate(["RET-A", "RET-B"] * 20)]
    more = [("RO-new", "RET-A", "2024-03-01"), *orders]

    def coded(plan):
        rows = [(f"RD-{n}", order, "short_ship", "2024-04-01", 100.0 + n) for n, (order, _, _) in enumerate(plan)]
        keys = seed_deductions.deduction_keys(seed_deductions.order_names(plan), rows)
        return {order: seed_deductions.reason_code(keys[i], codes) for i, order, *_ in rows}
    was, now = coded(orders), coded(more)
    others = [o for o, account, _ in orders if account == "RET-B"]
    assert [was[o] for o in others] == [now[o] for o in others]
    assert {was[o] for o in others} != {was[others[0]]}         # the codes do differ, so a shift would show
    assert was != {o: c for o, c in now.items() if o in was}    # RET-A's own later orders of the day do move


def test_the_list_of_draws_is_the_seeders_own():
    assert set().union(*map(_keyed_by, SEEDERS)) | {"LOT_STORE_SEED"} == set(MECHANISMS)
    assert "LOT_STORE_SEED" in _keyed_by("seed_costing")


def _seed_constants() -> dict[str, int]:
    out = {}
    for path in sorted((ROOT / "generation").glob("seed_*.py")):
        names = [t.id for n in ast.parse(path.read_text(encoding="utf-8")).body if isinstance(n, ast.Assign) for target in n.targets
                 for t in (target.elts if isinstance(target, ast.Tuple) else [target])
                 if isinstance(t, ast.Name) and t.id.endswith("_SEED") and t.id != "RUN_SEED"]
        if names:
            module = importlib.import_module(path.stem)
            out.update({f"{path.stem}.{n}": getattr(module, n) for n in names})
    return out


def test_no_two_seed_constants_share_a_number():
    """test_u9_streams reads init_rng's calls. A stream opened by keyed_rng is held here, by its constant."""
    by_number = defaultdict(list)
    for name, seed in _seed_constants().items():
        by_number[seed].append(name)
    assert {n.split(".")[1] for ns in by_number.values() for n in ns} >= set(MECHANISMS)
    assert {s: ns for s, ns in by_number.items() if ns[1:]} == {}


def test_no_stream_is_handed_from_one_mechanism_to_the_next():
    found = [x for path in sorted((ROOT / "generation").glob("*.py")) for x in kd.handed_on(path)]
    assert found == []


def test_the_comparison_sees_a_moved_row_and_refuses_an_empty_one():
    was = {"carrier": [("A", 1, "UPS"), ("B", 1, "UPS")]}
    assert kd.moved_rows(was, {"carrier": [("A", 1, "FedEx"), ("B", 1, "UPS")]}, "A") == {}
    assert kd.moved_rows(was, {"carrier": [("A", 1, "UPS"), ("B", 1, "FedEx")]}, "A") == {"carrier": (1, 1)}
    assert kd.moved_rows(was, {}, "A") == {"carrier": (1, 0)}
    with pytest.raises(ValueError, match="nothing is tested"):
        kd.moved_rows({"carrier": [("A", 1, "UPS")]}, was, "A")


def test_a_stream_handed_on_is_found(tmp_path):
    source = tmp_path / "seed_made_up.py"
    source.write_text("def main():\n    a = init_rng(1)\n    b = init_rng(2)\n    generate_x(a)\n    generate_y(rows, rng=a)\n    generate_z(b)\n",
                      encoding="utf-8")
    assert kd.handed_on(source) == ["seed_made_up.py main: a goes to generate_x, generate_y"]
