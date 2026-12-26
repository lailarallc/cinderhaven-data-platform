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
    -- nullable until U11 rules whether rows outside the deduction buckets carry one.
    preventable_by           TEXT CHECK (preventable_by IN ('item_setup_preflight', 'three_way_match',
                                 'deduction_validation', 'edi_reconciliation', 'receiving_audit',
                                 'po_acknowledgment', 'price_book_governance', 'none')),
    -- A6.12's ratio, cost when caught by the named control / cost when not caught
    -- (expected_cost), floored at 0.02: catching costs labor. Dollars are derived
    -- at read (cost_if_caught * expected_cost), never stored (owner, 2026-11-09).
    cost_if_caught           NUMERIC(5,4) CHECK (cost_if_caught >= 0.02),
    benchmark_detection_rate NUMERIC(5,4) CHECK (benchmark_detection_rate >= 0
                                 AND benchmark_detection_rate < 1),               -- A6.13, per control
    CHECK (detected_date IS NULL OR detected_date >= occurred_date)
);

-- R7's corruption pass: a correct record damaged in transit (spec 06). Scored
-- separately from injection_ledger.
CREATE TABLE truth.corruption_ledger (
    corruption_id       SERIAL PRIMARY KEY,
    root_cause          TEXT NOT NULL,
    target_table        TEXT NOT NULL,
    target_column       TEXT,
    row_key             TEXT NOT NULL,
    original_value      TEXT,
    corrupted_value     TEXT,
    cascade_parent_id   INTEGER REFERENCES truth.corruption_ledger (corruption_id),
    applied_order       INTEGER NOT NULL
);

-- R8: the promo response the overlay used to hold, by component (spec 04).
CREATE TABLE truth.promo_events (
    promo_event_id  SERIAL PRIMARY KEY,
    sku             TEXT NOT NULL,
    retailer_id     TEXT NOT NULL,
    store_id        TEXT,
    week_ending     DATE NOT NULL,
    component       TEXT NOT NULL CHECK (component IN ('baseline', 'lift', 'dip', 'transfer', 'noise')),
    units           NUMERIC(14,4) NOT NULL,
    dollars         NUMERIC(14,2)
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

-- A deduction or chargeback that did not fit on the payment it was raised against (generation/seed_payment_carry.py). Raw shows only the payment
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
