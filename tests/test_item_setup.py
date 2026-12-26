"""Item-setup errors, without a database (plan U11 slices 3 and 6a): which sizes are worst kept, which setups go live wrong, in
what and until when, what is charged for them, and what is recorded.

The setups and loads here are invented for the test, but for the six setups the pinned trial dates before the window. No figure
from truth appears, and no message holds a drawn value."""
from __future__ import annotations

import math
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from statistics import median

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "generation"))
import seed_config as c  # noqa: E402
import seed_error_injection as s  # noqa: E402
import seed_item_setup as charge  # noqa: E402
import seed_product_master_history as history  # noqa: E402
import seed_shared  # noqa: E402
from test_error_injection import error, fate  # noqa: E402

N = 40_000
MADE = [(f"ACCOUNT-{i % 7}", f"SIZE-{i}", date(2024, 1, 1) + timedelta(days=i % 90)) for i in range(N)]
WORST = frozenset(f"SIZE-{i}" for i in range(0, N, 5))           # a fifth of the sizes, as 10 of 50
MADE_UP = range(10**6, 10**6 + 40)                               # run seeds no world uses


@pytest.fixture(autouse=True)
def the_worst_kept(monkeypatch):
    monkeypatch.setattr(s, "worst_kept", lambda: WORST)


@pytest.fixture(scope="module")
def errors():
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(s, "worst_kept", lambda: WORST)
        return s.setup_errors(MADE)


# ---------------------------------------------------------------- Cinderhaven's own file
def kept_problems(worst, file) -> list[str]:
    """What is wrong with `worst` as the sizes the file's own score ranks last. It names no size."""
    score = {k: d["quality_score"] for k, d in file.items()}
    bad = [] if len(worst) == round(c.A616_CARRY[0] / 100 * len(score)) else ["not A6.16's 20% of sizes"]
    if max(score[k] for k in worst) > min(score[k] for k in score.keys() - set(worst)):
        bad.append("a size outside the list scores lower than one on it")
    return bad


def over_worlds(monkeypatch, pick) -> list[str]:
    out = []
    for run in (0, *MADE_UP):
        monkeypatch.setattr(c, "RUN_SEED", run)
        out += kept_problems(pick(), c.compute_defect_profile())
    return out


def test_the_worst_kept_sizes_are_the_ones_the_score_ranks_last(monkeypatch):
    assert over_worlds(monkeypatch, c.worst_kept) == []


def test_a_typed_list_or_the_wrong_ten_fail(monkeypatch):
    typed = c.worst_kept()                                       # right in this world, typed for the rest
    assert over_worlds(monkeypatch, lambda: typed)
    assert over_worlds(monkeypatch, lambda: frozenset(list(c.worst_kept())[1:]))

    def best():
        file = c.compute_defect_profile()
        return frozenset(sorted(file, key=lambda k: file[k]["quality_score"])[-10:])
    assert over_worlds(monkeypatch, best)


def favored(monkeypatch, pick, runs=400) -> bool:
    """Whether a tie rule prefers some sizes: with every score equal, each should be among the ten in a fifth of worlds."""
    flat = {p["sku"]: {"quality_score": 80} for p in c.ALL_PRODUCTS}
    monkeypatch.setattr(c, "compute_defect_profile", lambda: flat)
    seen = Counter()
    for run in range(10**6, 10**6 + runs):
        monkeypatch.setattr(c, "RUN_SEED", run)
        seen.update(pick())
    return any(abs(seen[k] - 0.2 * runs) > 4.5 * math.sqrt(runs * 0.2 * 0.8) for k in flat)


def test_equal_scores_are_placed_by_a_draw_that_favors_no_size(monkeypatch):
    assert not favored(monkeypatch, c.worst_kept)
    assert favored(monkeypatch, lambda: sorted(c.compute_defect_profile())[:10])      # by name: always the same ones


