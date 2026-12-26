"""No account's order moves another's draws (U11; owner, 2026-12-25: "one account can't move another's draws").

A stream keyed by a numbered id passes the seed tests and still leaks: RO-, RS-, RREM- and LOT- numbers are places in a list every account
shares. One test reads the source for such a key. The others add one account's order to a made-up channel, which renumbers the orders after
it, and compare every stream opened for the others' orders, by what those orders are. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import ast
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

GEN = Path(__file__).resolve().parents[1] / "generation"
sys.path.insert(0, str(GEN))
import realism_bundle  # noqa: E402
import seed_assessment as sa  # noqa: E402
import seed_config as c  # noqa: E402
import seed_corruption_pass as cp  # noqa: E402
import seed_deductions as sd  # noqa: E402
import seed_disputes  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_item_setup as setup  # noqa: E402
import seed_lot_errors as lots  # noqa: E402
import seed_over_ship as over  # noqa: E402
import seed_remittance_residual as residual  # noqa: E402

B = realism_bundle.load()
NUMBERED = {"shipment_id", "order_id", "remittance_id", "deduction_id", "chargeback_id", "lot_code", "run_id", "pk"}
#: still keyed by a number: the store a lot goes to, which comes keyed by the order's name with U10's change to main
WAITING = {("seed_costing.py", "LOT_STORE_SEED")}
ACCOUNTS = ("RET-SPROUTS", "RET-WALMART", "RET-REGIONAL")
FIRST = date(2024, 5, 6)
SKUS = [p["sku"] for p in c.ALL_SKUS if p["pack_format"] != "club"][:4]
DAY = timedelta(days=1)


# ---------------------------------------------------------------- the source
def _said(node) -> str | None:
    """The name a key is: a bare name or an attribute. What a name is looked up in (names[order_id]) is the key's own business."""
    return node.id if isinstance(node, ast.Name) else node.attr if isinstance(node, ast.Attribute) else None


def numbered_keys(source: str) -> list[str]:
    """The first argument of every keyed_rng call one of whose keys is a numbered id."""
    return [ast.unparse(call.args[0]) for call in ast.walk(ast.parse(source))
            if isinstance(call, ast.Call) and _said(call.func) == "keyed_rng" and any(_said(a) in NUMBERED for a in call.args[1:])]


def test_no_stream_is_keyed_by_a_number_every_account_shares():
    found = {(p.name, seed) for p in sorted(GEN.glob("*.py")) for seed in numbered_keys(p.read_text(encoding="utf-8"))}
    assert found == WAITING
    assert numbered_keys("keyed_rng(A, load.shipment_id, sku)\nkeyed_rng(B, names[order_id])\nkeyed_rng(C, 'x', order_id)") == ["A", "C"]


# ---------------------------------------------------------------- one account's order more
def _orders(more: bool) -> list[tuple]:
    """(account, day) in date order, three accounts and sixty days. `more`: one of the first account's on the first day, ahead of every other."""
    rows = [(a, FIRST + i * DAY) for i in range(60) for a in ACCOUNTS]
    return [(ACCOUNTS[0], FIRST - 5 * DAY)] + rows if more else rows


def _channel(more: bool, named) -> SimpleNamespace:
    """The channel's rows, numbered as the writers number them. `named`: what makes the orders' names."""
    placed = [(f"RO-{n:06d}", a, None, str(d)) for n, (a, d) in enumerate(_orders(more), 1)]
    price = {(o[0], s): c.wholesale_price(o[1], s, date.fromisoformat(o[3])) for o in placed for s in SKUS}
    ships = [(f"RS-{n:06d}", o[0], str(date.fromisoformat(o[3]) + 2 * DAY), str(date.fromisoformat(o[3]) + 5 * DAY)) for n, o in enumerate(placed, 1)]
    lines = {s[0]: [(sku, 48, 48 if i else 24) for i, sku in enumerate(SKUS)] for s in ships}
    names = named((o[0], o[1], o[3]) for o in placed)
    return SimpleNamespace(orders=placed, price=price, ships=ships, lines=lines, names=names,
                           loads=sa.loads(ships, lines, {o[0]: (o[1], 2) for o in placed}, price, names))


