"""Disputes under one clerk's filing capacity (plan U13; N23): both wholesale channels, one queue.

A deduction is ready to file once its evidence is assembled (the filing delay). Each month the clerk files the largest
ready deductions first (A9.19), whatever their validity, up to the month's share of A9.06's disputes a year, which
already nets A4.11's November-December cut. What Q4 leaves waits for the new year; the backlog clears by the end of
March, and a prior-year deduction still unfiled then is never filed. A filing past its account's window (A4.10) is
denied automatically and still takes labor. The filing rate is what comes out: nothing here sets it (A4.06).

The outcome does depend on validity (the owner's Option 1, 2026-12-20 and 2026-12-23; plan U11 slice 7), through the evidence alone. Every
deduction Cinderhaven deserved is fought on weak evidence, the types where no paper matters included. A partner's mistake is fought on the
paper its claim turns on (CLAIM_FACTOR): strong when that paper exists, because the record contradicts the claim. A lost paper stays lost: a
mistake Cinderhaven cannot show is weak. The tier is still the weakest factor. A partner's own mistake is invalid; everything else has a Cinderhaven event or a structural term behind
it and is valid. raw never says which: no column, note or missing document names it. A load has one proof of delivery, so every dispute
about it shows the same one.

Each dispute draws for itself (owner, 2026-12-24; ruling 20261224-1745): a stream of its own for each of its delay, outcome, partial share,
closing day, hours, phone and evidence, keyed on what the deduction is (seed_deductions.deduction_keys). One deduction more redraws no other
dispute. Two things stay shared on purpose (ruling 20261226-0500): the clerk's queue, where a larger deduction can take
another's place in a month, and labor's hours, scaled so that a year's mean is A4.12's.

It runs after seed_retailer.py and seed_distributor.py and reads their rows back, because the two channels share the
capacity.
"""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import date, timedelta
from statistics import NormalDist

import psycopg2

import realism_bundle
import seed_deductions
import seed_trade_claims
from seed_config import (
    DATABASE_URL, DISPUTE_CLOSE_DAYS, DISPUTE_METHOD_PHONE_P, DISPUTE_WINDOW_DAYS, EVIDENCE_DQ_STRONG_MIN,
    EVIDENCE_DQ_WEAK_MAX, EVIDENCE_FILING_MODERATE_DAYS, EVIDENCE_FILING_STRONG_DAYS, EVIDENCE_OUTCOME_WEIGHTS,
    EVIDENCE_SEED, FILING_BACKLOG_CLEARS, FILING_DELAY_BUCKET_DAYS, FILING_DELAY_P, LABOR_HOURS_BY_TIER,
    PACK_VERIFICATION_TIER, PARTIAL_RECOVERY_RANGE, PROOF_SEED, Q4_FILING_BACKLOG_MULT, Q4_FILING_MONTHS,
    RET_POD_STATE_P, RETAILERS, WINDOW_END, WINDOW_START, compute_defect_profile, keyed_rng,
)
from seed_case_pack import filed_on_its_day
from seed_error_injection import PARTNER_ERRORS
from seed_ladder import PERCENT
from seed_retailer import LTL_CARRIERS, copy_rows

TIERS = ("strong", "moderate", "weak")
MONTHS = range(1, 13)
CENT_PLACES = 2
P90 = 0.9                # a band is read as a log-normal's p10-p90 (A10.17's width rule)
#: PROVISIONAL, owed to A4.34 as a new key and signed at U11's close: deduction type -> the factor its own claim turns on, from the
#: spec's docs/plans/u11-working/validity-in-dispute-outcomes.md. A type that is not here (`other`, and the old promo billbacks until
#: slice 9 writes trade claims) has no factor, and neither has a distributor's claim on one a distributor's dispute does not have
#: (`asn`, `pack`): a partner's mistake there keeps the tier its papers give it, and a deserved deduction is weak like any other.
CLAIM_FACTOR = {
    "pricing_error": "data", "post_audit": "data",
    "receiving_miscount": "pack", "overage": "pack",
    "short_ship": "pod", "late_otif": "pod", "damaged_unsaleables": "pod", "spoilage_shortdated": "pod",
    "label_pallet_asn": "asn",
}
COLUMNS = {
    "raw.retailer_disputes": ["dispute_id", "deduction_id", "filed_date", "filing_method", "evidence_quality",
                              "outcome", "recovered_amount", "closed_date", "labor_hours", "filed_late", "disputed_amount"],
    "raw.retailer_dispute_evidence": ["dispute_id", "evidence_type", "was_submitted", "was_required", "format",
                                      "notes"],
    "raw.distributor_disputes": ["dispute_id", "deduction_id", "filed_date", "evidence_quality", "outcome",
                                 "recovered_amount", "closed_date", "labor_hours", "filed_late", "disputed_amount"],
}


