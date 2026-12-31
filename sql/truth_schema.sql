-- truth: what actually happened. QUARANTINED (plan U4; spec 04, 06).
--
-- Written by cinderhaven_generator only; read by cinderhaven_validator only.
-- The reader and dbt roles hold no USAGE here. Requires sql/truth_roles.sql.
-- Rebuilt from DDL on every run, like every other generated schema.
--
-- No cross-schema FOREIGN KEYs (see costing_schema.sql: DROP SCHEMA raw CASCADE
-- would silently drop them). Links to raw are by id, checked by the suites.
--
-- The writers arrive later: U9 (price waterfall rows), U11 (injection,
-- corruption, promo, outage, defect rows), U7 (the suites that read them).

DROP SCHEMA IF EXISTS truth CASCADE;
CREATE SCHEMA truth;

-- R7: every injected operational error, its cost, and whether it was ever
-- detected (spec 06). detected_date NULL means never detected: the point.
CREATE TABLE truth.injection_ledger (
    injection_id             SERIAL PRIMARY KEY,
    -- U9's clamp and loss-leader rows are price_integrity; U7's R7 suite excludes them by name.
    row_class                TEXT NOT NULL CHECK (row_class IN ('injected_error', 'price_integrity')),
    occurred_date            DATE NOT NULL,
    actor                    TEXT NOT NULL CHECK (actor IN ('cinderhaven_staff', 'retailer', 'distributor',
                                 'carrier', 'dtc_customer', 'system', 'supplier')),
    actor_detail             TEXT,
    error_type               TEXT NOT NULL,
    entity_type              TEXT NOT NULL,
    entity_id                TEXT NOT NULL,
    magnitude                NUMERIC(14,4),
    expected_cost            NUMERIC(12,2),
    detected_date            DATE,
    -- A6.09's mix: raw.error_events' values plus undetected; NULL while unresolved at window end.
    resolution               TEXT CHECK (resolution IN ('corrected', 'corrected_after_consequence',
                                 'disputed_won', 'disputed_partial', 'disputed_lost', 'written_off', 'undetected')),
    error_event_id           INTEGER,           -- raw.error_events.error_id when detected
    -- R10's counterfactual layer (spec 01). preventable_by is A6.14's closed set;
    -- NULL is a price_integrity row's alone: an injected error always names its control, or 'none' (owner, u7-start 16(a); the CHECK below).
    preventable_by           TEXT CHECK (preventable_by IN ('item_setup_preflight', 'three_way_match',
                                 'deduction_validation', 'edi_reconciliation', 'receiving_audit',
                                 'po_acknowledgment', 'price_book_governance', 'none')),
    -- A6.12's ratio, cost when caught by the named control / cost when not caught
    -- (expected_cost), floored at 0.02: catching costs labor. Dollars are derived
    -- at read (cost_if_caught * expected_cost), never stored (owner, 2026-11-09).
    cost_if_caught           NUMERIC(5,4) CHECK (cost_if_caught >= 0.02),
    benchmark_detection_rate NUMERIC(5,4) CHECK (benchmark_detection_rate >= 0
                                 AND benchmark_detection_rate < 1),               -- A6.13, per control
    -- U11's three additions. NULL on U9's stale-price rows.
    never_detected           BOOLEAN,           -- drawn apart from the lag: false with no date is "not found yet"
    cost_borne_by            TEXT CHECK (cost_borne_by IN ('cinderhaven', 'partner')),       -- A6.08's two sides
    recurrence_of            INTEGER REFERENCES truth.injection_ledger (injection_id),       -- A6.17: the defect it repeats
    -- One error can hold many rows: the lines one stale price-file entry underbilled share a key. NULL where a row is its own
    -- error. Count errors by coalesce(error_key, injection_id::text), never rows; sum dollars over every row (owner queue 20261223-1730).
    error_key                TEXT CHECK (error_key <> ''),
    CHECK (error_type <> 'stale_price_own_file' OR error_key IS NOT NULL),
    CONSTRAINT injected_error_names_its_control CHECK (row_class <> 'injected_error' OR preventable_by IS NOT NULL),
    CHECK (detected_date IS NULL OR detected_date >= occurred_date),
    CHECK (never_detected IS NOT TRUE OR detected_date IS NULL),
    -- A3.11's record of a retail event's price: a cut stopped at wholesale, or one the retailer took below it at its own expense.
    -- Both are price_integrity rows on the event, and only the retailer funds a loss leader.
    CHECK (error_type NOT IN ('promo_clamp', 'loss_leader') OR (row_class = 'price_integrity' AND entity_type = 'promotion')),
    CHECK (error_type <> 'loss_leader' OR (actor = 'retailer' AND actor_detail IS NOT DISTINCT FROM 'retailer_funded'))
);

