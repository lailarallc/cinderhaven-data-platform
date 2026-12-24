"""Deductions typed after they arrived (plan U11 slice 7; owner queue 20261223-1848). Fast tier: no database. The deductions are
po_world's, so a failure says which rule broke, never how many."""
import re
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

import po_world
import realism_bundle
import seed_config as sc
import seed_deduction_types as types
import seed_deductions as sd
from seed_ladder import SHARE_ACCOUNT

ROOT = Path(__file__).resolve().parents[1]
ROWS = {r["anchor_id"]: " ".join(str(r["value"]).split()) for r in yaml.safe_load(
    (ROOT / "vendor/realism/anchors.yml").read_text(encoding="utf-8"))}


@pytest.fixture(scope="module")
def bundle():
    return realism_bundle.load()


@pytest.fixture(scope="module")
def world():
    with pytest.MonkeyPatch.context() as m:
        yield po_world.build(m)


def _deductions(world) -> list[tuple]:
    """READ's rows on the made-up world."""
    return sorted((r["deduction_id"], r[f"{ch}_id"], r["deduction_type"], float(r["amount"]), date.fromisoformat(r["deduction_date"]))
                  for ch in ("retailer", "distributor") for r in world[f"raw.{ch}_deductions"])


def _plan(ds, b, keys=None) -> list[tuple]:
    """types.plan, each deduction keyed on its id unless `keys` says otherwise."""
    return types.plan(ds, b, keys or {d[0]: d[0] for d in ds})


def _chance(monkeypatch, value):
    monkeypatch.setattr(types, "chances", lambda b: dict.fromkeys(SHARE_ACCOUNT, value))


# ---------------------------------------------------------------- the rates
def test_the_numbers_are_the_rows(bundle):
    named = {"Walmart": "RET-WALMART", "Kroger": "RET-KROGER", "Whole Foods": "RET-WHOLEFOODS", "Sprouts": "RET-SPROUTS",
             "Regional": "RET-REGIONAL"}
    row = {i: int(re.search(rf"{name} (\d+)", ROWS["A4.22"])[1]) for name, i in named.items()}
    row |= dict.fromkeys(("DIST-UNFI", "DIST-KEHE", "DIST-DPI"), int(re.search(r"distributors (\d+)", ROWS["A4.22"])[1]))
    assert types.A422_BACKUP == row and "Costco" not in ROWS["A4.22"]
    assert "LAG: %d-%d days" % types.A1111_LAG_DAYS in ROWS["A11.11"] and f"MATERIALITY FLOOR: ${types.A1111_FLOOR} " in ROWS["A11.11"]
    assert ROWS["A4.21"].startswith(f"{100 * bundle.constant('group10_floors', 'A421_UNITEMIZED'):.0f}% of deduction dollars arrive unitemized")


def test_the_accounts_follow_a4_22_and_the_pool_makes_a4_21s_share(bundle):
    g10 = lambda n: bundle.constant("group10_floors", n)  # noqa: E731
    chance, rate = types.chances(bundle), g10("A421_UNITEMIZED")
    dollars = {a: sum(v * r * s for v, r, s in zip(g10("GROSS"), g10("OPDED"), g10("SHARE")[n])) for a, n in SHARE_ACCOUNT.items()}
    assert sum(dollars[a] * chance[a] for a in chance) / sum(dollars.values()) == pytest.approx(rate)
    assert chance["RET-COSTCO"] == rate and all(0 < c < 1 for c in chance.values())
    gap = {a: chance[a] / (100 - p) for a, p in types.A422_BACKUP.items()}
    assert max(gap.values()) == pytest.approx(min(gap.values())), "the accounts no longer stand to each other as A4.22 has them"


def test_the_draw_lands_on_the_accounts_chance(bundle):
    chance = types.chances(bundle)
    for account in ("RET-WALMART", "RET-REGIONAL"):
        rows = _plan([(f"D-{i}", account, "short_ship", 900.0, date(2024, 3, 5)) for i in range(20_000)], bundle)
        assert len(rows) / 20_000 == pytest.approx(chance[account], abs=0.01)


# ---------------------------------------------------------------- which deductions, and when
def test_only_a_pool_type_over_the_floor_changes_and_other_never_does(world, bundle, monkeypatch):
    _chance(monkeypatch, 1.0)
    pool, ds = bundle.constant("group10_floors", "A405_SHARE"), _deductions(world)
    ds += [(f"X-{k}", "RET-KROGER", k, 900.0, date(2024, 3, 5)) for k in ("slotting", "promo_billback", *pool)]
    ds += [("AT", "RET-KROGER", "short_ship", 250.0, date(2024, 3, 5)), ("UNDER", "RET-KROGER", "short_ship", 249.99, date(2024, 3, 5))]
    got = {i for i, *_ in _plan(ds, bundle)}
    early = date(2025, 8, 1)          # every change is due inside the window
    want = {i for i, _, k, v, day in ds if day < early and k in pool and k != "other" and v >= 250}
    assert {i for i, *_, day in ds if day < early} & got == want
    assert {"AT", "X-short_ship"} <= got and not {"UNDER", "X-other", "X-slotting", "X-promo_billback"} & got
    assert set(pool) - {"other"} == {k for _, _, k, *_ in ds if any(i == f"X-{k}" for i in got)}


