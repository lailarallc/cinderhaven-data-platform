"""What a deduction's draws are keyed on (ruling 20261225-0030): its order, type, day and rank among the rows alike in those, never its dollars and
never its id. Each case has a planted key that fails it. test_bucket3's made-up channel; no database."""
from __future__ import annotations

from collections import Counter, defaultdict
from datetime import date

import pytest

import po_world
import realism_bundle
import seed_assessment as sa
import seed_config as sc
import seed_deduction_types as types
import seed_deductions as sd
import seed_disputes
import seed_error_injection as inj
import seed_retailer as sr
from seed_ladder import cents
from test_bucket3 import B, BASE, TAKEN, USED, named

ORDERS = named()
NAMES = {o[0]: o[4] for o in ORDERS}
MORE = 1.00015                                  # a year's gross up by 0.015%: every row keeps its order, type and day


def rows(factor: float = 1.0) -> list[tuple]:
    """[(its number in the list, order, type, dollars, day)] of the made-up channel's pool-sized rows, each year's pool times `factor`."""
    out = sd.bucket3(sc.init_rng(7), ORDERS, TAKEN, USED, {y: v * factor for y, v in BASE.items()}, B)
    alike = Counter()
    numbered = []
    for o, k, a, d in sorted(out, key=lambda r: (r[3], r[0], r[1], -r[2])):
        alike[o, k, d] += 1
        numbered.append(((o, k, d, alike[o, k, d]), o, k, a, d))
    return numbered


@pytest.fixture(scope="module")
def pool():
    return rows()


def with_ids(rows) -> tuple[list[tuple], dict]:
    """([(id, order, type, day, dollars)] as the seeders number them: by day, order, type and dollars; {id: which row it is})."""
    ranked = sorted(rows, key=lambda r: (r[4], r[1], r[2], r[3]))
    return [(f"RD-{n:06d}", o, k, d, a) for n, (_, o, k, a, d) in enumerate(ranked, 1)], {f"RD-{n:06d}": r[0] for n, r in enumerate(ranked, 1)}


def keyed(rows, keys=sd.deduction_keys) -> dict:
    """{which row: its key}."""
    written, which = with_ids(rows)
    return {which[i]: key for i, key in keys(NAMES, written).items()}


# ---------------------------------------------------------------- the planted keys
def by_cents(names, written):
    """The key until this ruling: the whole cents in it."""
    seen, out = Counter(), {}
    for i, order, kind, day, dollars in written:
        what = f"{names[order]}:{kind}:{day}:{cents(dollars)}"
        seen[what] += 1
        out[i] = f"{what}:{seen[what]}"
    return out


def by_place(names, written):
    """The row's place in its type's year, the largest first."""
    lists, out = defaultdict(list), {}
    for i, _, kind, day, dollars in written:
        lists[kind, day.year].append((-cents(dollars), i))
    for (kind, year), mine in lists.items():
        out |= {i: f"{kind}:{year}:{n}" for n, (_, i) in enumerate(sorted(mine))}
    return out


def by_neighbours(names, written):
    """The rank counted over the order's day whatever the type."""
    seen, out = Counter(), {}
    for i, order, kind, day, _ in written:
        seen[order, day] += 1
        out[i] = f"{names[order]}:{kind}:{day}:{seen[order, day]}"
    return out


def by_id_order(names, written):
    """The rank by id."""
    seen, out = Counter(), {}
    for i, order, kind, day, _ in written:
        what = f"{names[order]}:{kind}:{day}"
        seen[what] += 1
        out[i] = f"{what}:{seen[what]}"
    return out


def changed(a: dict, b: dict) -> set:
    """The rows of both whose key differs."""
    return {r for r in a if r in b and a[r] != b[r]}


# ---------------------------------------------------------------- the key
def test_every_deduction_has_a_key_of_its_own(pool):
    keys = keyed(pool)
    assert len(set(keys.values())) == len(pool)
    twins = [r for r in keys if r[-1] > 1]
    assert twins and all(key.endswith(f":{which[-1]}") for which, key in keys.items())            # largest first, as `rows` numbers them