def file_problems(file) -> set[str]:
    """The product file against A2.14, each class at its own count, in 20% of sizes."""
    n, bad = len(file), set()
    for k in c.OWN_FILE_FIELDS:
        if sum(k in d["classes"] for d in file.values()) != round(c.A214_MIX[k] / 100 * n):
            bad.add(f"{k}: not A2.14's count")
    if sum(bool(d["classes"]) for d in file.values()) != round(0.20 * n):
        bad.add("not 20% of sizes")
    for d in file.values():
        want = {f for k in d["classes"] for f in c.OWN_FILE_FIELDS[k]}
        if {f for f, gone in d["missing_fields"].items() if gone} != want or (d["gtin14"] is None) != ("gtin14" in want):
            bad.add("a blank field and its class disagree")
        good = d["gtin14"] is None or d["gtin14"][-1] == c._gtin14_check_digit(d["gtin14"][:13])
        if good == ("check_digit" in d["classes"]) or d["gtin_valid"] != good:
            bad.add("a check digit and its class disagree")
    return bad


def test_the_product_file_is_wrong_in_a2_14s_classes_and_counts(monkeypatch):
    for run in (0, *MADE_UP):
        monkeypatch.setattr(c, "RUN_SEED", run)
        assert file_problems(c.compute_defect_profile()) == set()
    file = c.compute_defect_profile()
    clean = next(d for d in file.values() if not d["classes"])
    clean["missing_fields"]["case_width_in"] = True
    assert file_problems(file) == {"a blank field and its class disagree"}
    clean["classes"] = ("dimensions",)
    assert {"not 20% of sizes", "dimensions: not A2.14's count"} <= file_problems(file)


def test_the_two_classes_with_no_size_of_error_are_not_planted():
    assert set(c.A214_MIX) - set(c.OWN_FILE_FIELDS) == set(c.A214_OWED) == {"case_pack", "net_content"}


def history_problems(rows, file) -> set[str]:
    """Every snapshot against the file. `rows` as raw.product_master_history holds them."""
    bad = set()
    for sku, _day, gtin, upc, dims, weight, score in rows:
        blank = {f for f, gone in file[sku]["missing_fields"].items() if gone}
        if gtin == ("gtin14" in blank) or dims == ("case_length_in" in blank):
            bad.add("a snapshot and the file disagree")
        if not (upc and weight) or score != sum((gtin, upc, dims, weight)):
            bad.add("a flag no class plants, or a wrong score")
    return bad


def test_the_history_tells_the_files_story():
    file = c.compute_defect_profile()
    rows = history.generate_rows(file)
    assert {r[0] for r in rows} == set(file) and history_problems(rows, file) == set()
    i = next(i for i, r in enumerate(rows) if not r[2])
    fixed = (*rows[i][:2], True, *rows[i][3:6], rows[i][6] + 1)                  # the blank put right in one month
    assert history_problems(rows[:i] + [fixed] + rows[i + 1:], file) == {"a snapshot and the file disagree"}


def test_the_defect_ledger_is_the_files_blanks_and_check_digits():
    file = c.compute_defect_profile()
    want = {(k, "missing_field", f) for k, d in file.items() for f, gone in d["missing_fields"].items() if gone}
    want |= {(k, "check_digit", "gtin14") for k, d in file.items() if "check_digit" in d["classes"]}
    same = set(seed_shared.defect_ledger_rows(file)) == want
    assert same


# ---------------------------------------------------------------- the setups


def test_a_setup_is_a_first_day_inside_the_window():
    first = {"RET-WALMART": {"old": c.WINDOW_START, "new": date(2023, 4, 1)},
             "DIST-KEHE": {"older": date(2022, 7, 1), "after": date(2026, 1, 1), "last": date(2025, 12, 31)}}
    assert s.setups(first) == [("DIST-KEHE", "last", date(2025, 12, 31)), ("RET-WALMART", "new", date(2023, 4, 1))]


def test_an_account_that_orders_nothing_that_year_makes_no_setup():
    first = {"DIST-DPI": {"in": date(2023, 7, 1), "gone": date(2024, 7, 1)}}      # A5.02: DPI's last orders are 2023's
    assert s.setups(first) == [("DIST-DPI", "in", date(2023, 7, 1))]


