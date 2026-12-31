"""What every band test measured, at every run seed (owner, 2026-11-14).

A band test passes or fails; U7 needs the value it tested. Each entry below
measures what one band test measures, one row per key (a tier, a channel, a
partner, a SKU, or the whole world), with that key's band as the test types it
today. The multi-seed runner saves these rows for every seed whose models built,
including a seed whose dbt tests failed, so U7 can restate each seed-0-tuned
band from its spread across the 30 seeds (spec:DECISIONS#u2-guard-trips).

Each query restates its test's arithmetic; `tests/test_band_measures.py` pins
that every band test has an entry and, on the harness, that the keys out of
band here are exactly the rows the test itself returns.
"""
from __future__ import annotations

import json
import statistics
from pathlib import Path

#: U13's 30-seed run's value at every seed that built, for each band centred on the registry (spec ruling 17(a)).
SEED_VALUES = json.loads((Path(__file__).parent / "fixtures" / "band_values_30seeds.json").read_text(encoding="utf-8"))

#: Wide sanity bounds with no registered centre: typed, and disclosed (17(a)). Supplier fees against goods is
#: check (2) of the invoices-vs-COGS split (18(a)); no registry row prints a co-packer fee share, so its bound is
#: the +/-2% the fee draws are modelled inside (generation/seed_costing.py).
SANITY_BOUNDS = {"supplier_fees_vs_goods": {"all": (-0.02, 0.02)}}


def registry_centre(name: str) -> dict[str, float]:
    """17(a)'s centre, from the registry: a tier's recovery is A4.07's won share plus its partial share at the
    midpoint of A6.20's partial range, pending recovering nothing (both keyed constants in seed_config)."""
    if name != "dispute_recovery_rate":
        raise KeyError(f"{name}: no registry centre")
    import sys
    generation = str(Path(__file__).resolve().parent.parent / "generation")
    if generation not in sys.path:  # seed_runs.py runs as a script, outside pytest's pythonpath
        sys.path.append(generation)
    from seed_config import EVIDENCE_OUTCOME_WEIGHTS as W, PARTIAL_RECOVERY_RANGE as R
    return {t: round(W[t]["won"] + W[t]["partial"] * (R[t][0] + R[t][1]) / 2, 5) for t in W}


def seed_band(centre: float, values) -> tuple[float, float]:
    """Where one seed's value is recorded as a miss: the registry centre +/- 1.96 sd, sd across the run's seeds.
    The dbt test warns there and never fails; the gate is the cross-seed mean's (seed_runs.py, 17(a))."""
    half = 1.96 * statistics.stdev(values)
    return round(centre - half, 5), round(centre + half, 5)


def restated(name: str) -> dict[str, tuple[float, float]]:
    """Each key's band as its test types it."""
    if name in SANITY_BOUNDS:
        return dict(SANITY_BOUNDS[name])
    centres = registry_centre(name)
    return {k: seed_band(centres[k], list(v.values())) for k, v in SEED_VALUES["values"][name].items()}


def _values_sql(name: str) -> str:
    return ", ".join(f"('{k}', {lo}, {hi})" for k, (lo, hi) in restated(name).items())


