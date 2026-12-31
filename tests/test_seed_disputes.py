"""One clerk's filing capacity over both wholesale channels (plan U13). Fast tier: no database."""
import inspect
import re
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

import realism_bundle
import seed_config as sc
import seed_disputes as sd
from seed_deductions import deduction_keys, read_keys

ROWS = {r["anchor_id"]: " ".join(str(r["value"]).split()) for r in yaml.safe_load(
    (Path(__file__).resolve().parents[1] / "vendor/realism/anchors.yml").read_text(encoding="utf-8"))}


@pytest.fixture(scope="module")
def bundle():
    return realism_bundle.load()


def _deductions(per_month=200):
    """Amounts spread evenly, every month of the window, half of them from each channel."""
    out = []
    for y in (2023, 2024, 2025):
        for m in range(1, 13):
            for i in range(per_month):
                n = len(out)
                d = dict(id=f"D-{n:06d}", key=f"K-{n:06d}", account="RET-WALMART" if i % 2 else "DIST-UNFI", type="damaged",
                         amount=10.0 + (n * 7919) % 5000, day=date(y, m, 1 + i % 28), delivered=True, carrier="UPS",
                         load=f"S-{n:06d}", invalid=False, sku=sc.ALL_SKUS[n % len(sc.ALL_SKUS)]["sku"])
                if i % 2:
                    d.update(asn_sent=True, asn_late=False, pack_ver="scan_verified")
                out.append(d)
    return out


@pytest.fixture(scope="module")
def world(bundle):
    rows = _deductions()
    return rows, sd.plan([r for r in rows if "asn_sent" in r], [r for r in rows if "asn_sent" not in r], bundle)


def _filed(tables):
    """(deduction id, filed date, outcome, recovered, hours, late) for both channels."""
    return ([(r[1], r[2], r[5], r[6], r[8], r[9]) for r in tables["raw.retailer_disputes"]]
            + [(r[1], r[2], r[4], r[5], r[7], r[8]) for r in tables["raw.distributor_disputes"]])


def test_the_months_of_a_year_sum_to_the_registered_capacity_with_q4_at_its_multiple(bundle):
    cap = sd.month_capacity(bundle)
    for t, want in enumerate(bundle.constant("group10_floors", "DISPUTE_CAPACITY")):
        year = {m: cap[2023 + t, m] for m in range(1, 13)}
        assert sum(year.values()) == want
        for q4 in (11, 12):
            assert abs(year[q4] - sc.Q4_FILING_BACKLOG_MULT * year[6]) <= 1


def test_filings_never_pass_the_months_capacity_over_the_two_channels_together(world, bundle):
    got = Counter((f[1].year, f[1].month) for f in _filed(world[1]))
    cap = sd.month_capacity(bundle)
    assert {k: (n, cap[k]) for k, n in got.items() if n > cap[k]} == {}
    assert sum(got.values()) > 0.95 * sum(cap.values()), "the clerk stands idle with a full queue"


def test_the_largest_ready_deduction_is_filed_first():
    day = date(2024, 5, 1)
    ds = [dict(id=str(i), key=str(i), day=day, ready=day + timedelta(days=2), amount=a) for i, a in enumerate((5, 50, 500, 40))]
    assert [d["amount"] for d, _ in sd.file_queue(ds, {(2024, 5): 2})] == [500, 50]


def test_what_q4_leaves_is_filed_by_the_end_of_march_or_never():
    day = date(2023, 12, 1)
    ds = [dict(id=str(i), key=str(i), day=day, ready=day, amount=100 - i) for i in range(4)]
    filed = sd.file_queue(ds, {(2023, 12): 1, (2024, 1): 1, (2024, 3): 1, (2024, 4): 5})
    assert [f.month for _, f in filed] == [12, 1, 3]


