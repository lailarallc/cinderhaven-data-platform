{{ config(severity='warn') }}
-- Per-tier effective dispute recovery outside its band
-- (combined wholesale: retailer + distributor disputes in one pool,
-- the Group D verification grain).
--
-- Disputes filed in time only: A4.07's weights say what evidence earns, and A4.10
-- denies a late filing whatever its evidence (ruled by the reviewer, 2026-12-17, for
-- owner review). Late filings have their own hard check, tests/late_filings.py.
--
-- Effective recovery rate = recovered dollars / disputed deduction
-- dollars for the tier. Pending disputes recover nothing yet but their
-- dollars stay in the denominator: the design's definition
-- ("recovered dollars / disputed dollars for that tier").
--
-- Centre, from the registry: A4.07's won share plus its partial share
-- at the midpoint of A6.20's 40-60% (spec ruling 5(a)):
--   strong 62.5% / moderate 27.5% / weak 12.5%.
--
-- Spec ruling 17(a): one seed's miss is recorded, never failed, so this
-- test warns. The band below is centre +/- 1.96 sd, sd across U13's
-- 30-seed run (tests/band_measures.py); the gate is the cross-seed
-- mean's, centre +/- 1.96 sd / sqrt(n), in tests/seed_runs.py. A test
-- holds the numbers below to the rule; never edit one by hand.

with band as (
    select * from (values
        ('weak', 0.09257, 0.15743),
        ('moderate', 0.24693, 0.30307),
        ('strong', 0.58423, 0.66577)
    ) as t (tier, lo, hi)
),

disputed as (
    select disp.evidence_quality, disp.recovered_amount,
           ded.deduction_amount
    from {{ ref('stg_retailer_disputes') }} disp
    join {{ ref('stg_retailer_deductions') }} ded
        on ded.deduction_id = disp.deduction_id
    where not disp.filed_late

    union all

    select disp.evidence_quality, disp.recovered_amount,
           ded.deduction_amount
    from {{ ref('stg_distributor_disputes') }} disp
    join {{ ref('stg_distributor_deductions') }} ded
        on ded.deduction_id = disp.deduction_id
    where not disp.filed_late
),

by_tier as (
    select
        evidence_quality as tier,
        sum(coalesce(recovered_amount, 0)) as recovered_dollars,
        sum(deduction_amount) as disputed_dollars,
        sum(coalesce(recovered_amount, 0)) / nullif(sum(deduction_amount), 0)
            as effective_rate
    from disputed
    group by evidence_quality
)

select
    b.tier,
    b.recovered_dollars,
    b.disputed_dollars,
    round(b.effective_rate, 4) as effective_rate,
    c.lo,
    c.hi
from by_tier b
join band c on c.tier = b.tier
where b.effective_rate < c.lo or b.effective_rate > c.hi