# name -> (the test it measures, SQL returning key, value, lo, hi)
MEASURES: dict[str, tuple[str, str]] = {
    "dispute_recovery_rate": ("cinderhaven/tests/assert_dispute_recovery_rates_in_band.sql", f"""
        with band(tier, lo, hi) as (values {_values_sql("dispute_recovery_rate")}),
        disputed as (
            select disp.evidence_quality, disp.recovered_amount, disp.disputed_amount
            from public_staging.stg_retailer_disputes disp
            where not disp.filed_late
            union all
            select disp.evidence_quality, disp.recovered_amount, disp.disputed_amount
            from public_staging.stg_distributor_disputes disp
            where not disp.filed_late)
        select b.tier, b.rate, c.lo, c.hi
        from (select evidence_quality as tier,
                     sum(coalesce(recovered_amount, 0)) / nullif(sum(disputed_amount), 0) as rate
              from disputed group by evidence_quality) b
        join band c on c.tier = b.tier"""),
    "channel_contribution_margin": ("cinderhaven/tests/assert_channel_contribution_margin_in_band.sql", """
        select channel, contribution_margin / gross_revenue,
               case when channel = 'Amazon' then -0.009 else 0.05 end,
               case when channel = 'Amazon' then 0.098 else 0.85 end
        from public_marts.mart_channel_contribution where gross_revenue > 0"""),
    "fill_rate": ("cinderhaven/tests/assert_fill_rate_in_band.sql", """
        with f as (
            select o.retailer_id as partner_id, sum(o.total_units) as ordered, sum(f.units_filled) as filled
            from public_staging.stg_retailer_orders o
            join public_staging.stg_retailer_shipments s on o.order_id = s.order_id
            left join (select l.shipment_id, sum(least(l.units_shipped, ol.units_current)) as units_filled from public_staging.stg_retailer_shipment_lines l
                       join public_staging.stg_retailer_shipments x using (shipment_id) join public_staging.stg_retailer_order_lines ol
                       on ol.order_id = x.order_id and ol.sku = l.sku group by 1) f on f.shipment_id = s.shipment_id group by o.retailer_id
            union all
            select o.distributor_id, sum(o.total_units), sum(f.units_filled)
            from public_staging.stg_distributor_orders o
            join public_staging.stg_distributor_shipments s on o.order_id = s.order_id
            left join (select l.shipment_id, sum(least(l.units_shipped, ol.units_current)) as units_filled from public_staging.stg_distributor_shipment_lines l
                       join public_staging.stg_distributor_shipments x using (shipment_id) join public_staging.stg_distributor_order_lines ol
                       on ol.order_id = x.order_id and ol.sku = l.sku group by 1) f on f.shipment_id = s.shipment_id group by o.distributor_id)
        select partner_id, filled::numeric / ordered, 0.85, 1.0 from f where ordered > 0"""),
    "sku_loaded_margin": ("cinderhaven/tests/assert_sku_loaded_margin_in_band.sql", """
        select sku, loaded_margin_pct, -0.50, 0.90
        from public_intermediate.int_loaded_contribution_by_sku where loaded_margin_pct is not null"""),
    "product_cost_margin": ("cinderhaven/tests/assert_product_cost_margin_in_band.sql", """
        select c.sku, 1 - sum(c.units_basis * c.fully_loaded_cost_per_unit)
                          / (sum(c.units_basis) * max(d.wholesale_price)), -0.50, 0.90
        from public_marts.mart_product_costs c join public_marts.dim_products d on d.sku = c.sku
        group by c.sku having sum(c.units_basis) > 0"""),
    "trade_leakage_rate": ("cinderhaven/tests/assert_trade_leakage_rate_in_band.sql", """
        with l as (
            select (select sum(deduction_amount) from public_intermediate.int_all_deductions where not inside_trade_allowance)
                 + (select sum(chargeback_amount) from public_staging.stg_retailer_chargebacks)
                 + (select sum(chargeback_amount) from public_staging.stg_distributor_chargebacks) as leakage,
                   (select sum(least(l.units_shipped, ol.units_current) * ol.unit_price) from public_staging.stg_retailer_shipment_lines l
                    join public_staging.stg_retailer_shipments s using (shipment_id)
                    join public_staging.stg_retailer_order_lines ol on ol.order_id = s.order_id and ol.sku = l.sku)
                 + (select sum(least(l.units_shipped, ol.units_current) * ol.unit_price) from public_staging.stg_distributor_shipment_lines l
                    join public_staging.stg_distributor_shipments s using (shipment_id)
                    join public_staging.stg_distributor_order_lines ol on ol.order_id = s.order_id and ol.sku = l.sku)
                   as invoiced)
        select 'wholesale', leakage / invoiced, 0.01, 0.09 from l where invoiced > 0"""),
    "lot_cost_vs_cogs": ("tests/test_costing_integrity.sql", """
        with t as (select (select sum(r.lot_cost * s.units / r.units_produced)
                           from costing.fct_lot_shipments s
                           join costing.dim_inventory_lots l using (lot_code)
                           join costing.fct_production_runs r using (run_id)) as billed_sold,
                          (select sum(units_basis * manufactured_cost_per_unit)
                           from costing.fct_product_costs) as cogs)
        select 'all', (billed_sold - cogs) / nullif(cogs, 0), -0.0001, 0.0001 from t"""),
    "supplier_fees_vs_goods": ("tests/test_supplier_fees.sql", f"""
        select t.* , b.lo, b.hi from (select 'all', (sum(invoice_amount) - sum(goods_amount)) / nullif(sum(goods_amount), 0)
        from costing.fct_supplier_invoices) t, (values {_values_sql("supplier_fees_vs_goods")}) b(k, lo, hi)"""),
}


def measure(conn) -> dict[str, dict[str, list]]:
    """{measure: {key: [value, lo, hi]}} on the instance `conn` reads."""
    out: dict[str, dict[str, list]] = {}
    with conn.cursor() as cur:
        for name, (_, sql) in MEASURES.items():
            cur.execute(sql)
            out[name] = {str(k): [None if v is None else float(v), float(lo), float(hi)]
                         for k, v, lo, hi in cur.fetchall()}
    return out


def out_of_band(measures: dict[str, dict[str, list]]) -> dict[str, list[str]]:
    """{measure: keys outside their band}, measures with none left out."""
    out = {}
    for name, rows in measures.items():
        bad = sorted(k for k, (v, lo, hi) in rows.items() if v is None or not lo <= v <= hi)
        if bad:
            out[name] = bad
    return out


def spread(entries: list[dict]) -> dict[str, dict[str, dict]]:
    """U7's work list from saved seed entries: per measure and key, the observed
    min and max across the seeds that measured it, and the seeds out of band."""
    out: dict[str, dict[str, dict]] = {}
    for e in entries:
        for name, rows in (e.get("measures") or {}).items():
            for key, (v, lo, hi) in rows.items():
                s = out.setdefault(name, {}).setdefault(key, {"min": None, "max": None, "band": [lo, hi],
                                                             "seeds": 0, "out_of_band_seeds": []})
                s["seeds"] += 1
                if v is None or lo is not None and not lo <= v <= hi:   # no band: a finding, reported only
                    s["out_of_band_seeds"].append(e["seed"])
                if v is not None:
                    s["min"] = v if s["min"] is None else min(s["min"], v)
                    s["max"] = v if s["max"] is None else max(s["max"], v)
    return out