def test_only_the_six_2022_launch_setups_are_dated_before_the_window_and_on_their_true_day():
    everything = {a: {p["sku"]: c.WINDOW_START for p in c.ALL_SKUS} for a in s.SHARE_ACCOUNT}
    got = s.setups(everything)
    trial = {(chain, q) for x in s.realism_bundle.load().trial()["listings"] for chain, q, gone, _ in x["listings"]
             if q < 0 and gone != q}
    assert len(got) == 6 and all(day < c.WINDOW_START for *_, day in got)
    assert {(s.SHARE_ACCOUNT[a], day) for a, _, day in got} == {(chain, c.quarter_start(q)) for chain, q in trial}
    assert s.setups({a: {} for a in everything}) == []               # a size not on the shelf was not set up


def test_only_the_item_setup_stream_may_date_an_error_before_the_window(monkeypatch):
    monkeypatch.setattr(s, "STREAMS", ("item_setup", "test"))
    s.check_error(error(stream="item_setup", occurred=date(2022, 4, 1)))
    with pytest.raises(ValueError, match="outside the window"):
        s.check_error(error(stream="test", occurred=date(2022, 4, 1)))
    with pytest.raises(ValueError, match="outside the window"):
        s.check_error(error(stream="item_setup", occurred=date(2026, 1, 1)))


def test_only_an_item_setup_error_may_be_found_before_the_window(monkeypatch):
    monkeypatch.setattr(s, "STREAMS", ("item_setup", "test"))
    whole = [s.Consequence("raw.retailer_deductions", {"deduction_id": 1}, 100.0)]
    setup = error(stream="item_setup", occurred=date(2022, 4, 1))
    s.check_planted(setup, fate(detected=date(2022, 12, 31)), whole)
    with pytest.raises(ValueError, match="do not agree"):
        s.check_planted(setup, fate(detected=date(2022, 3, 31)), whole)          # before it happened
    monkeypatch.setattr(s, "check_error", lambda _e: None)                       # a 2022 error on another stream, let through
    with pytest.raises(ValueError, match="do not agree"):
        s.check_planted(error(occurred=date(2022, 4, 1)), fate(detected=date(2022, 12, 31)), whole)


def split_problems(errors) -> list[str]:
    worst = sum(e.sku in WORST for e in errors)
    got = {"A6.01's 25%": (len(errors) / N, 0.25), "75% on a worst-kept size": (worst / len(WORST), 0.75),
           "12.5% on another": ((len(errors) - worst) / (N - len(WORST)), 0.125), "A6.16's 60%": (worst / len(errors), 0.60)}
    return [name for name, (x, want) in got.items() if abs(x - want) > 0.015]


def test_the_worst_kept_sizes_carry_60_percent_of_a_quarter_wrong(errors, monkeypatch):
    assert split_problems(errors) == []
    monkeypatch.setattr(s, "launch_rates", lambda: (0.25, 0.25))                 # the errors placed without a look at the file
    assert split_problems(s.setup_errors(MADE)) == ["75% on a worst-kept size", "12.5% on another", "A6.16's 60%"]


def test_the_file_moves_only_the_rate_a_draw_is_held_to(errors, monkeypatch):
    """A setup wrong at the low rate is the same error, its attributes and its days, on a worst-kept size."""
    monkeypatch.setattr(s, "worst_kept", frozenset)
    assert set(s.setup_errors(MADE)) < set(errors)


def test_the_pre_injection_world_has_no_setup_error(monkeypatch):
    assert s.setup_errors(MADE[:400])
    monkeypatch.setenv(s.WORLD_VAR, "pre_injection")
    assert s.setup_errors(MADE[:400]) == []


def test_an_error_lasts_as_a6_01_says(errors):
    days = [(e.corrected - e.live).days for e in errors]
    assert median(days) == pytest.approx(90, rel=0.05)
    assert sum(d > 365 for d in days) / len(days) == pytest.approx(0.20, abs=0.015)


def test_the_curve_is_the_draws(errors):
    for at in (14, 90, 365, 700):
        left = sum((e.corrected - e.live).days > at for e in errors) / len(errors)
        assert s.still_wrong(at) == pytest.approx(left, abs=0.015), at
    assert s.still_wrong(0) == 1


