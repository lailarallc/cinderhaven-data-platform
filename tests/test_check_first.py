"""docs/sizing/check_first.py on made-up worlds: the clerk's rules, what the check reads, the same luck under both plans, and what may stop the run.
Each rule has a broken version that must go red. No database and no built world."""
from __future__ import annotations

import copy
import inspect
import json
import pickle
import re
import sys
from dataclasses import replace
from datetime import date, timedelta
from fractions import Fraction
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "docs" / "sizing"), str(ROOT / "tests"), str(ROOT / "generation")]
import check_first as cf  # noqa: E402
import seed_case_pack as pack  # noqa: E402
import seed_config as sc  # noqa: E402
import seed_deductions  # noqa: E402
import seed_disputes as sd  # noqa: E402

EACH = Fraction(3, 2)
MON = date(2024, 5, 6)
NEVER = lambda i: False  # noqa: E731


def _pile(*rows):
    """(name, dollars, ready) to the clerk's own five fields."""
    return [(n, f"K-{n}", r[2] if len(r) > 2 else ready, dollars, ready) for n, dollars, ready, *r in [(a, b, c, *d) for a, b, c, *d in rows]]


def _days(n, hours, start=MON):
    out, d = {}, start
    while len(out) < n:
        if d.weekday() < 5:
            out[d] = Fraction(str(hours))
        d += timedelta(days=1)
    return out


# ── The clerk ───────────────────────────────────────────────────────

def test_a_months_hours_are_the_seeders_disputes_at_an_hour_and_a_half_on_its_weekdays():
    got = cf.hours_by_day({(2024, 5): 40, (2024, 6): 10}, 1.25, EACH)
    assert sum(h for d, h in got.items() if d.month == 5) == 40 * EACH * Fraction(5, 4) and sum(h for d, h in got.items() if d.month == 6) == Fraction("18.75")
    assert {d.weekday() for d in got} == set(range(5)) and len({h for d, h in got.items() if d.month == 5}) == 1


def test_the_largest_open_deduction_goes_first_and_a_later_larger_one_waits():
    pile = _pile(("small", 10, MON), ("big", 99, MON), ("huge", 500, MON + timedelta(days=1)))
    assert [i for i, _ in cf.work(pile, _days(5, 1), EACH)["filed"]] == ["big", "huge", "small"]      # big runs into Tuesday, when huge opens


def _sees_ahead(pile, hours, each):
    """The planted clerk: everything is open from the first day."""
    return cf.work([(i, k, d, a, min(hours)) for i, k, d, a, _ in pile], hours, each)


@pytest.mark.parametrize("clerk,sees", [(cf.work, False), (_sees_ahead, True)])
def test_nothing_is_filed_before_it_is_open(clerk, sees):
    pile = _pile(("now", 10, MON), ("friday", 500, MON + timedelta(days=4)))
    filed = dict(clerk(pile, _days(5, 1.5), EACH)["filed"])
    assert (filed["friday"] < MON + timedelta(days=4)) == sees


def test_the_seeders_own_queue_would_fail_that_rule():
    queue = [dict(id=n, key=n, day=MON, amount=a, ready=r) for n, a, r in (("now", 10, MON), ("late", 500, date(2024, 5, 30)))]
    assert [d["id"] for d, _ in sd.file_queue(queue, {(2024, 5): 1})] == ["late"]        # chosen ahead of the one open all month


def test_a_tie_goes_by_the_key():
    pile = [("z", "K-1", MON, 5, MON), ("a", "K-2", MON, 5, MON)]
    assert [i for i, _ in cf.work(pile, _days(4, 1.5), EACH)["filed"]] == ["z", "a"]


def test_work_not_finished_goes_on_the_next_weekday_and_is_filed_the_day_it_ends():
    friday = date(2024, 5, 10)
    assert cf.work(_pile(("a", 1, friday)), _days(3, 1, friday), EACH)["filed"] == [("a", date(2024, 5, 13))]


