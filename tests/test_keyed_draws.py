"""One account's orders move no other account's draws, in either wholesale channel (rule 11; owner, 2026-12-25; ruling 20261226-0500).

A made-up plan of three accounts is put through the seeders' own functions twice: as it is, and with one account's orders moved, one order
added, or an order in a month it had none. Every row written for the other accounts must be the same. No database.
"""
from __future__ import annotations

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
import seed_disputes  # noqa: E402
import seed_distributor as sdist  # noqa: E402
import seed_plant_stockouts  # noqa: E402
import seed_retailer as sr  # noqa: E402
from seed_config import (  # noqa: E402
    ALL_SKUS, FULFILLMENT_SEED, REMITTANCE_SEED, WINDOW_END, WINDOW_START, init_rng,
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
    lives, main = [o for _, o in plan], init_rng(100)
    orders, lines = sr.generate_orders_and_lines(main, plan)
    name = _names(orders)
    ships, slines, key = sr.generate_shipments(main, orders, lives, init_rng(FULFILLMENT_SEED), None, None)
    receipts = sr.generate_receipt_lines(init_rng(FULFILLMENT_SEED + 1), slines, key)
    price, by_ship, billed, order = _joined(lines, slines, ships)
    left = [s for s in ships if s[6]]            # a load with every size out never leaves, as the seeder's main has it
    here = {s[0] for s in left}
    paid, rem_of, months = sr.generate_remittances(main, orders, billed, {s[1]: s[2] for s in ships})
    billbacks = [d for d in sr.generate_deductions(main, orders, rem_of, {}) if d[4] == "promo_billback"]
    events, _ = sr.generate_event_deductions(init_rng(FULFILLMENT_SEED + 4), orders, left, by_ship, [r for r in receipts if r[0] in here], key, price, rem_of, {}, 0)
    fines = sr.generate_operational_chargebacks(init_rng(FULFILLMENT_SEED + 3), orders, left, by_ship, [r for r in receipts if r[0] in here], key, price, {})
    ordered = defaultdict(Counter)
    for l in lines:
        ordered[name[l[0]][0]][l[1]] += 1
    rows = {**{r["retailer_id"]: {ALL_SKUS[0]["sku"]: 1} for r in sr.RETAILERS}, **{a: dict(sorted(n.items())) for a, n in ordered.items()}}
    defects = [r for r in sr.generate_chargebacks(main, rows) if r[5]]
    audited = [(f"RD-{i:06d}", o[1], o[0], None, "post_audit", None, 10.0, o[3]) for i, o in enumerate(orders, 1)]
    claims = sr.generate_post_audit_claims(main, audited)
    of = {d[0]: name[d[2]] for d in audited}
    settled, _, _ = sr.finalize_remittances(init_rng(REMITTANCE_SEED), paid, months, [], [])
    pack = sr.generate_pack_records(main, orders, ships, {o[0]: sum(ln.placed for ln in p.lines) for o, p in zip(orders, lives)})
    return {"carrier": [(*name[s[1]], s[4]) for s in ships], "ship notice": [(*name[s[1]], s[8], s[9]) for s in ships],
            "fill reason": [(*name[order[l[0]]], *l[1:5]) for l in slines], "receipt": [(*name[order[r[0]]], *r[1:]) for r in receipts],
            "payment format": [(*months[r[0]], r[3]) for r in paid], "payment clarity": [(*months[r[0]], r[7]) for r in paid],
            "payment residual": [(*months[r[0]], r[10]) for r in settled],
            "promo billback": [(*name[d[2]], *d[6:]) for d in billbacks], "event deduction": [(*name[d[2]], d[4], *d[6:]) for d in events],
            "event chargeback": [(r[1], r[0], *r[2:]) for r in fines], "data-defect chargeback": [(r[1], r[0], *r[2:]) for r in defects],
            "post-audit claim": [(*of[c[1]], *c[2:]) for c in claims], "pack record": [(*name[r[0]], *r[2:]) for r in pack]}


def _distributor(plan) -> dict[str, list[tuple]]:
    lives, main = [o for _, o in plan], init_rng(200)
    orders, lines = sdist.generate_orders_and_lines(plan)
    name = _names(orders)
    ships, slines = sdist.generate_shipments(main, orders, lives, init_rng(FULFILLMENT_SEED + 10), None, None)
    price, by_ship, billed, order = _joined(lines, slines, ships)
    due = {o[0]: p.due for o, p in zip(orders, lives)}
    paid, rem_of, months = sdist.generate_remittances(main, orders, billed, {s[1]: s[2] for s in ships})
    billbacks = [d for d in sdist.generate_deductions(main, orders, rem_of) if d[4] == "promo_billback"]
    events = sdist.generate_event_deductions(init_rng(FULFILLMENT_SEED + 12), orders, ships, by_ship, price, rem_of, 0, due)
    fines = sdist.generate_operational_chargebacks(init_rng(FULFILLMENT_SEED + 11), orders, ships, by_ship, price, due)
    ordered = defaultdict(set)
    for l in lines:
        ordered[name[l[0]][0]].add(l[1])
    defects = [r for r in sdist.generate_chargebacks(main, {a: sorted(s) for a, s in ordered.items()}) if r[2] in ("damaged", "pricing_error")]
    settled, _, _ = sdist.finalize_remittances(init_rng(REMITTANCE_SEED + 10), paid, months, [], [])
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
        for i, (account, o) in enumerate(_plan(days[channel]), 1):
            d = dict(id=f"{letter}D-{i:06d}", account=account, type="short_ship", amount=100.0, day=o.day, delivered=True,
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