def test_the_attributes_are_a2_14s_classes_in_its_proportions(errors):
    seen = Counter(k for e in errors for k in e.attributes)
    any_class = 1 - 0.88 * 0.95 * 0.96 * 0.92 * 0.98                 # A2.14's five shares, overlapping
    assert all(e.attributes for e in errors)
    want = {"dimensions": 0.12, "case_pack": 0.05, "net_content": 0.04, "hierarchy_level": 0.08, "check_digit": 0.02}
    assert set(seen) == set(want)
    for k, share in want.items():
        assert seen[k] / len(errors) == pytest.approx(share / any_class, abs=0.015), k
    assert any(len(e.attributes) > 1 for e in errors)


def test_an_error_is_uncorrected_from_its_first_day_to_the_day_it_is_put_right():
    e = s.SetupError("A", "S", date(2024, 3, 1), ("case_pack",), date(2024, 3, 11))
    got = [e.uncorrected(date(2024, 3, 1) + timedelta(days=d)) for d in (-1, 0, 9, 10)]
    assert got == [False, True, True, False]


def test_one_more_setup_moves_no_others_draw():
    some = MADE[:400]
    assert s.setup_errors(some[:200] + some[201:]) == [e for e in s.setup_errors(some) if e.sku != some[200][1]]


def test_the_run_seed_moves_the_draws(errors, monkeypatch):
    monkeypatch.setattr(c, "RUN_SEED", 1)
    assert s.setup_errors(MADE[:2000]) != [e for e in errors if int(e.sku[5:]) < 2000]


# ---------------------------------------------------------------- the charges
LIVE = date(2024, 3, 1)
SETUP = s.SetupError("RET-KROGER", "S", LIVE, ("case_pack", "dimensions"), LIVE + timedelta(days=10))
B = s.realism_bundle.load()


def loads(day=0, units=12, arrived=3, account="RET-KROGER", n=1, e=SETUP):
    """The charges on `n` loads of size S and one other size, shipped `day` days after go-live."""
    left = LIVE + timedelta(days=day)
    ships = [(f"SH{i}", f"PO{i}", str(left), None if arrived is None else str(left + timedelta(days=arrived)), "x") for i in range(n)]
    lines = {sh[0]: [("S", 12, units, None), ("OTHER", 12, 12, None)] for sh in ships}
    return charge.charges({(e.account, e.sku): e}, {sh[1]: account for sh in ships}, ships, lines, B, {sh[1]: sh[1] for sh in ships})


@pytest.fixture
def always(monkeypatch):
    monkeypatch.setattr(charge, "chance", lambda _a: 1.0)


@pytest.mark.parametrize("kw, n", [({}, 1), ({"day": 9}, 1), ({"day": -1}, 0), ({"day": 10}, 0), ({"units": 0}, 0),
                                   ({"arrived": None}, 0), ({"account": "RET-WALMART"}, 0)])
def test_a_line_is_charged_only_while_its_size_is_wrong_there(always, kw, n):
    got = loads(**kw)
    assert len(got) == n and all((x.sku, x.account) == ("S", "RET-KROGER") for x in got)


def test_a_charge_names_its_load_its_month_and_what_was_wrong(always):
    (got,) = loads(arrived=31)
    assert (got.order_id, got.shipment_id, got.month) == ("PO0", "SH0", "2024-04-01") and got.field in SETUP.attributes
    assert {x.field for x in loads(n=40)} == set(SETUP.attributes)


def test_the_chance_is_a6_22s_and_lifted_where_the_retailer_deducts_by_machine():
    for account, want in (("RET-KROGER", 0.40 * 1.4), ("DIST-UNFI", 0.40)):
        e = s.SetupError(account, "S", LIVE, ("case_pack",), LIVE + timedelta(days=10))
        assert len(loads(account=account, n=8000, e=e)) / 8000 == pytest.approx(want, abs=0.02)


