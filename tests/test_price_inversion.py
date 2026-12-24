"""generation/seed_price_inversion.py on a made-up month of the own site: disaster 2's orders, its ledger entry and its switch. No database."""
from __future__ import annotations

import copy
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from random import Random

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "generation"))
import channel_inversion as ci  # noqa: E402
import seed_all  # noqa: E402
import seed_config as c  # noqa: E402
import seed_error_injection as inj  # noqa: E402
import seed_map_policy  # noqa: E402
import seed_own_site as site  # noqa: E402
import seed_price_inversion as p  # noqa: E402

B = p.realism_bundle.load()
SPENT = range(2600, 2620)                # run seeds already used up; a script has no world behind it
JARS = [x["sku"] for x in c.ALL_SKUS if (x["kind"], x["size_index"]) == ("sauce", 0)][:6]


@pytest.fixture(autouse=True)
def on(monkeypatch):
    monkeypatch.setattr(p, "INVERSION_ON", True)
    monkeypatch.delenv(inj.WORLD_VAR, raising=False)


def order(i, day, email, **changes):
    basket = {JARS[i % 6]: 1 + i % 4, JARS[(i + 1) % 6]: 2}
    listed = site.listed(basket, p.PRICES)
    return {**dict(order_id=f"SO-{i:07d}", number=i, at=datetime(day.year, day.month, day.day, 12, i % 60), email=email, state="OH", subtotal=listed,
                   shipping=0, total=listed, code=None, discount=0, first=False, subscription=None, status="paid", card="visa", network="visa",
                   shipped=900, fee=100, lines=[(s, q, p.PRICES[s]) for s, q in sorted(basket.items())]), **changes}


def shop(n):
    return f"{n:012x}@{c.DTC_SHOPS[n]}.example"


def plan():
    """Eight shops, five of them free of orders once the code's first window opens, and 300 other buyers' orders."""
    rng = Random(3)
    out = [order(i, date(2025, 1, 2) + timedelta(days=rng.randrange(330)), f"{i:012x}@mail.example") for i in range(300)]
    held = {0: 1, 1: 5, 2: 3, 3: 2, 4: 1, 5: 1, 6: 4, 7: 2}
    for n, count in held.items():
        out += [order(1000 + 10 * n + k, date(2023, 5, 1) + timedelta(days=40 * k), shop(n)) for k in range(count)]
    out += [order(2000 + n, date(2025, 9, 1), shop(n)) for n in (0, 4, 7)]                        # these three still buy for themselves
    out.sort(key=lambda o: o["at"])
    for number, o in enumerate(out, site.FIRST_NUMBER):
        o["order_id"], o["number"] = f"SO-{number:07d}", number
    return out