def weakest(*tiers: str) -> str:
    """The evidence tier is the weakest of its factors."""
    return max(tiers, key=TIERS.index)


def data_tier(score: int) -> str:
    return "strong" if score >= EVIDENCE_DQ_STRONG_MIN else "weak" if score < EVIDENCE_DQ_WEAK_MAX else "moderate"


def filing_tier(days: int) -> str:
    return ("strong" if days <= EVIDENCE_FILING_STRONG_DAYS
            else "moderate" if days <= EVIDENCE_FILING_MODERATE_DAYS else "weak")


def filing_delay(u: float) -> int:
    """One uniform draw to the days from a deduction to its evidence being ready, uniform inside each bucket."""
    before = 0.0
    for i, p in enumerate(FILING_DELAY_P):
        if u < before + p or i == len(FILING_DELAY_P) - 1:
            return i * FILING_DELAY_BUCKET_DAYS + 1 + min(int((u - before) / p * FILING_DELAY_BUCKET_DAYS),
                                                          FILING_DELAY_BUCKET_DAYS - 1)
        before += p


def month_capacity(bundle) -> dict[tuple[int, int], int]:
    """Disputes the clerk can file by (year, month): A9.06's year, A4.11's months at A4.11's multiple of the others."""
    out = {}
    for t, year_total in enumerate(bundle.constant("group10_floors", "DISPUTE_CAPACITY")):
        weight = {m: Q4_FILING_BACKLOG_MULT if m in Q4_FILING_MONTHS else 1.0 for m in MONTHS}
        shares = {m: w / sum(weight.values()) * PERCENT for m, w in weight.items()}
        counts = bundle.largest_remainder(shares, int(year_total))
        out.update({(WINDOW_START.year + t, m): n for m, n in counts.items()})
    return out


