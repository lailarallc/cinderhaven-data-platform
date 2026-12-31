"""The post-audit claims' own draws (ruling 20261224-1830, section 3) and the pack records' (ruling 20261225-0030, section 9): a claim is drawn on what its
deduction is, a pack record on what its order is, and neither moves the other. Fast tier: no database."""
from __future__ import annotations

import ast
import inspect
from collections import Counter
from datetime import date, timedelta

import pytest

import seed_retailer as sr
from seed_config import init_rng, keyed_rng
from seed_deductions import deduction_keys, order_names


def _row(n: int, day: date | None = None) -> tuple:
    """A post-audit deduction told by `n`: (id, retailer, order, payment, type, code, $, day)."""
    return None, "RET-KROGER", f"RET-KROGER:2023-05-{n % 28 + 1:02d}:{n}", None, "post_audit", None, 900.0 + n, str(day or date(2024, 1, 1) + timedelta(days=n % 300))


ROWS = [_row(n) for n in range(400)]


def _numbered(rows) -> tuple[list[tuple], dict]:
    """(the rows with ids by day and order, as the seeder gives them; their keys)."""
    out = [(f"RD-{i:06d}", *r[1:]) for i, r in enumerate(sorted(rows, key=lambda r: (r[7], r[2])), 1)]
    return out, deduction_keys({r[2]: r[2] for r in rows}, ((d[0], d[2], d[4], d[7], d[6]) for d in out))


def in_turn(deductions, _keys):
    """The claims as they were drawn until ruling 20261224-1830."""
    claims, rng = [], init_rng(100)
    for ded in (d for d in deductions if d[4] == "post_audit"):
        months = rng.choice([6, 12, 18, 24])
        day = date.fromisoformat(ded[7])
        claims.append((f"PAC-{len(claims) + 1:04d}", ded[0], rng.choice(["Naviga", "PRGX", "Retail Solutions Inc", "CoStar Group"]), str(day - timedelta(days=30 * months)),
                       str(day), rng.choice(["pricing", "promotion", "allowance", "new_item", "freight"]), months))
    return claims


def moved(draw, rows) -> int:
    """How many of ROWS' own claims differ once the deductions are `rows`."""
    def said(rows):
        deductions, keys = _numbered(rows)
        order = {d[0]: d[2] for d in deductions}
        return {order[c[1]]: c[2:] for c in draw(deductions, keys)}
    was, now = said(ROWS), said(rows)
    return sum(was[o] != now[o] for o in was if o in now)


def test_a_claim_keeps_its_draws_when_another_joins_or_moves():
    """One deduction more; then one that sits on another order, so that it changes places with its neighbour in the list."""
    joined, elsewhere = [_row(1000, date(2024, 1, 1)), *ROWS], [_row(2000, date(2024, 3, 1)), *ROWS[1:]]
    for rows in (joined, elsewhere):
        assert moved(sr.generate_post_audit_claims, rows) == 0
        assert moved(in_turn, rows) > 20


def test_every_look_back_auditor_and_type_is_as_likely_as_before():
    deductions, keys = _numbered([_row(n) for n in range(6000)])
    claims = sr.generate_post_audit_claims(deductions, keys)
    for column, kinds in ((2, 4), (5, 5), (6, 4)):
        got = Counter(c[column] for c in claims)
        assert len(got) == kinds and all(abs(n / 6000 - 1 / kinds) < 0.03 for n in got.values())