def read(orders):
    """(channel_inversion's rows, the shops and the days they moved, the policy's flags)."""
    code = [o for o in orders if o["code"] == p.CODE]
    slots = p.script()
    who = {o["at"]: o["email"] for o in code}
    moved = {who[s.resale[0]]: s.moved for s in slots}
    rows = [dict(order_id=o["order_id"], email=o["email"], day=o["at"].date(), code=o["code"], subtotal=o["subtotal"], lines=[(s, q) for s, q, _ in o["lines"]])
            for o in orders if not o["email"].endswith("@mail.example") or o["code"]]
    lines = [(o["order_id"], s, o["at"].date(), site.paid(q, price, p.OFF if o["code"] else 0) // q) for o in orders for s, q, price in o["lines"]]
    flags = {(v[2], v[3]) for v in seed_map_policy.breaches(lines, seed_map_policy.policy())[1]}
    return rows, moved, flags


@pytest.fixture(params=SPENT)
def seeded(request, monkeypatch):
    monkeypatch.setattr(c, "RUN_SEED", request.param)


def test_the_shops_on_the_site_are_the_owners_four_choices(seeded):
    assert ci.site_problems(*read(p.own_site(B, plan()))) == []


def test_the_script_is_the_answers_and_the_specs_days():
    s = p.SCRIPTED
    assert (s.windows, s.code_ends, s.before, s.before_on_code, s.resale_orders) == (ci.WINDOWS, ci.CODE_ENDS, ci.BEFORE, ci.BEFORE_ON_CODE, ci.RESALE)
    assert (s.moved, s.called, s.complaint) == (ci.MOVED, ci.CALLED, ci.COMPLAINT) and s.resale_cases * p.CASE[JARS[0]] == ci.JARS
    assert p.SHOPS == ci.SHOPS and p.FLOOR == ci.LANDED[1] and site.paid(1, p.PRICES[JARS[0]], p.OFF) < p.FLOOR


def test_the_shops_move_on_the_scripts_days(seeded):
    first, *others = p.script()
    assert first.moved == ci.MOVED and len(others) == ci.SHOPS - 1
    assert all(ci.CALLED < s.moved <= ci.LAST_MOVED and s.moved.isoweekday() <= 5 for s in others)
    for s in p.script():
        assert len(set(s.sizes)) == p.FIRST_CASES and len(s.resale) == ci.RESALE and all(at.date() > s.moved for at in s.resale)


def test_the_site_without_the_code_is_the_site_without_the_disaster(seeded):
    """No plan order moves a cent, a line or a day. Its number does, and at most two change their buyer."""
    before, after = plan(), p.own_site(B, plan())
    kept = [o for o in after if o["code"] != p.CODE]
    same = lambda o: {k: v for k, v in o.items() if k not in ("order_id", "number", "email", "state")}  # noqa: E731
    assert [same(o) for o in kept] == [same(o) for o in before]
    assert sum(a["email"] != b["email"] for a, b in zip(kept, before)) <= 2
    assert len(after) - len(kept) == ci.BEFORE_ON_CODE + ci.SHOPS * ci.RESALE
    assert [o["number"] for o in after] == list(range(site.FIRST_NUMBER, site.FIRST_NUMBER + len(after))) and [o["at"] for o in after] == sorted(o["at"] for o in after)
    for o in after:
        assert o["order_id"] == f"SO-{o['number']:07d}" and o["total"] == o["subtotal"] + o["shipping"]
        assert o["subtotal"] + o["discount"] == sum(q * price for _, q, price in o["lines"])


def _code_order(rows):
    return next(o for o in rows if o["code"] == p.CODE and o["day"] > ci.MOVED)


def _more(rows, **changes):
    rows.append({**copy.deepcopy(_code_order(rows)), "order_id": "SO-X", **changes})


FAULTS = {
    "a day outside the windows": (lambda r, m, f: _code_order(r).update(day=date(2025, 5, 2)), "a day it does not work"),
    "another shop on the code": (lambda r, m, f: _more(r, email=shop(0)), "three shops alone"),
    "a flag missing": (lambda r, m, f: f.pop(), "the flags"),
    "a flag on an ordinary order": (lambda r, m, f: f.add(("SO-0", "A")), "the flags"),
    "a fifth order before": (lambda r, m, f: _more(r, email=min(m, key=m.get), day=date(2025, 2, 3), code=None), "are not the four"),
    "one more order of its own": (lambda r, m, f: _more(r, day=date(2025, 9, 3), code=None), "code alone"),
    "a case short": (lambda r, m, f: _code_order(r)["lines"].pop(), "jars at its dollars"),
}


@pytest.mark.parametrize("name", FAULTS)
def test_each_site_rule_finds_its_fault(name):
    rows, moved, flags = read(p.own_site(B, plan()))
    FAULTS[name][0](rows, moved, flags)
    assert any(FAULTS[name][1] in x for x in ci.site_problems(rows, moved, flags))


def test_too_few_shops_is_refused():
    with pytest.raises(ValueError, match="fewer shops"):
        p.own_site(B, [o for o in plan() if o["email"] in (shop(1), shop(2)) or "@mail." in o["email"]])


# ---------------------------------------------------------------- the ledger's entry
RESALE = [p.Resale(f"SO-{i}", 406.91, 400.15) for i in range(6)]


def entry(accounts=(("SA-9", ci.MOVED), ("SA-10", date(2025, 4, 22)), ("SA-11", date(2025, 5, 6)))):
    return p.error(B, accounts, "SA-1", RESALE, ["MPV-00001", "MPV-00002"])


def test_the_entry_is_one_error_the_frame_takes_and_the_checker_passes(monkeypatch):
    monkeypatch.setattr(inj, "STREAMS", ("mixed", p.STREAM))
    from test_error_injection import many
    n = entry()
    fate = inj.draw([*many(400, stream="mixed"), n.error])[-1]
    (fate, rows), = p.settle(None, [(n, fate)])
    inj.check_planted(n.error, fate, rows)
    assert (fate.detected, fate.detected_by, fate.resolution, fate.never_detected) == (ci.CALLED, "consumer", "corrected_after_consequence", False)
    assert (fate.preventable_by, fate.cost_if_caught) == (ci.CONTROL, c.A612_CAUGHT["pricing_at_order"])
    w = ci.World(entries=[dict(row_class="injected_error", actor=n.error.actor, error_type=n.error.error_type, cost_borne_by=n.error.cost_borne_by,
                               preventable_by=fate.preventable_by, cost_if_caught=fate.cost_if_caught, benchmark_detection_rate=fate.benchmark_detection_rate,
                               occurred_date=n.error.occurred, detected_date=fate.detected, never_detected=fate.never_detected,
                               detected_by=fate.detected_by, expected_cost=n.error.cost)])
    said = ci.problems(w, {}, {}, c.A612_CAUGHT["pricing_at_order"], B.constant("group10_floors", "A613_RATE")[ci.CONTROL], c.A630_DETECTED_BY)
    assert not [x for x in said if "entry" in x]


def test_its_dollars_are_the_three_parts_and_none_is_typed():
    n = entry()
    by = {(q.table, *q.key.values()): q for q in n.consequences}
    assert sum(round(100 * q.amount) for q in n.consequences) == round(100 * n.error.cost)
    assert all(by["raw.shopify_orders", r.order_id].amount == pytest.approx(r.wholesale - r.kept) for r in RESALE)
    lost = {who: by["raw.small_accounts", who] for who in ("SA-9", "SA-10", "SA-11", "SA-1")}
    assert all(q.not_in_raw == p.NEVER_PLACED for q in lost.values())
    days = {who: (inj.LEDGER_END - since).days + 1 for who, since in (("SA-9", ci.CALLED), ("SA-10", date(2025, 4, 22)), ("SA-11", date(2025, 5, 6)), ("SA-1", ci.COMPLAINT))}
    rate = {who: lost[who].amount / days[who] for who in lost}
    assert max(rate.values()) == pytest.approx(min(rate.values()), rel=1e-3)                       # A11.04's year, by the day
    assert rate["SA-9"] * 365 < 4 * 450                                                            # contract: A11.04, a year's orders at its size
    assert by["raw.map_violations", "MPV-00001"].amount == 0


# ---------------------------------------------------------------- the switch
def test_it_ships_off_and_its_tables_still_wait_for_their_writer(capsys, monkeypatch):
    text = (ROOT / "generation" / "seed_price_inversion.py").read_text(encoding="utf-8")
    assert "\nINVERSION_ON = False\n" in text
    monkeypatch.setattr(p, "INVERSION_ON", False)
    monkeypatch.setattr(p.psycopg2, "connect", lambda *_a, **_k: pytest.fail("it opened a connection"))
    p.main()
    assert "nothing written" in capsys.readouterr().out
    assert (p.active(), p.converted(None), p.named(None)) == (False, [], [])
    assert {"raw.map_policy", "raw.map_price_monitor", "raw.map_violations", "raw.marketplace_events"} <= set(seed_all.AWAITING_WRITER)


def test_the_world_with_no_errors_has_no_disaster(monkeypatch):
    monkeypatch.setenv(inj.WORLD_VAR, "pre_injection")
    assert (p.active(), p.converted(None), p.named(None)) == (False, [], [])