def test_a_pool_that_moves_by_cents_changes_no_key(pool):
    more = rows(MORE)
    assert {r[0] for r in more} == {r[0] for r in pool} and sum(a[3] != b[3] for a, b in zip(pool, more)) > len(pool) / 2
    assert not changed(keyed(pool), keyed(more))
    assert len(changed(keyed(pool, by_cents), keyed(more, by_cents))) > len(pool) / 2


def _one(pool, twin: bool):
    """A row early in the list that has a twin, or has none."""
    many = Counter(r[0][:3] for r in pool)
    return next(r for r in pool if (many[r[0][:3]] > 1) == twin)


def test_one_row_more_on_another_order_changes_no_key(pool):
    one = _one(pool, twin=False)
    free = next(o[0] for o in ORDERS if (o[0], one[2], one[4]) not in {r[0][:3] for r in pool})
    more = [*pool, ("new", free, one[2], one[3] + 1, one[4])]
    assert not changed(keyed(pool), keyed(more))
    assert changed(keyed(pool, by_place), keyed(more, by_place))


@pytest.mark.parametrize("how", ["joins", "goes"])
def test_a_row_that_joins_or_goes_touches_only_the_rows_alike(pool, how):
    """The largest of the rows alike joins, or goes: they alone take another rank. A smaller one that joins touches none."""
    first = _one(pool, twin=True)
    order, kind, day = first[0][:3]
    other = ("other type", order, "slotting", 1.0, day)                                            # the order's own, that day, of another type
    pool = [*pool, other]
    after = [*pool, ("new", order, kind, 10 * max(r[3] for r in pool), day)] if how == "joins" else [r for r in pool if r[0] != (order, kind, day, 1)]
    touched = changed(keyed(pool), keyed(after))
    assert touched == {r[0] for r in after if r[0][:3] == (order, kind, day)}
    assert "other type" in changed(keyed(pool, by_neighbours), keyed(after, by_neighbours))
    if how == "joins":
        assert not changed(keyed(pool), keyed([*pool, ("new", order, kind, 0.01, day)]))


def test_a_row_on_another_order_changes_its_own_key_alone(pool):
    one = _one(pool, twin=False)
    free = next(o[0] for o in reversed(ORDERS) if (o[0], one[2], one[4]) not in {r[0][:3] for r in pool})
    after = [(r[0], free, *r[2:]) if r is one else r for r in pool]
    assert changed(keyed(pool), keyed(after)) == {one[0]}
    on_the_id = lambda _names, written: {i: i for i, *_ in written}  # noqa: E731
    assert len(changed(keyed(pool, on_the_id), keyed(after, on_the_id))) > 1


def test_twins_of_different_size_keep_their_rank_whatever_their_ids():
    """A resize keeps the larger one larger. Their ids change places when one is written by another step, and a rank by id would follow them."""
    names, day = {"O1": "RET-A:2024-01-02:1"}, date(2024, 2, 1)
    write = lambda small, large, factor: [(i, "O1", "other", day, a) for i, a in sorted(((small, 50.0 * factor), (large, 900.0 * factor)))]  # noqa: E731
    size = lambda written, keys: {("large" if a > 500 else "small"): keys(names, written)[i] for i, *_, a in written}  # noqa: E731
    was, now = write("RD-1", "RD-2", 1.0), write("RD-2", "RD-1", 1.1)
    assert size(was, sd.deduction_keys) == size(now, sd.deduction_keys) == {"large": "RET-A:2024-01-02:1:other:2024-02-01:1", "small": "RET-A:2024-01-02:1:other:2024-02-01:2"}
    assert size(was, by_id_order) != size(now, by_id_order)


