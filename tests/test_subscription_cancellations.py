"""raw.shopify_subscription_cancellations' rows (slice 11a, build a; ruling 20261224-2230): seed_own_site.cancellations on made-up subscriptions, and each
rule of the table on planted faults. The built rows are judged in the database tier."""
from __future__ import annotations

import sys
from datetime import date, timedelta
from pathlib import Path
from random import Random

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generation"))
import seed_own_site as site  # noqa: E402

FAILED, LEFT = "payment failed", "cancelled by customer"
SHARE = 0.30                             # contract: A8.07
SIGMAS = 4
MANY = 6000


def made_up(n=MANY):
    """`n` subscriptions, one in three still running, and their boxes: one a month on the subscription's day, some months two."""
    rng, subs, made = Random(5), [], []
    for i in range(n):
        first, day = rng.randrange(0, 24), rng.randint(1, 28)
        end = None if i % 3 == 0 else first + rng.randint(1, 11)
        s = dict(id=f"SUB-{i:06d}", first=first, end=end, day=day, customer=i + 1, shop=None, started=date(2023 + first // 12, first % 12 + 1, day))
        subs.append(s)
        for m in range(first, 36 if end is None else end):
            made.append(dict(sub=s, day=date(2023 + m // 12, m % 12 + 1, day)))
            if m % 12 == 10:                                                    # November: a second box, to the month's last day
                made.append(dict(sub=s, day=date(2023 + m // 12, m % 12 + 1, rng.randint(day, 30))))
    return subs, [*made, dict(sub=None, day=date(2024, 1, 1))]


def terms(subs, made):
    """{subscription: (its last box, or the day one was last due if that is later, the day the next was due)} for those that ended."""
    last = {}
    for o in made:
        if o["sub"]:
            last[o["sub"]["id"]] = max(o["day"], last.get(o["sub"]["id"], o["day"]))
    due = lambda s, m: date(2023 + m // 12, m % 12 + 1, s["day"])  # noqa: E731
    return {s["id"]: (max(last.get(s["id"], date.min), due(s, s["end"] - 1)), due(s, s["end"])) for s in subs if s["end"] is not None}


def problems(rows, ended) -> set[str]:
    """`rows`: the table's; `ended`: terms(). What is wrong with them."""
    out, by = set(), [r[1] for r in rows]
    if set(by) - set(ended):
        out.add("one for a subscription still running")
    if set(ended) - set(by):
        out.add("one missing")
    if len(set(by)) < len(by):
        out.add("two for one")
    if [r[0] for r in rows] != [f"SCN-{i:06d}" for i in range(1, len(rows) + 1)] or [r[2] for r in rows] != sorted(r[2] for r in rows):
        out.add("not numbered by day")
    for _, sub, day, reason in rows:
        after, due = ended.get(sub, (date.min, date.max))
        when = date.fromisoformat(day)
        if not after < when <= due:
            out.add("outside its last box and the next")
        if reason not in (FAILED, LEFT):
            out.add("a reason no row gives")
        if reason == FAILED and sub in ended and when != due:
            out.add("a payment failed on a day nothing was charged")
    failed = sum(r[3] == FAILED for r in rows)
    if abs(failed - SHARE * len(rows)) > SIGMAS * (SHARE * (1 - SHARE) * len(rows)) ** 0.5:
        out.add("the share of failed payments")
    return out


SUBS, MADE = made_up()
ROWS, ENDED = site.cancellations(SUBS, MADE), terms(SUBS, MADE)


def test_the_rows_pass_every_rule():
    assert problems(ROWS, ENDED) == set() and len(ROWS) == MANY * 2 // 3


def with_row(i, **changes):
    row = dict(zip(site.CANCELLATION_COLUMNS, ROWS[i])) | changes
    return [*ROWS[:i], tuple(row.values()), *ROWS[i + 1:]]


LEAVER = next(i for i, r in enumerate(ROWS) if r[3] == LEFT)
PAYER = next(i for i, r in enumerate(ROWS) if r[3] == FAILED and ENDED[r[1]][0] < date.fromisoformat(r[2]) - timedelta(days=1))


@pytest.mark.parametrize("rows, said", [
    (with_row(0, subscription_id="SUB-000000"), "one for a subscription still running"),
    (ROWS[:-1], "one missing"),
    ([*ROWS, ("SCN-999999", *ROWS[-1][1:])], "two for one"),
    (with_row(LEAVER, cancelled_date=str(ENDED[ROWS[LEAVER][1]][0])), "outside its last box and the next"),
    (with_row(LEAVER, cancelled_date=str(ENDED[ROWS[LEAVER][1]][1] + timedelta(days=1))), "outside its last box and the next"),
    (with_row(LEAVER, reason="found it cheaper"), "a reason no row gives"),
    (with_row(PAYER, cancelled_date=str(date.fromisoformat(ROWS[PAYER][2]) - timedelta(days=1))), "a payment failed on a day nothing was charged"),
    ([(*r[:3], LEFT if r[3] == FAILED else FAILED) for r in ROWS], "the share of failed payments"),
    (with_row(0, cancellation_id="SCN-D00001"), "not numbered by day")])
def test_each_rule_finds_its_fault(rows, said):
    assert said in problems(rows, ENDED)


def test_another_subscription_moves_no_others_day_or_reason():
    more = dict(id="SUB-NEW", first=3, end=5, day=9, customer=MANY + 1, shop=None, started=date(2023, 4, 9))
    got = site.cancellations([more, *SUBS], MADE)
    assert {r[1:] for r in got} - {r[1:] for r in ROWS} == {next(r[1:] for r in got if r[1] == "SUB-NEW")}


def test_a_subscription_with_no_box_in_the_window_ends_in_its_month():
    s = dict(id="SUB-OLD", first=-7, end=1, day=3, customer=1, shop=None, started=date(2022, 6, 3))
    (_, _, day, _), = site.cancellations([s], [])
    assert date(2023, 1, 3) < date.fromisoformat(day) <= date(2023, 2, 3)


@pytest.mark.db
def test_the_built_rows_pass_every_rule(db):
    """A subscription's boxes are due on the day of the month it started."""
    with db.cursor() as cur:
        cur.execute("SELECT cancellation_id, subscription_id, cancelled_date::text, reason FROM raw.shopify_subscription_cancellations ORDER BY 1")
        rows = cur.fetchall()
        cur.execute("""SELECT s.subscription_id, extract(day FROM s.started_date)::int, coalesce(max(o.created_at)::date, DATE '2022-12-31')
            FROM raw.shopify_subscriptions s LEFT JOIN raw.shopify_orders o USING (subscription_id) WHERE s.status = 'cancelled' GROUP BY 1, 2""")
        boxes = {sub: (day, last) for sub, day, last in cur.fetchall()}
    db.rollback()
    ended = {}
    for _, sub, when, _ in rows:
        day, last = boxes.get(sub, (1, date.max))
        when = date.fromisoformat(when)
        due = next(d for d in (when + timedelta(days=k) for k in range(32)) if d.day == day)       # contract: a month and a day
        ended[sub] = (last, due)
    assert set(boxes) == {r[1] for r in rows}, "a cancelled subscription and its row do not match"
    assert problems(rows, ended) == set()