def _month_end(year: int, month: int) -> date:
    return date(year + month // len(MONTHS), month % len(MONTHS) + 1, 1) - timedelta(days=1)


def file_queue(deductions, capacity) -> list[tuple[dict, date]]:
    """The deductions filed, each with its filing date. `deductions` are dicts with id, key, day, amount, ready (a date). A tie
    goes by the key: an id would let one deduction more change it."""
    waiting, filed = sorted(deductions, key=lambda d: (d["ready"], d["key"])), []
    for (year, month), slots in sorted(capacity.items()):
        first, last = date(year, month, 1), _month_end(year, month)
        if month > FILING_BACKLOG_CLEARS:      # last year's backlog is cleared or abandoned by the end of March
            waiting = [d for d in waiting if d["day"].year >= year]
        ready = sorted((d for d in waiting if d["ready"] <= last), key=lambda d: (-d["amount"], d["key"]))[:slots]
        for i, d in enumerate(ready):          # work carried into the month is spread across it
            filed.append((d, max(d["ready"], first + timedelta(days=i * last.day // max(len(ready), 1)))))
        taken = {d["id"] for d in ready}
        waiting = [d for d in waiting if d["id"] not in taken]
    return sorted(filed, key=lambda f: (f[1], f[0]["key"]))


def is_late(account: str, days: int) -> bool:
    """Past the account's own window (A4.10). No row registers Costco's or DPI's, so neither has a late filing."""
    return account in DISPUTE_WINDOW_DAYS and days > DISPUTE_WINDOW_DAYS[account]


def close_days(u: float) -> int:
    """Days to resolve a dispute: A4.12's band read as a log-normal's p10-p90 (A10.17's width rule)."""
    lo, hi = DISPUTE_CLOSE_DAYS
    middle, top = math.sqrt(lo * hi), NormalDist().inv_cdf(P90)
    return round(middle * math.exp(math.log(hi / middle) / top * NormalDist().inv_cdf(u)))


def draws(d: dict, what: str):
    """The deduction's own stream for one thing about its dispute."""
    return keyed_rng(EVIDENCE_SEED, d["key"], what)


def outcome_of(d: dict, tier: str, late: bool) -> tuple[str, float | None]:
    """A4.07's outcome for the tier, its dollars on A6.20's range; a late filing is denied whatever its evidence."""
    amount = d["amount"]
    weights = EVIDENCE_OUTCOME_WEIGHTS[tier]
    outcome = draws(d, "outcome").choices(list(weights), weights=list(weights.values()))[0]
    share = draws(d, "share").uniform(*PARTIAL_RECOVERY_RANGE[tier])
    if late:
        return "lost", 0.0
    return outcome, {"won": amount, "partial": round(amount * share, CENT_PLACES), "lost": 0.0, "pending": None}[outcome]


def labor_by_year(filings, hours_each: float) -> dict[str, float]:
    """Each filing's hours: the tier's band gives the shape, and each year's mean is A4.12's hours a dispute."""
    by_year = defaultdict(list)
    for f in filings:
        by_year[f["filed"].year].append(f)
    out = {}
    for year in by_year.values():
        scale = hours_each * len(year) / sum(f["hours"] for f in year)
        out.update({f["id"]: round(f["hours"] * scale, CENT_PLACES) for f in year})
    return out


def proof_of(load: str, carrier: str, delivered: bool) -> str:
    """A load's proof of delivery at its carrier's rates (A4.34): clean is strong, partial moderate, missing weak. One a load, whoever
    disputes it, drawn on what its order is (seed_deductions.order_names; an order ships once). A load that has not arrived has none."""
    if not delivered:
        return "weak"
    clean, partial, _ = RET_POD_STATE_P["ltl" if carrier in LTL_CARRIERS else "parcel"]
    u = keyed_rng(PROOF_SEED, load).random()
    return "strong" if u < clean else "moderate" if u < clean + partial else "weak"


def claim_tier(factor: str, natural: str, invalid: bool) -> str:
    """The factor a claim turns on. A false claim is beaten by any paper that exists, a partial proof, a late ship notice or a count by hand
    included. A weak proof, notice or pack check is one that is not there. The product data always exists, however poor its score."""
    return "strong" if invalid and (factor == "data" or natural != "weak") else "weak"


def evidence_rows(rng, dispute_id: str, d: dict) -> list[tuple]:
    """A retailer dispute's evidence, its POD and ASN states as assembled, so dbt can recompute the factors. The papers are
    the ones on file whether the claim is true or not: a clean POD can be what proves the claim."""
    kind, timed = d["type"], ("short_ship", "late_otif")
    rows = [(dispute_id, "invoice", True, True, rng.choice(["PDF", "EDI"]), None),
            (dispute_id, "POD", d["pod"] != "weak", kind in timed + ("damaged_unsaleables", "spoilage_shortdated"), "PDF",
             "partial" if d["pod"] == "moderate" else None)]
    if d["asn_sent"]:
        rows.append((dispute_id, "ASN", True, False, "EDI", None))
    rows.append((dispute_id, "label_scan" if d["pack_ver"] == "scan_verified" else "pack_photo", True, False,
                 rng.choice(["PNG", "PDF"]), None))
    if kind in timed:
        rows.append((dispute_id, "BOL", True, True, "PDF", None))
    if kind == "pricing_error":
        rows.append((dispute_id, "price_confirmation", True, True, rng.choice(["PDF", "CSV"]), None))
    return rows


def plan(retailer, distributor, bundle) -> dict[str, list[tuple]]:
    """Every row of COLUMNS' tables. Each input deduction is a dict: id, key, account, type, amount (what is disputed of it), day, load (its order's name), delivered,
    sku, carrier, invalid (the partner's own mistake), and for a retailer asn_sent, asn_late and pack_ver. Proof of delivery is
    its shipment's, in both channels (A4.34)."""
    quality = compute_defect_profile()
    queue = []
    for d in (*retailer, *distributor):
        d = dict(d, ready=d["day"] + timedelta(days=filing_delay(draws(d, "delay").random())))
        factors = {"data": data_tier(quality[d["sku"]]["quality_score"])}
        factors["pod"] = d["pod"] = proof_of(d["load"], d["carrier"], d["delivered"])
        if "asn_sent" in d:
            factors["asn"] = "weak" if not d["asn_sent"] else "moderate" if d["asn_late"] else "strong"
            factors["pack"] = PACK_VERIFICATION_TIER.get(d["pack_ver"], "weak")
        claim = CLAIM_FACTOR.get(d["type"])
        if claim in factors:
            factors[claim] = claim_tier(claim, factors[claim], d["invalid"])
        elif not d["invalid"]:
            factors["claim"] = "weak"      # no paper matters, and a deserved deduction is still one nobody wins (owner, 2026-12-23)
        queue.append(dict(filed_on_its_day(d), evidence=weakest(*factors.values())))

    filings = []
    for d, filed in file_queue(queue, month_capacity(bundle)):
        days = (filed - d["day"]).days
        tier, late = weakest(d["evidence"], filing_tier(days)), is_late(d["account"], days)
        outcome, recovered = outcome_of(d, tier, late)
        closed = filed + timedelta(days=close_days(draws(d, "close").random()))
        filings.append(dict(d, filed=filed, tier=tier, late=late, outcome=outcome, recovered=recovered,
                            closed=closed if outcome != "pending" and closed <= WINDOW_END else None,
                            hours=draws(d, "hours").uniform(*LABOR_HOURS_BY_TIER[tier]), phone=draws(d, "phone").random()))
    hours = labor_by_year(filings, bundle.constant("group9_ledger", "DISPUTE_HOURS"))

    method = {r["retailer_id"]: r["dispute_method"] for r in RETAILERS}
    out = {table: [] for table in COLUMNS}
    for f in filings:
        tail = (f["outcome"], f["recovered"], f["closed"], hours[f["id"]], f["late"], f["amount"])
        if "asn_sent" in f:
            dispute_id = f"RDISP-{len(out['raw.retailer_disputes']) + 1:05d}"
            how = "phone" if f["phone"] < DISPUTE_METHOD_PHONE_P else method[f["account"]]
            out["raw.retailer_disputes"].append((dispute_id, f["id"], f["filed"], how, f["tier"]) + tail)
            out["raw.retailer_dispute_evidence"] += evidence_rows(draws(f, "evidence"), dispute_id, f)
        else:
            dispute_id = f"DDISP-{len(out['raw.distributor_disputes']) + 1:05d}"
            out["raw.distributor_disputes"].append((dispute_id, f["id"], f["filed"], f["tier"]) + tail)
    return out


#: one row a deduction: its order's shipment and its largest line's SKU. Slotting is agreed spend, never disputed. `invalid` is read from
#: truth and stays here: a deduction with no error behind it, or one that is not the partner's own, is valid.
READ = {
    "retailer": """
        select d.deduction_id as id, d.retailer_id as account, d.deduction_type as type, d.amount::float as amount,
               d.deduction_date as day, d.order_id as load, s.delivery_date is not null as delivered, s.carrier, s.asn_sent,
               coalesce(s.asn_sent_late, false) as asn_late, p.pack_verification as pack_ver, l.sku,
               m.errors is not null as invalid, m.errors
        from raw.retailer_deductions d
        left join (select e.deduction_id, array_agg(e.error_type) as errors from truth.deduction_errors e
                   where e.actor = any(%(partners)s) group by 1) m on m.deduction_id = d.deduction_id
        join raw.retailer_shipments s using (order_id)
        left join raw.retailer_pack_records p using (order_id)
        join (select distinct on (order_id) order_id, sku from raw.retailer_order_lines
              order by order_id, line_total desc, sku) l using (order_id)
        where d.deduction_type <> 'slotting'""",
    "distributor": """
        select d.deduction_id as id, d.distributor_id as account, d.deduction_type as type, d.amount::float as amount,
               d.deduction_date as day, d.order_id as load, s.delivery_date is not null as delivered, s.carrier, l.sku,
               m.errors is not null as invalid, m.errors
        from raw.distributor_deductions d
        left join (select e.deduction_id, array_agg(e.error_type) as errors from truth.deduction_errors e
                   where e.actor = any(%(partners)s) group by 1) m on m.deduction_id = d.deduction_id
        join raw.distributor_shipments s using (order_id)
        join (select distinct on (order_id) order_id, sku from raw.distributor_order_lines
              order by order_id, line_total desc, sku) l using (order_id)
        where d.deduction_type <> 'slotting'""",
}


def read(cur, channel: str, bundle=None) -> list[dict]:
    """The channel's deductions Cinderhaven can dispute. Once trade claims are written, a right one is not among them and a wrong one comes at
    the dollars that were wrong (seed_trade_claims.argued)."""
    cur.execute(READ[channel], {"partners": list(PARTNER_ERRORS)})
    names = [c[0] for c in cur.description]
    rows = [dict(zip(names, r)) for r in cur.fetchall()]
    cur.execute(f"select count(*) from raw.{channel}_deductions where deduction_type <> 'slotting'")
    want = cur.fetchone()[0]
    if len(rows) != want or len({r["id"] for r in rows}) != want:
        raise RuntimeError(f"{channel}: {want} deductions, {len(rows)} read with their order's shipment")
    names = seed_deductions.read_names(cur, channel)
    keys = seed_deductions.read_keys(cur, channel)      # on the deduction as it was written, before a claim comes down to what is argued of it
    rows = [dict(r, key=keys[r["id"]], load=names[r["load"]]) for r in rows]
    return seed_trade_claims.argued(rows, bundle) if seed_trade_claims.CLAIMS_ON else rows


def main():
    print("Connecting to Postgres...")
    conn = psycopg2.connect(DATABASE_URL)
    conn.autocommit = False
    cur = conn.cursor()
    bundle = realism_bundle.load()
    tables = plan(read(cur, "retailer", bundle), read(cur, "distributor", bundle), bundle)
    for table, rows in tables.items():
        copy_rows(cur, table, COLUMNS[table], rows)
        print(f"  {table}: {len(rows)} rows")
    conn.commit()
    print("\nDisputes committed.")
    cur.close()
    conn.close()


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