@pytest.mark.parametrize("carrier,kind", [("UPS", "parcel"), ("LTL Freight", "ltl")])
def test_a_distributors_proof_of_delivery_is_drawn_at_its_carriers_rates(bundle, carrier, kind, monkeypatch):
    """A4.34, both channels: a delivered distributor order can still lack clean proof."""
    sku = sc.ALL_SKUS[0]["sku"]
    monkeypatch.setattr(sd, "data_tier", lambda score: "strong")
    monkeypatch.setattr(sd, "filing_tier", lambda days: "strong")
    rows = [dict(id=f"D-{i:06d}", key=f"K-{i:06d}", account="DIST-UNFI", type="damaged", amount=100.0, day=date(2024, 5, 1), delivered=True,
                 load=f"S-{i:06d}", carrier=carrier, invalid=True, sku=sku) for i in range(8000)]
    monkeypatch.setattr(sd, "month_capacity", lambda b: {(2024, m): len(rows) for m in range(5, 13)})
    got = Counter(r[3] for r in sd.plan([], rows, bundle)["raw.distributor_disputes"])
    want = bundle.constant("group10_floors", "A434_POD")[kind]
    assert [100 * got[t] / len(rows) for t in sd.TIERS] == pytest.approx(want, abs=1.5)


def test_every_late_filing_is_denied_and_still_takes_labor(world):
    rows = {r["id"]: r for r in world[0]}
    late = [f for f in _filed(world[1]) if f[5]]
    assert late, "no filing ran late: nothing is tested"
    for ded, filed, outcome, recovered, hours, _ in late:
        assert (filed - rows[ded]["day"]).days > sc.DISPUTE_WINDOW_DAYS[rows[ded]["account"]]
        assert (outcome, recovered) == ("lost", 0.0) and hours > 0
    in_time = [f for f in _filed(world[1]) if not f[5]]
    assert all((f[1] - rows[f[0]]["day"]).days <= sc.DISPUTE_WINDOW_DAYS[rows[f[0]]["account"]] for f in in_time)


def test_a_years_filings_average_the_registered_hours_a_dispute(world, bundle):
    want = bundle.constant("group9_ledger", "DISPUTE_HOURS")
    by_year = {}
    for f in _filed(world[1]):
        by_year.setdefault(f[1].year, []).append(f[4])
    for hours in by_year.values():
        assert sum(hours) / len(hours) == pytest.approx(want, abs=0.01)


# ---------------------------------------------------------------- validity, through the claim's own evidence (U11 slice 7)
@pytest.fixture()
def one_dispute(bundle, monkeypatch):
    """The tier and the evidence of one deduction, filed in time: `data` its product-data tier, `u` the draw its load's delivery proof takes."""
    def run(kind, invalid, retail=True, data="strong", u=0.0, delivered=True, **papers):
        class Fixed:
            random = staticmethod(lambda: u)
        real = sc.keyed_rng
        monkeypatch.setattr(sd, "keyed_rng", lambda seed, *key: Fixed if seed == sd.PROOF_SEED else real(seed, *key))
        monkeypatch.setattr(sd, "data_tier", lambda score: data)
        monkeypatch.setattr(sd, "filing_tier", lambda days: "strong")
        d = dict(id="D-1", key="K-1", account="RET-WALMART" if retail else "DIST-UNFI", type=kind, amount=100.0, day=date(2024, 5, 1),
                 load="S-1", delivered=delivered, carrier="UPS", sku=sc.ALL_SKUS[0]["sku"], invalid=invalid)
        if retail:
            d.update({"asn_sent": True, "asn_late": False, "pack_ver": "scan_verified", **papers})
        out = sd.plan([d] if retail else [], [] if retail else [d], bundle)
        monkeypatch.undo()
        row = (out["raw.retailer_disputes"] or out["raw.distributor_disputes"])[0]
        return row[4 if retail else 3], [r[1:] for r in out["raw.retailer_dispute_evidence"]]
    return run