def test_a_fine_has_a10_17s_mean_and_band(always):
    paid = sorted(x.amount for x in loads(n=20_000))
    assert sum(paid) / len(paid) == pytest.approx(250, rel=0.05)
    sigma = math.log(1500 / 250) / B.constant("group10_floors", "P10_P90_Z")
    assert math.log(paid[len(paid) * 9 // 10] / paid[len(paid) // 10]) == pytest.approx(2 * 1.2816 * sigma, rel=0.05)


def test_one_more_load_moves_no_others_charge():
    assert [x for x in loads(n=300) if x.shipment_id != "SH299"] == loads(n=299)


# ---------------------------------------------------------------- the record
def batch(n=30):
    errors = [s.SetupError("RET-KROGER", f"S{i:02}", date(2022, 7, 1) if i % 5 == 0 else LIVE, ("case_pack",), date(2025, 6, 1))
              for i in range(n)]
    charged = {(e.account, e.sku): [("raw.retailer_chargebacks", i, 10.0 * 1.4 ** (i % 12)), ("raw.retailer_chargebacks", 100 + i, 5.25)]
               for i, e in enumerate(errors) if i % 3}
    return errors, charged


def test_only_a_charged_error_is_named_for_the_ledger_with_its_rows_in_raw():
    errors, charged = batch()
    errors, pair = {(e.account, e.sku): e for e in errors}, next(iter(charged))
    named = charge.trace(errors, charged, {pair: [7]})
    assert {tuple(n.error.entity_id.split("|")) for n in named} == set(charged) < set(errors)
    for n, f in zip(named, s.draw([n.error for n in named]), strict=True):
        s.check_planted(n.error, f, n.consequences)
        assert f.resolution != "corrected"
    assert [x.key for n in named for x in n.consequences if x.table == "raw.po_revisions"] == [{"revision_id": 7}]


def test_a_charge_or_a_revision_with_no_error_behind_it_is_refused():
    errors, charged = batch()
    errors = {(e.account, e.sku): e for e in errors}
    clean = next(pair for pair in errors if pair not in charged)
    for more, revised in (({("RET-KROGER", "NOBODY"): [("raw.retailer_chargebacks", 1, 9.0)]}, {}),    # a charge
                          ({}, {("RET-KROGER", None): [7]}),                                           # a revision that traces to nothing
                          ({}, {clean: [7]})):                                                         # to an error that was never charged
        with pytest.raises(RuntimeError, match="no setup error behind it"):
            charge.trace(errors, {**charged, **more}, revised)


class Conn:
    commits = 0
    cursor = lambda self: self  # noqa: E731
    __enter__ = lambda self: self  # noqa: E731
    __exit__ = lambda self, *_a: None  # noqa: E731
    close = lambda self: None  # noqa: E731


def test_the_record_needs_no_fate_and_no_ledger_row(monkeypatch):
    """Every error, charged or not, is recorded while the ledger's last step is off."""
    errors, charged = batch()
    errors, wrote = {(e.account, e.sku): e for e in errors}, {}
    monkeypatch.setattr(charge.psycopg2, "connect", lambda *_a: Conn())
    monkeypatch.setattr(charge, "drawn", lambda _cur: errors)
    monkeypatch.setattr(charge, "read", lambda _cur, _e: (charged, {}))
    for name in ("hidden_chances", "draw", "write"):
        monkeypatch.setattr(s, name, lambda *_a: pytest.fail("the record drew a fate"))
    monkeypatch.setattr(charge, "populate_truth", lambda _conn, table, columns, rows: wrote.update({table: [dict(zip(columns, r, strict=True)) for r in rows]}))
    charge.main()
    assert set(wrote) == {"setup_errors"} and "injection_id" not in charge.SETUP_COLUMNS
    assert {(r["account_id"], r["sku"]) for r in wrote["setup_errors"]} == set(errors)


def test_the_step_records_nothing_in_the_pre_injection_world(monkeypatch, capsys):
    monkeypatch.setenv(s.WORLD_VAR, "pre_injection")
    monkeypatch.setattr(charge.psycopg2, "connect", lambda *_a, **_k: pytest.fail("it opened a connection"))
    charge.main()
    assert "plants no setup error" in capsys.readouterr().out
