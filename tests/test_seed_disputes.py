"""One clerk's filing capacity over both wholesale channels (plan U13). Fast tier: no database."""
import re
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import pytest
import yaml

import realism_bundle
import seed_config as sc
import seed_disputes as sd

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
                         sku=sc.ALL_SKUS[n % len(sc.ALL_SKUS)]["sku"])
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
    ds = [dict(id=str(i), day=day, ready=day + timedelta(days=2), amount=a) for i, a in enumerate((5, 50, 500, 40))]
    assert [d["amount"] for d, _ in sd.file_queue(ds, {(2024, 5): 2})] == [500, 50]


def test_what_q4_leaves_is_filed_by_the_end_of_march_or_never():
    day = date(2023, 12, 1)
    ds = [dict(id=str(i), day=day, ready=day, amount=100 - i) for i in range(4)]
    filed = sd.file_queue(ds, {(2023, 12): 1, (2024, 1): 1, (2024, 3): 1, (2024, 4): 5})
    assert [f.month for _, f in filed] == [12, 1, 3]


@pytest.mark.parametrize("carrier,kind", [("UPS", "parcel"), ("LTL Freight", "ltl")])
def test_a_distributors_proof_of_delivery_is_drawn_at_its_carriers_rates(bundle, carrier, kind, monkeypatch):
    """A4.34, both channels: a delivered distributor order can still lack clean proof."""
    sku = sc.ALL_SKUS[0]["sku"]
    monkeypatch.setattr(sd, "data_tier", lambda score: "strong")
    monkeypatch.setattr(sd, "filing_tier", lambda days: "strong")
    rows = [dict(id=f"D-{i:06d}", key=f"K-{i:06d}", account="DIST-UNFI", type="damaged", amount=100.0, day=date(2024, 5, 1), delivered=True,
                 carrier=carrier, sku=sku) for i in range(8000)]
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