#: a draw that leaves the delivery proof missing, one that leaves it partial, and the paper that is weak and middling for each factor
LOST, PARTIAL = 0.999, 0.95
MIDDLING = {"data": dict(data="moderate"), "pod": dict(u=PARTIAL), "asn": dict(asn_late=True), "pack": dict(pack_ver="manual_count")}
WEAK_PAPER = {"data": dict(data="weak"), "pod": dict(u=LOST), "asn": dict(asn_sent=False), "pack": dict(pack_ver="none")}


def test_every_registered_type_but_other_has_a_claim_factor(bundle):
    assert set(sd.CLAIM_FACTOR) == set(bundle.constant("group10_floors", "A405_SHARE")) - {"other"}
    assert set(sd.CLAIM_FACTOR.values()) == set(WEAK_PAPER)


@pytest.mark.parametrize("kind,factor", sorted(sd.CLAIM_FACTOR.items()))
def test_a_true_claim_is_fought_on_weak_evidence_and_a_false_one_on_the_paper_that_answers_it(one_dispute, kind, factor):
    assert one_dispute(kind, invalid=False)[0] == "weak"
    assert one_dispute(kind, invalid=True)[0] == one_dispute(kind, invalid=True, **MIDDLING[factor])[0] == "strong"
    assert one_dispute(kind, invalid=False, **MIDDLING[factor])[0] == "weak"
    # a lost proof, a notice never sent and a count nobody made beat nothing. The product data is always there, however poor
    assert one_dispute(kind, invalid=True, **WEAK_PAPER[factor])[0] == ("strong" if factor == "data" else "weak")
    for other in set(WEAK_PAPER) - {factor}:
        assert one_dispute(kind, invalid=True, **WEAK_PAPER[other])[0] == "weak", f"{other} no longer counts"


NO_PAPER = [("other", True), ("promo_billback", True), ("other", False), ("receiving_miscount", False), ("overage", False),
            ("label_pallet_asn", False)]


@pytest.mark.parametrize("kind,retail", NO_PAPER)
def test_where_no_paper_matters_a_deserved_deduction_is_weak_and_a_mistake_keeps_its_papers_tier(one_dispute, kind, retail):
    assert one_dispute(kind, False, retail)[0] == "weak"
    assert one_dispute(kind, True, retail)[0] == "strong"
    assert one_dispute(kind, True, retail, u=LOST)[0] == "weak"


def test_a_build_without_the_owners_rule_is_caught(one_dispute):
    """The planted break is plan() itself with that one clause taken out."""
    source = inspect.getsource(sd.plan)
    broken = re.sub(r' +elif not d\["invalid"\]:\n +factors\["claim"\] = "weak".*\n', "", source)
    assert broken != source
    scope = dict(vars(sd))
    exec(broken, scope)
    for kind, retail in NO_PAPER:
        with pytest.MonkeyPatch.context() as m:
            m.setattr(sd, "plan", lambda *a: scope["plan"](*a))
            scope.update(filing_tier=lambda days: "strong", data_tier=lambda score: "strong", proof_of=lambda *a: "strong")
            assert one_dispute(kind, False, retail)[0] == "strong", "the clause does nothing"
        assert one_dispute(kind, False, retail)[0] == "weak"


@pytest.mark.parametrize("kind", ["short_ship", "pricing_error", "other"])
@pytest.mark.parametrize("u", [0.0, PARTIAL, LOST])
def test_the_papers_on_file_are_the_same_whoever_was_wrong(one_dispute, kind, u):
    true, false = (one_dispute(kind, invalid, u=u)[1] for invalid in (False, True))
    assert [r[:3] + r[4:] for r in true] == [r[:3] + r[4:] for r in false]
    pod = next(r for r in false if r[0] == "POD")
    assert (pod[1], pod[4]) == (u != LOST, "partial" if u == PARTIAL else None)


@pytest.mark.parametrize("retail", [True, False])
def test_a_load_that_has_not_arrived_has_no_proof_on_file_whoever_was_wrong(one_dispute, retail):
    for invalid in (True, False):
        tier, evidence = one_dispute("short_ship", invalid, retail, delivered=False)
        assert tier == "weak" and not any(r[1] for r in evidence if r[0] == "POD")