def test_a_change_is_a_month_end_60_to_120_days_on_and_never_after_the_window(world, bundle, monkeypatch):
    _chance(monkeypatch, 1.0)
    arrived = {i: day for i, *_, day in _deductions(world)}
    rows = _plan(_deductions(world), bundle)
    waits = {(changed - arrived[i]).days for i, changed, *_ in rows}
    assert all((changed + timedelta(days=1)).day == 1 and changed <= sc.WINDOW_END for _, changed, *_ in rows)
    assert min(waits) == 60 and max(waits) == 120
    late = [("L", "RET-KROGER", "short_ship", 900.0, date(2025, 12, 1))]
    assert _plan(late, bundle) == []
    for n in range(366):            # every day of a year has a month's end to change on
        assert types.month_ends(*(date(2024, 1, 1) + timedelta(days=n + lag) for lag in types.A1111_LAG_DAYS))


def test_a_row_says_unitemized_then_the_deductions_own_type(world, bundle):
    kind = {i: k for i, _, k, *_ in _deductions(world)}
    rows = _plan(_deductions(world), bundle)
    assert rows and all(before == "unitemized" and after == kind[i] for i, _, before, after in rows)
    assert len({r[0] for r in rows}) == len(rows)
    assert "unitemized" not in kind.values()


# ---------------------------------------------------------------- nothing gives validity away
def test_a_partners_mistake_has_the_same_chance_as_any_other_deduction_of_its_account_and_type(world, bundle, monkeypatch):
    """The step itself, on the made-up world's deductions over the floor, each filed under many ids. A chance that follows validity is caught."""
    invalid = {r["deduction_id"] for r in world["truth.deduction_errors"] if r["actor"] in ("retailer", "distributor")}
    one: dict = {}
    for d in _deductions(world):
        if d[2] != "other" and d[3] >= types.A1111_FLOOR and d[4] < date(2025, 8, 1):
            one.setdefault((d[1], d[2]), {}).setdefault(d[0] in invalid, d)
    pairs = [sides for sides in one.values() if len(sides) == 2]
    assert pairs, "no account and type has both: nothing is tested"

    def widest() -> float:
        share = lambda d: len(_plan([(f"{d[0]}|{n}", *d[1:]) for n in range(3000)], bundle)) / 3000  # noqa: E731
        return max(abs(share(sides[True]) - share(sides[False])) for sides in pairs[:6])
    assert widest() < 0.05
    real = types.change_day
    monkeypatch.setattr(types, "change_day", lambda i, kind, amount, day, chance, pool:
                        real(i, kind, amount, day, chance * (2 if i.split("|")[0] in invalid else 1), pool))
    assert widest() > 0.05


def test_a_deductions_row_depends_on_nothing_but_its_own_columns(world, bundle):
    ds, keys = _deductions(world), po_world.keys(world)
    whole = {r[0]: r for r in _plan(ds, bundle, keys)}
    half = _plan(ds[::2], bundle, keys)
    assert half == [whole[i] for i, *_ in ds[::2] if i in whole], "a deduction's row follows which others exist"
    assert set(re.findall(r"(?:FROM|JOIN)\s+(\S+)", types.READ)) == {"raw.retailer_deductions", "raw.distributor_deductions"}
    assert not set(re.findall(r"\w+", types.READ)) & {"remittance_id", "is_post_audit", "code_id", "dispute_deadline", "order_id"}
    source = (ROOT / "generation/seed_deduction_types.py").read_text(encoding="utf-8").split('"""', 2)[2]
    assert not re.search(r"truth|injection|disputes|error", source)


def _retyped(keyed: bool) -> int:
    """How many of the other deductions change on another day, or not at all, once one deduction joins and takes the first id."""
    alike = lambda n: (f"RET-KROGER:2024-01-0{n % 9 + 1}:{n}", "short_ship", date(2024, 3, 1 + n % 28), 900.0 + n)  # noqa: E731
    b, whole = realism_bundle.load(), [alike(n) for n in range(2000)]

    def changes(rows):
        ids = [f"RD-{i:06d}" for i in range(len(rows))]
        keys = sd.deduction_keys({name: name for name, *_ in rows}, ((i, *r) for i, r in zip(ids, rows))) if keyed else None
        got = {i: day for i, day, *_ in _plan([(i, "RET-KROGER", kind, dollars, day) for i, (_, kind, day, dollars) in zip(ids, rows)], b, keys)}
        return {r: got.get(i) for i, r in zip(ids, rows)}
    was, now = changes(whole), changes([alike(5000), *whole])
    assert any(was.values())
    return sum(was[r] != now[r] for r in whole)