def _streams(monkeypatch, more: bool, named=sd.order_names) -> tuple[Counter, dict]:
    """(every stream U11's writers open on the channel, {order name: the charges its load drew})."""
    got, real = Counter(), c.keyed_rng

    def watch(*key):
        got[key] += 1
        return real(*key)
    with monkeypatch.context() as m:
        for module in (sa, setup, lots, over, seed_disputes, residual, inj):
            m.setattr(module, "keyed_rng", watch)
        m.setattr(sd, "order_names", named)
        m.setattr(over, "order_names", named)
        w = _channel(more, named)
        failed = {s[0] for s in w.ships}
        fines = sa.late_fines(w.loads, B) + sa.notice_fines(w.loads, failed, B)
        claims = sa.short_pays(w.loads) + sa.damages(w.loads, B) + sa.miscounts(w.loads, "retailer", B)
        rows = [(o[0], sku, 48, w.price[o[0], sku], 0.0) for o in w.orders for sku in SKUS]
        sa.wrong_tiers(w.orders, rows)
        sa.stale_files(w.loads, {o[0]: date.fromisoformat(o[3]) for o in w.orders}, B)
        sa.overbills(w.loads, {(x.order_id, SKUS[1]): (1.0, 2.0) for x in w.loads}, {o[0]: date.fromisoformat(o[3]) for o in w.orders})
        sa.short_dated(w.loads, {(x.order_id, SKUS[1]): [(x.arrived - 400 * DAY, x.arrived + DAY, 48)] for x in w.loads}, B)
        wrong = {(a, SKUS[1]): inj.SetupError(a, SKUS[1], FIRST - 30 * DAY, ("dimensions",), FIRST + 300 * DAY) for a in ACCOUNTS}
        labels = setup.charges(wrong, {o[0]: o[1] for o in w.orders}, w.ships, w.lines, B, w.names)
        m.setattr(lots, "active", lambda: True)
        m.setattr(lots, "_settled", lambda: None)
        m.setattr(lots, "_FROM", {(x.order_id, SKUS[2]): SimpleNamespace(completed=x.shipped) for x in w.loads})
        m.setattr(lots, "_CHARGED", {})
        lots.charges(w.loads, set(), B)
        over.draw(over.candidates([(o[1], o[0], SimpleNamespace(cancel=None, day=date.fromisoformat(o[3]), ship=x.shipped, arrives=x.arrived,
                                                                lines=[SimpleNamespace(sku=SKUS[1], cancelled=False, current=48, price=500)]))
                                   for o, x in zip(w.orders, w.loads)], B), _Waits())
        for x in w.loads:
            seed_disputes.proof_of(w.names[x.order_id], "UPS", True)
        errors = [sa.fine_error(f.reason, f.load.shipment_id, f.amount, f.load.shipped, f.load.arrived, name=f.load.drawn_on) for f in fines]
        inj.draw(errors)
        out = {}
        for x in [(f.load.order_id, (f.reason, f.amount)) for f in fines] + [(k.load.order_id, (k.reason, k.sku, k.units, k.amount, k.day)) for k in claims] \
                + [(k.order_id, (k.sku, k.amount)) for k in labels]:
            out.setdefault(w.names[x[0]], []).append(x[1])
    return got, out


class _Waits:
    """The two numbers the vendored bundle does not hold yet, made up."""
    def constant(self, _part, name):
        return {over.SHOP: 7, over.PARTNER: 9} if name == over.WAIT else B.constant(_part, name)


def _others(streams: Counter) -> Counter:
    return Counter({k: n for k, n in streams.items() if not any(str(x).startswith(ACCOUNTS[0]) for x in k)})


def by_number(orders) -> dict[str, str]:
    """The leak: an order named by its number."""
    return {o: f"{account}:{o}" for o, account, _ in orders}


def test_an_order_more_opens_no_other_stream_for_another_accounts_orders(monkeypatch):
    (was, drew), (now, drawn) = (_streams(monkeypatch, more) for more in (False, True))
    seeds = {k[0] for k in was}
    assert seeds >= {c.ASSESSMENT_SEED, c.SETUP_CHARGE_SEED, over.OVER_SHIP_SEED, c.PROOF_SEED, c.INJECTION_SEED, lots.LOT_ERROR_SEED}
    kinds = {k[1] for k in was if k[0] == c.ASSESSMENT_SEED}
    assert kinds >= {sa.LATE, sa.NOTICE, sa.SHORT, sa.DAMAGE, sa.MISCOUNT, sa.SHORT_DATED, sa.WRONG_TIER, sa.STALE_FILE, "overbill", "who"}
    assert _others(was) == _others(now) and not was - now
    mine = lambda d: {k: v for k, v in d.items() if not k.startswith(ACCOUNTS[0])}  # noqa: E731
    assert mine(drew) and mine(drew) == mine(drawn)


def test_a_number_for_a_name_is_caught(monkeypatch):
    was, now = (_streams(monkeypatch, more, by_number)[0] for more in (False, True))
    assert _others(was) != _others(now)


def test_a_payments_draw_is_its_account_and_month():
    pay = lambda i: residual.lumps([(i, "RET-KROGER", "2024-03-01", 10_000.0)], [("k", "RET-KROGER", i, "short_ship", 900.0, "2024-03-20")], [], B)[0][i]  # noqa: E731
    assert pay("RREM-0004") == pay("RREM-0005")
    assert len({residual.drawn(a, m, 10_000.0) for a in ACCOUNTS for m in ("2024-03-01", "2024-04-01")}) > 3


@pytest.mark.parametrize("numbers", [lambda i: i, lambda i: i + 7])
def test_a_lots_damage_does_not_turn_on_its_number(numbers):
    """Another size's run more shifts every later lot's code."""
    made = [{"lot_code": f"LOT-{numbers(i):05d}", "sku": SKUS[i % 4], "produced_date": FIRST + (i // 4) * DAY, "expiry_date": FIRST + 500 * DAY} for i in range(4000)]
    hit = lambda rows: {(r["sku"], r["produced_date"]) for r in rows if r["lot_code"] in {m[5] for m in cp.mutations(cp.COPACKER_LOTS, cp.DAMAGES[cp.COPACKER_LOTS], rows)}}  # noqa: E731
    assert hit(made) and hit(made) == hit([dict(r, lot_code=f"LOT-{i:05d}") for i, r in enumerate(made)])
