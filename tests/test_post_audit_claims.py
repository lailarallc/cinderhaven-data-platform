"""The post-audit claims' own draws (ruling 20261224-1830, section 3): a claim is drawn on what its deduction is, and the pack records that follow on the
same stream do not move. Fast tier: no database."""
from __future__ import annotations

from collections import Counter
from datetime import date, timedelta

import seed_retailer as sr
from seed_config import init_rng
from seed_deductions import deduction_keys


def _row(n: int, day: date | None = None) -> tuple:
    """A post-audit deduction told by `n`: (id, retailer, order, payment, type, code, $, day)."""
    return None, "RET-KROGER", f"RET-KROGER:2023-05-{n % 28 + 1:02d}:{n}", None, "post_audit", None, 900.0 + n, str(day or date(2024, 1, 1) + timedelta(days=n % 300))


ROWS = [_row(n) for n in range(400)]


def _numbered(rows) -> tuple[list[tuple], dict]:
    """(the rows with ids by day and order, as the seeder gives them; their keys)."""
    out = [(f"RD-{i:06d}", *r[1:]) for i, r in enumerate(sorted(rows, key=lambda r: (r[7], r[2])), 1)]
    return out, deduction_keys({r[2]: r[2] for r in rows}, ((d[0], d[2], d[4], d[7], d[6]) for d in out))


def in_turn(rng, deductions, _keys):
    """The claims as they were drawn until ruling 20261224-1830."""
    claims = []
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
        return {order[c[1]]: c[2:] for c in draw(init_rng(100), deductions, keys)}
    was, now = said(ROWS), said(rows)
    return sum(was[o] != now[o] for o in was if o in now)


def test_a_claim_keeps_its_draws_when_another_joins_or_moves():
    """One deduction more; then one that sits on another order, so that it changes places with its neighbour in the list."""
    joined, elsewhere = [_row(1000, date(2024, 1, 1)), *ROWS], [_row(2000, date(2024, 3, 1)), *ROWS[1:]]
    for rows in (joined, elsewhere):
        assert moved(sr.generate_post_audit_claims, rows) == 0
        assert moved(in_turn, rows) > 20


def test_the_pack_records_stream_is_left_where_it_was():
    deductions, keys = _numbered(ROWS)
    new, old, kept = init_rng(100), init_rng(100), init_rng(100)
    sr.generate_post_audit_claims(new, deductions, keys)
    in_turn(old, deductions, keys)
    assert new.getstate() == old.getstate() != kept.getstate()              # the third is a build that threw no draw away


def test_every_look_back_auditor_and_type_is_as_likely_as_before():
    deductions, keys = _numbered([_row(n) for n in range(6000)])
    claims = sr.generate_post_audit_claims(init_rng(100), deductions, keys)
    for column, kinds in ((2, 4), (5, 5), (6, 4)):
        got = Counter(c[column] for c in claims)
        assert len(got) == kinds and all(abs(n / 6000 - 1 / kinds) < 0.03 for n in got.values())