def test_every_dispute_about_one_load_shows_its_one_proof(bundle, monkeypatch):
    """Four disputes a load. The planted broken draw, one a deduction, is caught."""
    rows = [dict(d, load=f"S-{n // 8:06d}", type=("short_ship", "other", "pricing_error", "label_pallet_asn")[n // 2 % 4],
                 invalid=n % 3 == 0) for n, d in enumerate(_deductions(4)) if "asn_sent" in d]
    monkeypatch.setattr(sd, "month_capacity", lambda b: {(y, m): len(rows) for y in (2023, 2024, 2025) for m in range(1, 13)})

    def torn():
        out = _plan(rows, bundle)
        load = {r[0]: next(d["load"] for d in rows if d["id"] == r[1]) for r in out["raw.retailer_disputes"]}
        proofs = {}
        for r in out["raw.retailer_dispute_evidence"]:
            if r[1] == "POD":
                proofs.setdefault(load[r[0]], set()).add((r[2], r[5]))
        assert len({p for x in proofs.values() for p in x}) > 1, "every proof is alike: nothing is tested"
        return sum(len(p) > 1 for p in proofs.values())
    assert torn() == 0
    real, calls = sd.keyed_rng, []
    monkeypatch.setattr(sd, "keyed_rng", lambda seed, *key: real(seed, *key, *([len(calls)] if seed == sd.PROOF_SEED and not calls.append(1) else [])))
    assert torn() > 0


def _mixed(invalid):
    """_deductions with every type in turn, and `invalid(n)` saying which are the partner's own mistake."""
    kinds = sorted(sd.CLAIM_FACTOR) + ["other"]
    return [dict(d, type=kinds[n // 2 % len(kinds)], invalid=invalid(n)) for n, d in enumerate(_deductions(60))]


def _plan(rows, bundle):
    return sd.plan([r for r in rows if "asn_sent" in r], [r for r in rows if "asn_sent" not in r], bundle)


def test_the_clerk_is_blind_to_validity_and_no_row_or_note_names_it(bundle):
    """Same filings, same days, same ids, same kinds of paper, whoever was wrong. Only the outcome's columns differ."""
    a, z = _plan(_mixed(lambda n: False), bundle), _plan(_mixed(lambda n: True), bundle)
    for table, upto in (("raw.retailer_disputes", 4), ("raw.distributor_disputes", 3)):
        assert [(*r[:upto], r[-1]) for r in a[table]] == [(*r[:upto], r[-1]) for r in z[table]]
    assert a["raw.retailer_dispute_evidence"] == z["raw.retailer_dispute_evidence"]
    assert {r[5] for t in (a, z) for r in t["raw.retailer_dispute_evidence"]} <= {None, "partial"}
    assert {k: len(v) for k, v in sd.COLUMNS.items()} == {k: len(v[0]) for k, v in a.items()}
    assert not [c for cols in sd.COLUMNS.values() for c in cols if "valid" in c or "actor" in c]


def test_a_partners_mistake_recovers_more_and_the_check_sees_the_rule_go(bundle):
    rows = _mixed(lambda n: n % 3 == 0)

    def recovered(seen=rows):
        by = {r["id"]: r for r in rows}
        back, asked = Counter(), Counter()
        for ded, _, _, got, *_ in _filed(_plan(seen, bundle)):
            back[by[ded]["invalid"]] += got or 0
            asked[by[ded]["invalid"]] += by[ded]["amount"]
        return back[True] / asked[True] - back[False] / asked[False]
    assert recovered() > 0.1
    assert abs(recovered([dict(r, invalid=True) for r in rows])) < 0.1, "a build blind to validity still pays more on mistakes"


@pytest.mark.parametrize("channel", sorted(sd.READ))
def test_only_a_partners_own_mistake_is_read_as_invalid(channel, monkeypatch):
    """The one classifier is A4.02's map: truth's actor. A deduction Cinderhaven or a carrier is behind, or nothing is, is valid."""
    asked = []

    class Cur:
        description = [("id",), ("invalid",), ("load",)]

        def execute(self, sql, args=None):
            asked.append((sql, args))

        def fetchall(self):
            return [("D-1", True, "O-1")]

        def fetchone(self):
            return (1,)
    monkeypatch.setattr(sd.seed_deductions, "read_keys", lambda _cur, ch: {"D-1": f"{ch} key"})
    monkeypatch.setattr(sd.seed_deductions, "read_names", lambda _cur, ch: {"O-1": f"{ch} order"})
    assert sd.read(Cur(), channel) == [{"id": "D-1", "invalid": True, "load": f"{channel} order", "key": f"{channel} key"}]
    sql, args = asked[0]
    assert args == {"partners": ["retailer", "distributor"]}
    assert "left join (select e.deduction_id" in sql and "from truth.deduction_errors e" in sql and "e.actor = any(%(partners)s)" in sql
    assert re.findall(r"%(?!\(partners\)s)", sql) == []


def test_each_window_is_the_one_a4_10_states():
    names = {"RET-KROGER": "Kroger", "DIST-KEHE": "KeHE", "RET-WALMART": "Walmart", "RET-WHOLEFOODS": "Whole Foods",
             "RET-SPROUTS": "Sprouts", "RET-REGIONAL": "Regional"}
    stated = {a: int(re.search(rf"{n} (\d+)", ROWS["A4.10"]).group(1)) for a, n in names.items()}
    assert "UNFI 12 months" in ROWS["A4.10"]
    assert sc.DISPUTE_WINDOW_DAYS == {**stated, "DIST-UNFI": (date(2024, 1, 1) - date(2023, 1, 1)).days}


def test_the_late_share_is_derived_from_each_accounts_window():
    assert sc._late_filing_share(0) == pytest.approx(1)
    assert sc._late_filing_share(len(sc.FILING_DELAY_P) * sc.FILING_DELAY_BUCKET_DAYS) == 0
    assert sc.DISPUTE_LATE_FILING_SHARE["RET-WALMART"] == pytest.approx(sc.FILING_DELAY_P[-1])


def test_a_filing_delay_lands_in_its_bucket():
    n = 10_000
    got = Counter((sd.filing_delay(i / n) - 1) // sc.FILING_DELAY_BUCKET_DAYS for i in range(n))
    assert [got[k] / n for k in sorted(got)] == pytest.approx(list(sc.FILING_DELAY_P), abs=0.001)


def test_the_character_growth_is_the_ladders_to_a_point(bundle):
    import company_character
    assert [round(r, 2) for r in company_character.ladder_rates(bundle)] == list(sc.ANNUAL_GROWTH_RATE)


# ---------------------------------------------------------------- one more deduction may redraw no other dispute (ruling 20261224-1745)
def redrawn(rows, extra, bundle, keyed=True) -> tuple[int, int, int]:
    """(disputes whose draws moved when `extra` joined `rows`, disputes compared, disputes filed before). Ids are given by day, as the seeders give them, so the extra
    row renumbers the ones after it; `keyed=False` keys each on that id, the plant. A dispute is compared when the queue files it on the same day in both:
    a larger deduction may push one out of a month, or a day along it, and that is the clerk's capacity. A year's hours are scaled together to A4.12's
    mean, so they count as moved past a twentieth and two
    hundredths of an hour, the rounding."""
    def filed(deductions):
        named = [dict(d, id=f"D-{i:06d}") for i, d in enumerate(sorted(deductions, key=lambda d: (d["day"], d["load"])))]
        back = {d["id"]: d["load"] for d in named}
        keys = deduction_keys({s: s for s in back.values()}, ((d["id"], d["load"], d["type"], d["day"], d["amount"]) for d in named))
        named = [dict(d, key=keys[d["id"]] if keyed else d["id"]) for d in named]
        out = _plan(named, bundle)
        papers = {}
        for dispute, *paper in out["raw.retailer_dispute_evidence"]:
            papers.setdefault(dispute, []).append(tuple(paper))
        return ({back[r[1]]: (r[2], (*r[3:8], papers[r[0]]), r[8]) for r in out["raw.retailer_disputes"]}
                | {back[r[1]]: (r[2], r[3:7], r[7]) for r in out["raw.distributor_disputes"]})
    was, now = filed(rows), filed([*rows, extra])
    same = [s for s in was if s in now and was[s][0] == now[s][0]]
    return sum(was[s][1] != now[s][1] or abs(was[s][2] - now[s][2]) > 0.02 + 0.05 * was[s][2] for s in same), len(same), len(was)


def _extra(amount, channel="retailer"):
    """A deduction of `channel`'s early in the window. At a cent it is never filed, the queue being full; at the top it is filed first."""
    one = next(d for d in _deductions(2) if ("asn_sent" in d) == (channel == "retailer"))
    return dict(one, day=date(2023, 1, 1), load="S-extra", amount=amount)


def _claims():
    """_deductions with two thirds the partner's own mistake, so that some disputes end in part."""
    return [dict(d, invalid=n % 3 > 0) for n, d in enumerate(_deductions())]


def redraw_problems(moved: int, n: int, filed: int, amount: float) -> list[str]:
    """What one more deduction may not do. At a cent it takes no place in the queue, so every dispute keeps its day too."""
    return ([f"{moved} of {n} disputes filed on the same day drew again"] if moved else []) + (
        ["the queue moved for a deduction it never files"] if amount < 1 and n < filed else []) + (
        ["too few disputes kept their day to compare"] if n < 0.9 * filed else [])


@pytest.mark.parametrize("channel", sorted(sd.READ))
@pytest.mark.parametrize("amount", [0.01, 9000.0])
def test_one_more_deduction_redraws_no_other_dispute(bundle, amount, channel):
    """Owner, 2026-12-24; ruling 20261224-1745. Of either channel: the clerk's queue is one, so a distributor's could redraw a retailer's."""
    assert redraw_problems(*redrawn(_claims(), _extra(amount, channel), bundle), amount) == []


@pytest.mark.parametrize("channel", sorted(sd.READ))
@pytest.mark.parametrize("amount", [0.01, 9000.0])
def test_a_key_that_holds_the_id_is_seen(bundle, amount, channel):
    assert redraw_problems(*redrawn(_claims(), _extra(amount, channel), bundle, keyed=False), amount)


STREAMS = ("delay", "outcome", "share", "close", "hours", "phone", "evidence")


@pytest.mark.parametrize("left", STREAMS)
def test_the_redraw_check_sees_any_one_stream_left_in_turn(bundle, monkeypatch, left):
    """The other six keyed are not enough."""
    real = sd.draws

    def torn():
        turn = sc.init_rng(sd.EVIDENCE_SEED)
        monkeypatch.setattr(sd, "draws", lambda d, what: turn if what == left else real(d, what))
        return turn
    whole = sd.plan
    monkeypatch.setattr(sd, "plan", lambda *a: (torn(), whole(*a))[1])         # one stream a build, in turn
    assert redraw_problems(*redrawn(_claims(), _extra(9000.0), bundle), 9000.0)


def test_a_dispute_draws_each_thing_on_a_stream_of_its_own(bundle, monkeypatch):
    real, asked = sd.draws, Counter()
    monkeypatch.setattr(sd, "draws", lambda d, what: asked.update([(d["key"], what)]) or real(d, what))
    rows = _deductions(10)
    _plan(rows, bundle)
    assert {what for _, what in asked} == set(STREAMS) and set(asked.values()) == {1}
    assert {k for k, what in asked if what == "delay"} == {d["key"] for d in rows}


def test_a_tie_in_the_queue_is_not_settled_by_the_id():
    """Two alike in day and dollars, and one place. The ids change hands when a deduction joins; the keys do not."""
    day = date(2024, 5, 1)
    ds = lambda ids: [dict(id=i, key=k, day=day, ready=day, amount=50.0) for i, k in zip(ids, ("Ka", "Kb"))]  # noqa: E731
    first = [sd.file_queue(ds(ids), {(2024, 5): 1})[0][0]["key"] for ids in (("1", "2"), ("2", "1"))]
    assert first[0] == first[1]


ORDER_ROWS = [("O1", "RET-A", date(2024, 1, 1)), ("O2", "RET-B", date(2024, 1, 1)), ("O3", "RET-A", date(2024, 1, 2)), ("O4", "RET-A", date(2024, 1, 2))]
DEDUCTION_ROWS = [("D1", "O1", "other", date(2024, 2, 1), Decimal("5.10")), ("D2", "O4", "other", date(2024, 2, 1), Decimal("5.10")),
                  ("D3", "O4", "other", date(2024, 2, 1), Decimal("5.10")), ("D4", "O4", "short_ship", date(2024, 2, 1), Decimal("5.10"))]


class Raw:
    """Answers read_keys' two reads."""

    def __init__(self, orders, deductions):
        self.rows = {"_orders": orders, "_deductions": deductions}

    def execute(self, sql):
        self.answer = next(rows for name, rows in self.rows.items() if f"raw.retailer{name} ORDER BY" in sql)

    def fetchall(self):
        return self.answer


def test_a_deductions_key_is_what_it_is_and_holds_when_an_order_joins():
    """Ruling 20261224-1830, first addition: the order's part is no number that shifts. The order that joins is first, and every id moves up by one."""
    was = read_keys(Raw(ORDER_ROWS, DEDUCTION_ROWS), "retailer")
    assert was == {"D1": "RET-A:2024-01-01:1:other:2024-02-01:1", "D2": "RET-A:2024-01-02:2:other:2024-02-01:1",
                   "D3": "RET-A:2024-01-02:2:other:2024-02-01:2", "D4": "RET-A:2024-01-02:2:short_ship:2024-02-01:1"}
    up = lambda i: f"{i[0]}{int(i[1:]) + 1}"  # noqa: E731
    orders = [("O1", "RET-C", date(2024, 1, 1)), *((up(i), *rest) for i, *rest in ORDER_ROWS)]
    rows = [("D1", "O1", "other", date(2024, 2, 1), Decimal("7")), *((up(i), up(o), *rest) for i, o, *rest in DEDUCTION_ROWS)]
    now = read_keys(Raw(orders, rows), "retailer")
    assert {i: now[up(i)] for i in was} == was and len(set(now.values())) == 5


# ---------------------------------------------------------------- the draw gives each tier's rate (ruling 20261225-0700, section 6)
#: A4.07's won share and half its partial share, by evidence; the run's gates hold a built world to the same
CENTRES = {"strong": 0.625, "moderate": 0.275, "weak": 0.125}


def _off_centre(n: int = 8000) -> set[str]:
    """The tiers whose recovery over `n` made-up deductions of $100 is more than four standard errors from its centre."""
    off = set()
    for tier, centre in CENTRES.items():
        got = [(sd.outcome_of({"key": ("made up", tier, i), "amount": 100.0}, tier, False)[1] or 0.0) / 100 for i in range(n)]
        mean = sum(got) / n
        error = (sum((x - mean) ** 2 for x in got) / (n - 1) / n) ** 0.5
        if abs(mean - centre) > 4 * error:
            off.add(tier)
    return off


def test_a_disputes_outcome_gives_each_evidence_tier_its_rate():
    assert _off_centre() == set()


@pytest.mark.parametrize("tier", CENTRES)
def test_a_tier_that_wins_five_points_too_often_is_caught(monkeypatch, tier):
    w = sd.EVIDENCE_OUTCOME_WEIGHTS
    monkeypatch.setattr(sd, "EVIDENCE_OUTCOME_WEIGHTS", {**w, tier: {**w[tier], "won": w[tier]["won"] + 0.05, "lost": w[tier]["lost"] - 0.05}})
    assert _off_centre() == {tier}