-- One row per raw row an injected error caused or changed (plan U11). An error's amounts add up to its expected_cost.
CREATE TABLE truth.injection_consequences (
    consequence_id  SERIAL PRIMARY KEY,
    injection_id    INTEGER NOT NULL REFERENCES truth.injection_ledger (injection_id),
    target_table    TEXT NOT NULL,
    key_columns     TEXT[] NOT NULL,
    row_key         TEXT[] NOT NULL,
    amount          NUMERIC(12,2) NOT NULL,
    prior_value     TEXT,               -- N26: what a restated row said before, and when it was restated
    restated_date   DATE,
    not_in_raw      TEXT CHECK (not_in_raw <> ''),      -- why no raw row holds the amount yet (a load still out at the window's end: its return
                                        -- freight is next year's bill). Whatever ties amounts to raw leaves these rows out
    CHECK (cardinality(key_columns) = cardinality(row_key))
);

-- R7's corruption pass: a correct record damaged in transit (spec 06), one row per change. Scored separately from
-- injection_ledger. It has no cost: damage that sets something off is an injected error. Taking every row back, the
-- last first, gives the pre-corruption world.
CREATE TABLE truth.corruption_ledger (
    corruption_id       SERIAL PRIMARY KEY,
    seam                TEXT NOT NULL,      -- A6.25's; the pass damages at no other rate
    root_cause          TEXT NOT NULL CHECK (root_cause IN ('rc1', 'rc2', 'rc3', 'rc4', 'rc5', 'rc6')),
    defect_type         TEXT NOT NULL,
    dama_dimension      TEXT NOT NULL,
    target_table        TEXT NOT NULL,
    target_pk           TEXT NOT NULL,
    target_column       TEXT,               -- NULL for a duplicated row
    original_value      TEXT,
    corrupted_value     TEXT,
    mutation            TEXT NOT NULL CHECK (mutation IN ('value', 'duplicate_row')),
    CHECK (mutation = 'duplicate_row' OR num_nulls(target_column, original_value, corrupted_value) = 0)
);

-- R8: the promo response the overlay used to hold, by component (spec 04), a chain's week at a time (store_id is then NULL). On a size
-- and week the event covers, the first five add up to what the chain sold. `on_deal` is the units sold at the promoted price, a part of
-- them and never added; for a phantom event it is what would have sold.
CREATE TABLE truth.promo_events (
    promo_event_id  SERIAL PRIMARY KEY,
    promo_id        TEXT NOT NULL,              -- the raw.promotions event behind the row
    sku             TEXT NOT NULL,              -- on a transfer, the size that lost the sale
    retailer_id     TEXT NOT NULL,
    store_id        TEXT,
    week_ending     DATE NOT NULL,
    merchandising   TEXT CHECK (merchandising IN ('tpr_only', 'feature', 'display', 'feature_and_display',
                        'price_only_unadvertised')),        -- A7.16's; NULL where no one type applies
    component       TEXT NOT NULL CHECK (component IN ('baseline', 'lift', 'dip', 'transfer', 'noise', 'on_deal')),
    units           NUMERIC(14,4) NOT NULL,
    dollars         NUMERIC(14,2)
);

-- U11 slice 9: the events that went wrong (A4.18): a phantom never ran, a double-funded one was paid for twice. Drawn before store sales
-- read the calendar, and kept here only: no raw row or document says it.
CREATE TABLE truth.promo_marks (
    event_id        TEXT PRIMARY KEY,           -- raw.promotions' promo_id or raw.distributor_mcb_windows' mcb_id
    mark            TEXT NOT NULL CHECK (mark IN ('phantom', 'double_funded'))
);

-- N11 / A7.14: planted availability episodes, plus U11's scripted one (spec 03).
CREATE TABLE truth.outage_episodes (
    episode_id      SERIAL PRIMARY KEY,
    store_id        TEXT NOT NULL,
    sku             TEXT NOT NULL,
    start_date      DATE NOT NULL,
    end_date        DATE NOT NULL,
    cause           TEXT NOT NULL,
    scripted        BOOLEAN NOT NULL DEFAULT false,
    CHECK (end_date >= start_date)
);

-- The DEFECT_SEED profile, persisted (spec 03:158): one row per defect.
CREATE TABLE truth.defect_ledger (
    defect_id       SERIAL PRIMARY KEY,
    sku             TEXT NOT NULL,
    defect_type     TEXT NOT NULL,
    field_name      TEXT,
    effective_from  DATE,
    effective_to    DATE
);

-- U11 slice 6a: every setup that went live wrong at a partner (A6.01), one row each. An error that was never charged has no
-- injection_id: it cost nothing, so it is in no ledger and no raw row. The last ledger step fills the column, so every row's is
-- empty until that step is switched on (seed_error_injection.LEDGER_ON). A 2022 setup's cost is the window's charges only.
CREATE TABLE truth.setup_errors (
    setup_error_id      SERIAL PRIMARY KEY,
    account_id          TEXT NOT NULL,
    sku                 TEXT NOT NULL,
    live_date           DATE NOT NULL,
    attributes          TEXT[] NOT NULL CHECK (cardinality(attributes) > 0),       -- A2.14's classes, wrong at the partner
    file_corrected_date DATE NOT NULL,      -- the first day the partner's file is right (A6.01); may be past the window. Not
                                            -- A6.09's `corrected`, which no setup error is, and not the day it was found
    injection_id        INTEGER UNIQUE REFERENCES truth.injection_ledger (injection_id),
    UNIQUE (account_id, sku, live_date),
    CHECK (file_corrected_date > live_date)
);

-- U11 slice 6a: the deductions a mistake stands behind, and whose: the partner's own, a line it counted wrong, a load the carrier spoiled,
-- a line keyed at the wrong price tier, a PO priced off the retailer's old file. raw cannot tell them from the others.
CREATE TABLE truth.deduction_errors (
    deduction_id    TEXT NOT NULL,              -- raw.retailer_deductions' or raw.distributor_deductions'
    actor           TEXT NOT NULL CHECK (actor IN ('retailer', 'distributor', 'carrier', 'cinderhaven_staff')),
    error_type      TEXT NOT NULL,              -- receiving_miscount, carrier_damage, wrong_tier, stale_price_retailer_file, short_dated or over_ship; phantom_promotion, double_funded_event or
                                                -- wrong_rate_claim on a trade claim (A4.31), and one claim can hold two of them, a row each
                                                -- (seed_trade_claims.parts splits its dollars); on a partner's other mistakes the deduction's type
    occurred_date   DATE NOT NULL,              -- the receipt, or the day a price was keyed; a partner's own mistake, the day it was deducted
    shipment_id     TEXT,                       -- the line that went wrong; NULL on a deduction with nothing behind it, or with several lines of a PO
    sku             TEXT,
    CHECK (num_nulls(shipment_id, sku) IN (0, 2)),
    PRIMARY KEY (deduction_id, error_type)
);

-- U11 slice 6a: what went wrong in a load or a price and drew no charge by the window's end. It cost nothing and nobody caught it, so it is no row of
-- injection_ledger and of none of its shares (owner queue 20261223-1900), as an uncharged setup error is not (setup_errors, which holds an item's
-- attributes and cannot hold these). No ledger id and no found date: it never has either. A finding on one is true
CREATE TABLE truth.uncharged_events (
    uncharged_event_id  SERIAL PRIMARY KEY,
    event_type      TEXT NOT NULL CHECK (event_type IN ('late_shipment', 'asn_error', 'receiving_miscount', 'price_tier')),    -- as the ledger's error_type
    actor           TEXT NOT NULL CHECK (actor IN ('retailer', 'distributor', 'carrier', 'cinderhaven_staff')),
    occurred_date   DATE NOT NULL,
    target_table    TEXT NOT NULL,              -- the raw row that shows it, as injection_consequences names one. A distributor sends no
                                                -- receipt: its miscount names the line it counted, where raw shows nothing wrong
    key_columns     TEXT[] NOT NULL,
    row_key         TEXT[] NOT NULL,
    cost            NUMERIC(12,2) NOT NULL CHECK (cost = 0),        -- known to be nothing, not unknown
    UNIQUE (event_type, target_table, row_key),
    CHECK (cardinality(key_columns) = cardinality(row_key))
);

-- U11 slice 10: a payment's timing_residual by the true type of the dollars in it (A4.19; owner queue 20261224-1230). A payment's rows add up to it.
-- The lines that arrived with no type are in it first, under the type they turned out to have; the rest is pro rata over the payment's other lines.
CREATE TABLE truth.remittance_residual (
    remittance_id   TEXT NOT NULL,              -- raw.retailer_remittances' or raw.distributor_remittances'
    deduction_type  TEXT NOT NULL,              -- A4.05's
    amount          NUMERIC(12,2) NOT NULL CHECK (amount > 0),
    PRIMARY KEY (remittance_id, deduction_type)
);

-- U11 slice 13: every co-packed lot labelled wrong (A6.04), charged or not. Empty until seed_lot_errors.LOT_ERRORS_ON. A lot is named by its production
-- run's size, schedule day and reason (costing.fct_production_runs), because costing numbers it later. One no partner charged for has no injection_id: it
-- cost nothing, so it is in no ledger. The last ledger step fills the rest.
CREATE TABLE truth.lot_errors (
    sku             TEXT NOT NULL,
    scheduled_date  DATE NOT NULL,
    run_reason      TEXT NOT NULL,
    completed_date  DATE NOT NULL,              -- the day it was labelled, before any record of it is damaged
    supplier_id     TEXT NOT NULL,              -- costing.dim_suppliers': the co-packer
    error_type      TEXT NOT NULL CHECK (error_type = 'label_misprint'),
    injection_id    INTEGER UNIQUE REFERENCES truth.injection_ledger (injection_id),
    PRIMARY KEY (sku, scheduled_date, run_reason),
    CHECK (completed_date >= scheduled_date)
);

-- U11 slice 11, disaster 1: the ordinary deductions its own deduction took the place of inside the year's pool (seed_case_pack.net; ruling 20261225-1300).
-- None is an error, so none is in deduction_errors or the ledger. Empty until seed_case_pack.CASE_PACK_ON. They add up to the disaster's deduction.
CREATE TABLE truth.displaced_deductions (
    displaced_id    SERIAL PRIMARY KEY,
    pool            TEXT NOT NULL CHECK (pool IN ('structural', 'own')),    -- bucket 3's rows, or the retailer's own mistakes
    order_id        TEXT NOT NULL,
    deduction_type  TEXT NOT NULL,
    deduction_date  DATE NOT NULL,
    amount          NUMERIC(12,2) NOT NULL CHECK (amount > 0),              -- what was taken out
    deduction_id    TEXT                        -- raw.retailer_deductions' row that still holds the rest; NULL where the whole row went
);

-- U11 slice 11, disaster 1: what each of the center's stores sold at the wrong shelf price, the units inside its raw.scan_data row of that week.
-- Raw's price file keeps the right price and no raw row says which units these were. Empty until seed_case_pack.CASE_PACK_ON.
CREATE TABLE truth.surge_sales (
    store_id        TEXT NOT NULL,
    sku             TEXT NOT NULL,
    week_ending     DATE NOT NULL,
    units           INTEGER NOT NULL CHECK (units >= 0),
    PRIMARY KEY (store_id, sku, week_ending)
);

-- A deduction or chargeback that did not fit on the payment it was raised against, its order's or its month's, or is dated after that payment arrived
-- (generation/seed_payment_carry.py). Raw shows only the payment
-- that took it: a chargeback names no payment there at all. taken_by is NULL while it is open.
CREATE TABLE truth.payment_carries (
    carry_id        SERIAL PRIMARY KEY,
    kind            TEXT NOT NULL CHECK (kind IN ('deduction', 'chargeback')),
    item            TEXT NOT NULL,              -- a deduction's id; a chargeback's month|account|reason|size, which twins share
    amount          NUMERIC(12,2) NOT NULL CHECK (amount > 0),
    raised_against  TEXT NOT NULL,
    taken_by        TEXT CHECK (taken_by <> raised_against)
);

-- What a Costco club would have sold in a week and did not, because nothing was left of what had arrived (generation/seed_club_stock.py).
-- Raw shows only what sold and what was delivered.
CREATE TABLE truth.sales_lost (
    lost_id         SERIAL PRIMARY KEY,
    sku             TEXT NOT NULL,
    week_ending     DATE NOT NULL,
    store_id        TEXT NOT NULL,
    units_wanted    INTEGER NOT NULL,
    units_sold      INTEGER NOT NULL CHECK (units_sold >= 0 AND units_sold < units_wanted),
    UNIQUE (sku, week_ending, store_id)
);

-- U18 Q3: one row per chain stage, keyed to the breach.
CREATE TABLE truth.consequence_chains (
    chain_id            INTEGER NOT NULL,
    stage_seq           INTEGER NOT NULL,
    account_id          TEXT NOT NULL,
    sku                 TEXT,
    metric              TEXT NOT NULL,
    breach_period_start DATE NOT NULL,
    breach_period_end   DATE NOT NULL,
    stage               TEXT NOT NULL,
    stage_date          DATE NOT NULL,
    cause               TEXT NOT NULL,
    PRIMARY KEY (chain_id, stage_seq)
);

-- U10 (A10.07): the size an online order asked for, where the hold had emptied it and another flavour of the same size shipped.
-- An order with no flavour to take was not placed (owner, 2026-12-25): it is here alone, each line with nothing sent.
CREATE TABLE truth.online_swaps (
    channel         TEXT NOT NULL,
    order_id        TEXT NOT NULL,
    sku_asked       TEXT NOT NULL,
    sku_sent        TEXT,
    units           INTEGER NOT NULL CHECK (units > 0),
    PRIMARY KEY (order_id, sku_asked),
    UNIQUE (order_id, sku_sent)
);

-- U10 (A10.07): what the hold cut from a wholesale order, and the account's later order it was asked for on again. NULL there means no
-- later order could take it, and it was lost. price_cents is what the cut line was invoiced at, which raw does not keep on a line cut to nothing.
CREATE TABLE truth.hold_moves (
    channel         TEXT NOT NULL,
    order_id        TEXT NOT NULL,
    sku             TEXT NOT NULL,
    units           INTEGER NOT NULL CHECK (units > 0),
    again_order_id  TEXT,
    price_cents     INTEGER NOT NULL CHECK (price_cents > 0),
    UNIQUE NULLS NOT DISTINCT (order_id, sku, again_order_id)
);

-- Ownership (owned sequences follow their table) and grants travel with the schema: the generator owns and writes,
-- the validator reads, nobody else has USAGE.
DO $$
DECLARE t record;
BEGIN
    EXECUTE 'ALTER SCHEMA truth OWNER TO cinderhaven_generator';
    FOR t IN SELECT c.relname, c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
             WHERE n.nspname = 'truth' AND c.relkind IN ('r', 'p') LOOP
        EXECUTE format('ALTER %s truth.%I OWNER TO cinderhaven_generator',
                       'TABLE', t.relname);
    END LOOP;
END $$;
REVOKE ALL ON SCHEMA truth FROM PUBLIC;
GRANT USAGE ON SCHEMA truth TO cinderhaven_validator;
GRANT SELECT ON ALL TABLES IN SCHEMA truth TO cinderhaven_validator;