def test_the_check_takes_its_time_from_the_same_hours_and_delays_the_filing():
    pile = _pile(("a", 9, MON), ("b", 8, MON), ("c", 7, MON))
    without = cf.work(pile, _days(3, 1.5), EACH)
    with_it = cf.work(pile, _days(3, 1.5), EACH, 30, lambda i: i == "a")
    assert [d.day for _, d in without["filed"]] == [6, 7, 8] and without["checked"] == {}
    # a: half an hour, stopped. b: half an hour, then an hour and a half over two days. c: checked on Tuesday, filed on Wednesday
    assert with_it["filed"] == [("b", date(2024, 5, 7)), ("c", date(2024, 5, 8))]
    assert with_it["checked"] == {"a": True, "b": False, "c": False} and with_it["hours"] == Fraction(9, 2)
    none_stopped = cf.work(pile, _days(3, 1.5), EACH, 30, NEVER)
    assert [i for i, _ in none_stopped["filed"]] == ["a", "b"] and none_stopped["checked"] == {"a": False, "b": False, "c": False}


def test_a_check_that_takes_no_time_and_stops_nothing_is_the_plan_without_one():
    pile = _pile(*((str(n), 1 + n * 7 % 50, MON + timedelta(days=n % 9)) for n in range(40)))
    assert cf.work(pile, _days(20, 2), EACH, 0, NEVER)["filed"] == cf.work(pile, _days(20, 2), EACH)["filed"]


def test_a_day_with_nothing_open_loses_its_hours():
    got = cf.work(_pile(("a", 1, MON + timedelta(days=2))), _days(3, 1.5), EACH)
    assert got["filed"] == [("a", MON + timedelta(days=2))] and got["hours"] == EACH


def test_last_years_deduction_not_started_by_the_end_of_march_is_dropped():
    old = date(2023, 12, 1)
    pile = [("started", "1", old, 9, old), ("not", "2", old, 8, old), ("this year", "3", MON, 1, old)]
    got = cf.work(pile, _days(8, 1, date(2024, 3, 29)), EACH)["filed"]          # Friday, then April
    assert [i for i, _ in got] == ["started", "this year"]


def test_a_deduction_two_years_old_is_not_started_in_january():
    """The pile above it clears only in the first quarter of 2025, before March's rule for 2024's own."""
    pile = [("small", "1", date(2023, 12, 1), 1, date(2023, 12, 1)), ("last year's", "2", date(2024, 12, 2), 9, date(2024, 12, 2))]
    got = cf.work(pile, {date(2025, 1, 6): Fraction(3), date(2025, 2, 3): Fraction(3)}, EACH)["filed"]
    assert [i for i, _ in got] == ["last year's"]


def test_what_is_not_finished_by_the_last_day_is_not_filed():
    assert cf.work(_pile(("a", 1, MON)), _days(1, 1), EACH)["filed"] == []


def test_every_deduction_is_checked_once():
    asked = []
    cf.work(_pile(*((str(n), n, MON) for n in range(1, 9))), _days(9, 1), EACH, 60, lambda i: asked.append(i))
    assert len(asked) == len(set(asked)) > 2


# ── A made-up world ─────────────────────────────────────────────────

KINDS = [*cf.SHOWN_BY, "other", "spoilage_shortdated"]