def test_one_deduction_more_retypes_no_other_and_the_old_key_is_seen():
    """Ruling 20261224-1830, section 3. Keyed on the id, it took its neighbour's draw."""
    assert _retyped(keyed=True) == 0
    assert _retyped(keyed=False) > 100


def _a_code_is_not_its_own(world) -> bool:
    """Whether a retailer deduction has a reason code that is neither the type's first, an event's, nor the row's own draw. Rows alike in everything are left out: the
    seeder numbers a twin among the drawn rows alone."""
    keys, codes = po_world.keys(world), {}
    for c in world["raw.retailer_deduction_codes"]:
        codes.setdefault((c["retailer_id"], c["deduction_type"]), []).append(c["code_id"])
    rows = [d for d in world["raw.retailer_deductions"] if d["code_id"] and keys[d["deduction_id"]].endswith(":1")]
    assert any(len(v) > 1 for v in codes.values()) and len(rows) > 1000
    mine = lambda d: codes[d["retailer_id"], d["deduction_type"]]  # noqa: E731
    return any(d["code_id"] not in (mine(d)[0], sd.reason_code(keys[d["deduction_id"]], mine(d))) for d in rows)


def test_a_retailers_reason_code_is_the_deductions_own_draw(world):
    assert not _a_code_is_not_its_own(world)
    with pytest.MonkeyPatch.context() as m:
        turn = sc.init_rng(sd.CODE_SEED)
        m.setattr(sd, "reason_code", lambda _key, codes: turn.choice(codes) if codes else None)
        planted = po_world.build(m)
    assert _a_code_is_not_its_own(planted)


def test_the_table_has_four_columns_and_a_name_that_says_no_reason():
    ddl = (ROOT / "sql/raw_schema.sql").read_text(encoding="utf-8").split(f"CREATE TABLE {types.TABLE} (")[1].split("\n);")[0]
    named = [line.split()[0] for line in ddl.strip().splitlines()]
    assert [n for n in named if n.islower()] == types.COLUMNS and len(types.COLUMNS) == 4
    assert not re.search(r"reason|note|source|valid|error|actor", ddl + types.TABLE)


# ---------------------------------------------------------------- nothing else moves
def test_the_step_writes_its_own_table_and_moves_no_other(world, monkeypatch):
    raw = po_world.Sql({t: world[t] for t in (f"raw.{ch}_{rows}" for ch in ("retailer", "distributor") for rows in ("orders", "deductions"))})

    class Cursor(po_world.Cursor):
        def execute(self, sql, args=()):
            if sql == types.READ:
                self.answer = _deductions(world)
            else:                                                    # seed_deductions.read_keys, as it is written
                raw.execute(sql)
                self.answer = raw.fetchall()

    cur = Cursor()
    assert sd.read_keys(cur, "retailer") | sd.read_keys(cur, "distributor") == po_world.keys(world)
    cur.tables.update({t: [dict(r) for r in rows] for t, rows in world.items()})
    monkeypatch.setattr(types.psycopg2, "connect", lambda *_a, **_k: po_world.Connection(cur))
    types.main()
    assert set(cur.tables) - set(world) == {types.TABLE} and cur.tables[types.TABLE]
    assert {t: rows for t, rows in cur.tables.items() if t != types.TABLE} == world
    want = _plan(_deductions(world), realism_bundle.load(), po_world.keys(world))
    assert [(r["deduction_id"], r["changed_on"]) for r in cur.tables[types.TABLE]] == [(i, str(day)) for i, day, *_ in want]


def test_no_generator_or_model_reads_the_table_back():
    """The disputes are drawn on the final type whatever is in it."""
    name = types.TABLE.split(".")[1]
    readers = [p.name for d in ("generation", "cinderhaven/models") for p in (ROOT / d).rglob("*") if p.suffix in (".py", ".sql")
               and name in p.read_text(encoding="utf-8")]
    assert readers == ["seed_deduction_types.py"]
    steps = re.findall(r'run_generator\("(\w+)"\)', (ROOT / "generation/seed_all.py").read_text(encoding="utf-8"))
    assert steps.index("seed_deduction_types") > max(steps.index("seed_retailer"), steps.index("seed_distributor"))