# ---------------------------------------------------------------- the pack records (ruling 20261225-0030, section 9)
#: (account, day placed) of 1,500 made-up orders, in id order
PLACED = [(f"RET-{n % 5}", date(2024, 1, 1) + timedelta(days=n // 5)) for n in range(1500)]


def packed(placed, gone=frozenset()) -> dict:
    """{an order's name: its pack record, less its ids}. `gone`: names of orders that never shipped."""
    orders = [(f"RO-{n:05d}", account, None, str(day), None, 400) for n, (account, day) in enumerate(placed, 1)]
    names = order_names((o[0], o[1], o[3]) for o in orders)
    loads = [(o[0].replace("RO", "RS"), o[0], o[3]) for o in orders if names[o[0]] not in gone]
    return {names[r[0]]: r[2:] for r in sr.generate_pack_records(names, orders, loads, {o[0]: 400 for o in orders})}


def one_run(claims: int):
    """The plant: every record drawn in turn on one run, after three draws thrown away for each post-audit claim, as until this ruling."""
    run = init_rng(100)
    for _ in range(3 * claims):
        run.random()
    return lambda *_key: run


def differ(a: dict, b: dict) -> int:
    return sum(a[name] != b[name] for name in a if name in b)


def test_one_claim_more_changes_no_pack_record(monkeypatch):
    """The records are handed nothing that a claim touches: the seeder makes no draw on its main run once the claims are drawn. The shared run put back, they change."""
    assert "rng" not in inspect.signature(sr.generate_pack_records).parameters
    was = packed(PLACED)
    assert packed(PLACED) == was
    dealt = []
    for claims in (7, 8):
        monkeypatch.setattr(sr, "keyed_rng", one_run(claims))
        dealt.append(packed(PLACED))
    assert differ(*dealt) > len(PLACED) / 2


def _draws_left(source: str) -> list[int]:
    """The lines of main() that hand its run on, once the post-audit claims are drawn."""
    calls = [n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.Call)]
    claims = next(n.lineno for n in calls if getattr(n.func, "id", None) == "generate_post_audit_claims")
    return sorted(n.lineno for n in calls if n.lineno >= claims and (any(getattr(a, "id", None) == "rng" for a in n.args)
                                                                     or getattr(getattr(n.func, "value", None), "id", None) == "rng"))


def test_nothing_after_the_claims_draws_on_the_main_run():
    main = inspect.getsource(sr.main)
    assert _draws_left(main) == []
    assert _draws_left(main.replace("generate_pack_records(names,", "generate_pack_records(rng,"))
    assert _draws_left(main.replace("generate_post_audit_claims(", "rng.random(); generate_post_audit_claims("))


def test_an_order_that_joins_or_is_cancelled_moves_no_other_record(monkeypatch):
    joined = [("RET-NEW", PLACED[0][1]), *PLACED]
    gone = frozenset({"RET-0:2024-01-02:1"})
    was = packed(PLACED)
    assert differ(was, packed(joined)) == 0 == differ(was, packed(PLACED, gone)) and len(packed(PLACED, gone)) == len(was) - 1
    for placed, out in ((joined, frozenset()), (PLACED, gone)):
        monkeypatch.setattr(sr, "keyed_rng", one_run(0))
        was = packed(PLACED)
        monkeypatch.setattr(sr, "keyed_rng", one_run(0))
        assert differ(was, packed(placed, out)) > len(PLACED) / 2


class Forced:
    """A stream whose draw comes out as a mispick, and is drawn all the same."""

    def __init__(self, rng):
        self.rng = rng

    def random(self):
        self.rng.random()
        return 0.0


@pytest.mark.parametrize("apart", [True, False])
def test_a_mispick_moves_no_other_record_and_nothing_else_of_its_own(monkeypatch, apart):
    """`apart` False is the plant: one stream for the whole record, so a mispick's second draw moves the check, the scan and the format after it."""
    def build(forced):
        streams = {}

        def draw(seed, name, what):
            rng = keyed_rng(seed, name, what) if apart else streams.setdefault(name, keyed_rng(seed, name))
            return Forced(rng) if what == "mispick" and name in forced else rng
        monkeypatch.setattr(sr, "keyed_rng", draw)
        return packed(PLACED)
    was = build(())
    right = [name for name, r in was.items() if r[1] == r[2]][:50]
    now = build(set(right))
    assert all(now[name][2] < was[name][2] for name in right)
    assert differ({n: r for n, r in was.items() if n not in right}, now) == 0
    assert any(now[name][3:] != was[name][3:] for name in right) != apart


def test_the_pack_records_keep_their_rates():
    """The mispick's 3%, the scan's 95% and three even kinds of check and format, as typed before the ruling."""
    records = list(packed([(f"RET-{n % 40}", date(2023, 1, 1) + timedelta(days=n // 40)) for n in range(20_000)]).values())
    share = lambda hits: sum(hits) / len(records)  # noqa: E731
    assert share(r[2] < r[1] for r in records) == pytest.approx(0.03, abs=0.005)
    assert share(r[4] for r in records) == pytest.approx(0.95, abs=0.006)
    for column in (3, 5):
        kinds = Counter(r[column] for r in records)
        assert len(kinds) == 3 and all(n / len(records) == pytest.approx(1 / 3, abs=0.014) for n in kinds.values())