def _world(n=260, salt=""):
    """Deductions from both channels, a partner's mistake behind every third, and papers that show about a third as owed."""
    out = {"retailer": [], "distributor": [], "papers": {}, "written": {}, "scripted": None}
    for i in range(n):
        retail, kind = i % 3 > 0, KINDS[i % len(KINDS)]
        d = dict(id=f"D-{i:04d}", key=f"K{salt}-{i:04d}", account="RET-WALMART" if retail else "DIST-UNFI", type=kind,
                 amount=round(20 + (i * 7919) % 900 + i / 100, 2), day=date(2023, 1, 9) + timedelta(days=i * 1000 // n), load=f"S-{i}", delivered=True,
                 carrier="UPS", sku=sc.ALL_SKUS[i % len(sc.ALL_SKUS)]["sku"], invalid=i % 7 < 3, errors=None)
        if retail:
            d.update(asn_sent=True, asn_late=False, pack_ver="scan_verified")
        out["retailer" if retail else "distributor"].append(d)
        out["papers"][d["id"]] = {"type": kind, "short": i % 4 == 0, "over": i % 4 == 0, "late": i % 5 == 0,
                                  **({"price": i % 4 == 0, "notice": False, "damage": i % 3 == 1} if retail else {})}
    return out


@pytest.fixture(autouse=True)
def few_hours(monkeypatch):
    """Four disputes a month, so the made-up pile is more than the clerk can file."""
    monkeypatch.setattr(sd, "month_capacity", lambda b: {(y, m): 4 for y in cf.YEARS for m in sd.MONTHS})


@pytest.fixture(scope="module")
def world():
    return _world()


# ── The check reads the papers alone ────────────────────────────────

@pytest.mark.parametrize("kind", KINDS)
def test_each_type_is_owed_by_its_own_paper_and_no_other(kind):
    papers = dict.fromkeys(set(cf.SHOWN_BY.values()), False)
    assert not cf.owed({"type": kind, **papers})
    assert [p for p in papers if cf.owed({"type": kind, **papers, p: True})] == ([cf.SHOWN_BY[kind]] if kind in cf.SHOWN_BY else [])
    assert not cf.owed({"type": kind}) and not cf.owed({"type": kind, **dict.fromkeys(papers)})         # no paper, or an empty field


def _turned(world):
    """The same world with who was wrong turned over on every deduction."""
    out = copy.deepcopy(world)
    for d in cf.rows_of(out):
        d["invalid"] = not d["invalid"]
    return out


def by_the_tier(world):
    """A planted check: the evidence tier, which follows from who was wrong."""
    full = cf.filings(world, lambda queue, _: [(d, d["day"]) for d in queue])
    return lambda i: full[i][1] == "weak"


@pytest.mark.parametrize("check,reads", [(cf.by_papers, False), (cf.by_the_answer, True), (by_the_tier, True)])
def test_the_check_answers_the_same_whoever_was_wrong(world, check, reads):
    before, after = check(world), check(_turned(world))
    assert any(before(d["id"]) != after(d["id"]) for d in cf.rows_of(world)) == reads


def test_the_clerk_is_handed_five_fields_and_not_the_answer(world, monkeypatch):
    seen, real = [], cf.work
    monkeypatch.setattr(cf, "work", lambda pile, *a: seen.extend(pile) or real(pile, *a))
    cf.replay(world, 1.5, 30, cf.by_papers)
    rows = {d["id"]: d for d in cf.rows_of(world)}
    assert len(seen) == len(rows)
    assert all(row[:4] == (row[0], rows[row[0]]["key"], rows[row[0]]["day"], rows[row[0]]["amount"]) and row[4] > row[2] and len(row) == 5 for row in seen)


def test_the_papers_are_read_from_the_three_papers_tables_and_never_from_truth_or_a_dispute():
    for channel, sql in cf.PAPERS.items():
        tables = set(re.findall(r"\b(?:from|join)\s+(\w+\.\w+)", sql))
        want = {f"raw.{channel}_{t}" for t in ("deductions", "orders", "order_lines", "shipments", "shipment_lines")}
        assert tables == want | ({"raw.retailer_receipt_lines"} if channel == "retailer" else set())
        assert not re.search(r"truth|dispute|evidence|outcome|invalid", sql)
    code = (ROOT / "docs" / "sizing" / "check_first.py").read_text(encoding="utf-8")
    assert "_reader_conn() as conn, conn.cursor() as cur:         # the role that cannot read truth\n        world = {\"papers\": read_papers(cur)" in code


def test_every_raw_table_the_replay_reads_is_held_to_the_close_runs_hashes():
    said = " ".join([*cf.PAPERS.values(), *sd.READ.values(), cf.WRITTEN, *(inspect.getsource(f) for f in (sd.read, seed_deductions.read_names, seed_deductions.read_keys))])
    named = {t.replace("{channel}", c).replace("{}", c) for t in re.findall(r"raw\.[\w{}]+", said) for c in ("retailer", "distributor")}
    assert {"raw.retailer_orders", "raw.distributor_disputes", "raw.retailer_pack_records"} <= named and named <= set(cf.READ)


# ── Disaster 1's deduction, in a process of its own ─────────────────

@pytest.fixture
def scripted(world, monkeypatch):
    """A world as the plans' process gets it: disaster 1's deduction had a filing day of its own where it was built, and nothing here remembers it."""
    monkeypatch.setattr(pack, "_DEDUCTION", None)
    one = max((d for d in world["retailer"] if d["day"] < date(2023, 6, 1)), key=lambda d: d["amount"])
    w = {**copy.deepcopy(world), "scripted": one["id"]}
    monkeypatch.setattr(pack, "SCRIPTED", replace(pack.SCRIPTED, filed=one["day"] + timedelta(days=200)))
    pack.took_as(one["id"])
    cf.before_the_plans(w)
    monkeypatch.setattr(pack, "_DEDUCTION", None)
    return pickle.loads(pickle.dumps(w))


def test_the_scripted_filing_day_survives_the_second_process(scripted):
    cf.hand_back(scripted)
    assert cf.replay(scripted, 1)[0] == scripted["now"] and scripted["now"][scripted["scripted"]][0] >= pack.SCRIPTED.filed


def test_without_the_hand_back_the_guard_stops_it_before_any_plan(scripted, monkeypatch):
    monkeypatch.setattr(pack, "took_as", lambda _i: None)
    with pytest.raises(RuntimeError, match="no plan is computed"):
        cf.hand_back(scripted)


def test_the_side_reading_leaves_the_scripted_deduction_out_of_both_piles(scripted, monkeypatch):
    seen = []
    monkeypatch.setattr(cf, "case", lambda w, *c: seen.append({d["id"] for d in cf.rows_of(w)}) or {"recovered": 1.0})
    assert cf.apart(scripted) == [1.0, 1.0]
    assert all(ids == {d["id"] for d in cf.rows_of(scripted)} - {scripted["scripted"]} for ids in seen) and len(seen) == 2


# ── The same luck under both plans ──────────────────────────────────

def _numbers(world, monkeypatch, plan, real):
    """{deduction: the outcome number it draws} under a plan, off the stream it is given."""
    out = {}

    def draws(d, what):
        rng = real(d, what)
        if what == "outcome":
            state = rng.getstate()
            out[d["id"]] = rng.random()
            rng.setstate(state)
        return rng
    monkeypatch.setattr(sd, "draws", draws)
    found, _ = cf.replay(world, 2, 15, {cf.DISPUTE: None, cf.CHECK: cf.by_papers}[plan])
    return out, found


def _own_stream(world, monkeypatch, plan):
    return _numbers(world, monkeypatch, plan, REAL)


def _by_filing_day(world, monkeypatch, plan):
    day, clerk = {}, cf._clerk

    def noted(f):
        def g(queue, capacity):
            filed = f(queue, capacity)
            day.update({d["id"]: on for d, on in filed})
            return filed
        return clerk(g)
    monkeypatch.setattr(cf, "_clerk", noted)
    return _numbers(world, monkeypatch, plan, lambda d, what: REAL(dict(d, key=f"{d['key']}:{day.get(d['id'])}"), what))


def _by_plan(world, monkeypatch, plan):
    return _numbers(world, monkeypatch, plan, lambda d, what: REAL(dict(d, key=f"{plan}:{d['key']}") if what == "outcome" else d, what))


def _in_turn(world, monkeypatch, plan):
    one = sc.keyed_rng(1, "in turn")
    return _numbers(world, monkeypatch, plan, lambda d, what: one if what == "outcome" else REAL(d, what))


REAL = sd.draws


@pytest.mark.parametrize("how,same", [(_own_stream, True), (_by_filing_day, False), (_by_plan, False), (_in_turn, False)])
def test_a_deduction_has_one_number_whichever_plan_files_it_and_whenever(world, how, same):
    got = []
    for plan in (cf.DISPUTE, cf.CHECK):
        with pytest.MonkeyPatch.context() as mp:
            got.append(how(world, mp, plan))
    (a, one), (b, two) = got
    both = a.keys() & b.keys()
    assert len(both) > 20 and any(one[i][0] != two[i][0] for i in both), "no deduction was filed on two days"
    assert all(a[i] == b[i] for i in both) == same


def _on(world, day_of):
    return cf.filings(world, lambda queue, _: [(d, day_of(d)) for d in queue])


def test_on_one_day_one_outcome_and_a_later_day_never_pays_more(world):
    at = [_on(world, lambda d, n=n: d["day"] + timedelta(days=n)) for n in (5, 45, 75, 900)]
    assert at[0] == _on(world, lambda d: d["day"] + timedelta(days=5))
    paid = [[float(found[i][3] or 0) for i in sorted(found)] for found in at]
    assert all(x >= y for early, late in zip(paid, paid[1:]) for x, y in zip(early, late)) and sum(paid[0]) > sum(paid[1]) > sum(paid[2])
    windowed = [i for i, r in at[3].items() if r[4]]
    assert windowed and all(at[3][i][3] == 0 for i in windowed)


def test_one_the_world_never_filed_gets_what_the_seeders_outcome_gives_it(world):
    d = cf.rows_of(world)[5]
    row = _on(world, lambda d: d["day"] + timedelta(days=5))[d["id"]]
    assert row[2:4] == sd.outcome_of(d, row[1], row[4])


# ── Checks A and B ──────────────────────────────────────────────────

def _written(world, clerk=None):
    """The world with its disputes written by the seeder's own queue, or by `clerk`."""
    return dict(world, written=cf.filings(world, clerk or sd.file_queue))


def test_the_written_disputes_come_back_to_the_cent_and_one_moved_cent_is_seen(world):
    w = _written(world)
    assert w["written"] and cf.same_as_written(w)
    i, row = next((i, r) for i, r in w["written"].items() if r[3])
    for at, wrong in ((1, "weak" if row[1] != "weak" else "strong"), (2, "lost"), (3, row[3] + 0.01), (4, not row[4]), (5, row[5] + 0.01)):
        assert not cf.same_as_written(dict(w, written={**w["written"], i: (*row[:at], wrong, *row[at + 1:])}))
    assert not cf.same_as_written(dict(w, written={**w["written"], "no such deduction": row}))


def _firsts(gap=None):
    """30 worlds' first readings where the replay is the written desk, but for `gap`: {line: its size}."""
    now = {k: 1000.0 for k in cf.DESK_LIMITS}
    one = {"check_a": True, "written": now, "replayed": {k: v * (1 + (gap or {}).get(k, 0)) for k, v in now.items()}, "same": 1.0, "shown": 0.2,
           "four": [[4, 400.0, 2, 3, 100.0]] * 4}
    return [copy.deepcopy(one) for _ in cf.SEEDS]


def _plans(gain=100.0):
    row = {"checked": 5, "filed": 4, "hours": 6.0, "recovered": 1000.0, "stopped": 1, "stopped wrongly": 0, "passed": 4, "passed though owed": 1}
    return [{**{str(c): dict(row, recovered=1000.0 + (gain + s if c[0] == cf.CHECK else 0)) for c in cf.CASES}, "apart": [990.0, 1000.0]} for s in cf.SEEDS]


@pytest.fixture
def driven(monkeypatch):
    """`run` with its worlds made up: what was asked for, and the code it ends with."""
    monkeypatch.setenv("GITHUB_REPOSITORY", cf.PRIVATE_REPO)
    import ci_seeds
    import seed_runs
    monkeypatch.setattr(seed_runs, "_commit", lambda: "c" * 40)

    def go(firsts, close=None):
        asked = []
        worlds = {s: dict(w, world={t: {"rows": 1, "hash": "a"} for t in cf.READ}) for s, w in zip(cf.SEEDS, firsts)}
        mine = {s: {"commit": "c" * 40, "world": dict(w["world"])} for s, w in worlds.items()}
        monkeypatch.setattr(ci_seeds, "read_lanes", lambda tier, folder: ((close or (lambda m: m))(mine), {}))
        monkeypatch.setattr(cf, "each", lambda seeds, what, workers: asked.append((what, len(seeds))) or (
            {s: worlds[s] for s in seeds} if what == "build" else dict(zip(cf.SEEDS, _plans()))))
        return cf.run(Path("lanes"), 2), asked
    return go


def test_a_sound_replay_computes_the_plans_and_says_the_word_with_its_sentence(driven, capsys):
    code, asked = driven(_firsts())
    said = capsys.readouterr().out
    assert code == 0 and asked == [("build", 1), ("build", 29), ("plans", 30)]
    assert cf.SENTENCE.format(word="holds") in said and cf.TITLES in said and cf.HOLDS in said and all(line in said for line in cf.BESIDE)
    assert cf.DISASTER_NOTE in said and "CANNOT CHANGE THE WORD" in said and "-10 on average, check first ahead in 0 worlds" in said
    assert "the papers show as owed: 20.0%" in said
    assert "assumed by the request, no source" in said and "none up to 90 minutes; check first is ahead" in said


@pytest.mark.parametrize("line", cf.DESK_LIMITS)
@pytest.mark.parametrize("side", [1, -1])
def test_a_desk_outside_a_limit_stops_the_run_before_any_plan(driven, capsys, line, side):
    limit = cf.DESK_LIMITS[line]
    code, asked = driven(_firsts({line: side * (limit + 0.001)}))
    said = capsys.readouterr().out
    assert "plans" not in dict(asked) and cf.NOT_REPLAYED in said and cf.TITLES in said and "the result is" not in said
    assert "plans" in dict(driven(_firsts({line: side * (limit - 0.001)}))[1])


def test_the_titles_go_back_on_every_end_but_holds():
    assert all(end in cf.TITLES for end in ('"fails"', '"not settled"', "no word because the queue could not be replayed")) and "holds" not in cf.TITLES


def test_one_world_that_fails_check_a_stops_it_too(driven, capsys):
    firsts = _firsts()
    firsts[17]["check_a"] = False
    assert "plans" not in dict(driven(firsts)[1]) and cf.NOT_REPLAYED in capsys.readouterr().out


@pytest.mark.parametrize("spoil", [
    lambda m: {**m, 0: {**m[0], "commit": "d" * 40}}, lambda m: {s: e for s, e in m.items() if s != 0}, lambda m: {**m, 0: {"commit": "c" * 40}},
    *(lambda m, t=t: {**m, 0: {**m[0], "world": {**m[0]["world"], t: {"rows": 1, "hash": "b"}}}} for t in cf.READ)])
def test_a_world_that_is_not_the_close_runs_stops_it_at_the_first(driven, capsys, spoil):
    code, asked = driven(_firsts(), spoil)
    assert code == 1 and asked == [("build", 1)] and "No plan was computed" in capsys.readouterr().out


def test_a_difference_in_the_last_world_is_seen(driven, capsys):
    code, asked = driven(_firsts(), lambda m: {**m, 29: {**m[29], "world": {**m[29]["world"], cf.READ[0]: {"rows": 2, "hash": "a"}}}})
    assert code == 1 and "plans" not in dict(asked) and "seed 29" in capsys.readouterr().out


# ── Reading it ──────────────────────────────────────────────────────

@pytest.mark.parametrize("diffs,word", [
    ([10.0 + n for n in range(30)], "holds"), ([-10.0 - n for n in range(30)], "fails"), ([-1.0] * 7 + [10.0] * 23, "not settled"),
    ([-1.0] * 6 + [10.0] * 24, "holds"), ([1.0] * 6 + [-10.0] * 24, "fails"), ([-1.0] * 6 + [10.0] * 23 + [1e6], "not settled"), ([0.0] * 30, "not settled")])
def test_the_word_follows_the_requests_rule(diffs, word):
    assert cf.the_word(diffs) == word


def test_the_range_is_students_t_on_thirty():
    m, low, high = cf.spread([0.0, 2.0] * 15)
    assert (m, high - m) == (1.0, pytest.approx(2.045 * (30 / 29) ** 0.5 / 30 ** 0.5, abs=1e-3)) and m - low == pytest.approx(high - m)
    with pytest.raises(ValueError):
        cf.spread([1.0, 2.0])


def test_the_break_even_is_read_on_a_straight_line():
    line = [30.0 - 2 * m for m in cf.BREAK_EVEN]
    assert cf.ties(line) == [15.0] and cf.ties([x - 5 for x in line]) == [12.5]
    assert cf.ties([1.0] * len(line)) == [] and cf.ties([-1.0] * len(line)) == [] and cf.ties([1.0] * (len(line) - 1) + [0.0]) == [90.0]


def test_the_registered_numbers():
    """DECISIONS, the registration: none of these may move after the run."""
    assert (cf.CHECK_MINUTES, cf.LEVELS, cf.MAIN, cf.RIVAL, cf.WINS) == ((15, 30, 60), (1, 1.25, 1.5, 2), (cf.CHECK, 1.5, 30), (cf.DISPUTE, 1.5, 0), 24)
    assert [cf.DESK_LIMITS[k] for k in cf.DESK_LIMITS] == [0.02] * 3 + [0.05, 0.10] and cf.SEEDS == range(30)
    assert sum(c[0] == cf.PERFECT for c in cf.CASES) == 1 and set(cf.REHEARSAL).isdisjoint(cf.SEEDS)


def test_the_four_rows_each_sit_inside_the_one_before(world):
    w = _written(world, lambda queue, _: [(d, d["day"] + timedelta(days=(int(d["id"][2:]) * 37) % 400)) for d in queue])
    rows = cf.four_rows(w)
    assert all(a[k] >= b[k] for a, b in zip(rows, rows[1:]) for k in range(5)) and rows[0][0] > rows[1][0] > rows[2][0] >= rows[3][0] > 0


def test_a_whole_made_up_world_goes_through_every_case(world):
    w = _written(world)
    first, plans = cf.before_the_plans(w), json.loads(json.dumps({**{str(c): cf.case(w, *c) for c in cf.CASES}, "apart": cf.apart(w)}))
    a = plans[str(cf.MAIN)]
    assert first["check_a"] and a["checked"] == a["stopped"] + a["passed"] and 0 < a["stopped wrongly"] < a["stopped"] and a["passed though owed"] > 0
    ceiling = plans[str(cf.CEILING)]
    assert ceiling["stopped"] and ceiling["stopped wrongly"] == ceiling["passed though owed"] == 0
    assert plans[str(cf.RIVAL)]["checked"] == 0 and plans[str(cf.RIVAL)]["filed"] > a["filed"]
    word, text = cf.report([first] * 30, [plans] * 30)
    assert word in ("holds", "fails", "not settled") and "BREAK-EVEN" in text and "FOUR ROWS" in text


# ── Where it may run ────────────────────────────────────────────────

@pytest.mark.parametrize("repo", ["lailarallc/cinderhaven-data-platform", "someone/cinderhaven-data-realism", "", None])
@pytest.mark.parametrize("args", [["run", "--lanes", "x"], ["build", "--seed", "0", "--out", "x"], ["plans", "--seed", "29", "--out", "x"]])
def test_it_refuses_every_repository_but_the_private_one(monkeypatch, repo, args):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    if repo is not None:
        monkeypatch.setenv("GITHUB_REPOSITORY", repo)
    for f in ("each", "build", "plans_of"):
        monkeypatch.setattr(cf, f, lambda *a: pytest.fail("it started"))
    with pytest.raises(SystemExit, match="refusing"):
        cf.main(args)


def test_the_rehearsal_says_pass_or_fail_and_no_word_or_gap(monkeypatch, capsys):
    worlds = dict(zip(cf.REHEARSAL, _firsts({"dollars disputed": 0.5})))
    monkeypatch.setattr(cf, "each", lambda seeds, what, workers: worlds if what == "build" else dict(zip(cf.REHEARSAL, _plans())))
    assert cf.main(["rehearse"]) == 0 and capsys.readouterr().out == "rehearsal: pass\n"       # check B is out, and that is not told
    worlds[cf.REHEARSAL[0]]["check_a"] = False
    assert cf.main(["rehearse"]) == 1 and capsys.readouterr().out == "rehearsal: fail, check A\n"


def test_the_worlds_are_built_by_every_step_the_seeder_takes_down_to_the_disputes():
    import ci_seeds
    steps = re.findall(r'(?:run|start)_generator\("(\w+)"\)', (ROOT / "generation" / "seed_all.py").read_text(encoding="utf-8"))
    assert "seed_disputes" in steps
    first = steps[steps.index("seed_plant_calendar"):steps.index("seed_disputes")]          # main()'s own lines, after the first four, come later
    assert set(ci_seeds.TRUTH_STEPS) == {*steps[:4], *first} and steps[:4] == ["seed_shared", "seed_dtc", "seed_scan_data", "seed_case_pack"]