def test_rows_equal_to_the_cent_keep_the_order_they_come_in():
    names, day = {"O1": "RET-A:2024-01-02:1"}, date(2024, 2, 1)
    keys = sd.deduction_keys(names, [(i, "O1", "other", day, 50.0) for i in ("RD-1", "RD-2", "RD-3")])
    assert [k.rsplit(":", 1)[1] for k in keys.values()] == ["1", "2", "3"]


# ---------------------------------------------------------------- what reads it
def asked(rows, monkeypatch, keys=sd.deduction_keys) -> Counter:
    """Every stream the readers open for these rows: the disputes, the types that came later, the reason codes, the post-audit claims and what becomes of a
    partner's own error."""
    got, real, bundle = Counter(), sc.keyed_rng, realism_bundle.load()
    written, which = with_ids(rows)
    key = keys(NAMES, written)
    account = "RET-WALMART"

    def watch(*what):
        got[what] += 1
        return real(*what)
    with monkeypatch.context() as m:
        for module in (seed_disputes, types, sd, sr, inj):
            m.setattr(module, "keyed_rng", watch)
        seed_disputes.plan([dict(id=i, key=key[i], account=account, type=k, amount=a, day=d, delivered=True, carrier="UPS", shipment=f"S {o}", invalid=False,
                                 sku=sc.ALL_SKUS[0]["sku"], asn_sent=True, asn_late=False, pack_ver="scan_verified") for i, o, k, d, a in written if k != "slotting"], [], bundle)
        types.plan([(i, account, k, a, d) for i, _, k, d, a in written], bundle, key)
        for i, *_ in written:
            sd.reason_code(key[i], ["A", "B"])
        sr.generate_post_audit_claims(sc.init_rng(100), [(i, account, o, None, k, None, a, str(d)) for i, o, k, d, a in written], key)
        inj.draw([sa.deduction_error(i, "retailer", "retailer", k, d, None, None, o, a, key=key[i]).error for i, o, k, d, a in written if k != "slotting"][:300])
    return got


def test_no_reader_opens_another_stream_when_the_dollars_or_the_ids_move(pool, monkeypatch):
    """One batch of rows twice: once as it is, once 0.015% larger with every id shifted by a slotting row on the first day."""
    first = ("first", ORDERS[0][0], "slotting", 1.0, date(2023, 1, 1))
    more = [first, *rows(MORE)]
    here = lambda got: Counter({k: n for k, n in got.items() if NAMES[first[1]] + ":slotting:2023-01-01:1" not in k})  # noqa: E731
    was, now = asked(pool, monkeypatch), here(asked(more, monkeypatch))
    streams = {k[0] for k in was}
    assert streams >= {seed_disputes.EVIDENCE_SEED, types.TYPE_CHANGE_SEED, sd.CODE_SEED, inj.INJECTION_SEED} and any(k[-1] == "claim" for k in was)
    assert was == now
    for bad in (by_cents, lambda _names, written: {i: i for i, *_ in written}):
        assert here(asked(more, monkeypatch, bad)) != asked(pool, monkeypatch, bad)


# ---------------------------------------------------------------- the seeder's keys are raw's
def _codes_asked(monkeypatch, reads=lambda key: key) -> tuple[Counter, dict]:
    """(the keys the retailers' seeder drew its reason codes on, the made-up world it wrote)."""
    got, real = Counter(), sd.reason_code
    with monkeypatch.context() as m:
        m.setattr(sd, "reason_code", lambda key, codes: got.update([reads(key)]) or real(reads(key), codes))
        world = po_world.build(m)
    return got, world


def test_the_keys_read_off_raw_are_the_ones_the_seeder_drew_on(monkeypatch):
    """The seeder has a row's key before it is written; every other reader makes it again from raw."""
    drew, world = _codes_asked(monkeypatch)
    keys = Counter(po_world.keys(world).values())
    assert len(drew) > 1000 and max(drew.values()) == 1 and not drew - keys
    own, world = _codes_asked(monkeypatch, lambda key: key.rsplit(":", 1)[0])                      # a reader that makes its own, with no rank
    assert own - Counter(po_world.keys(world).values())
