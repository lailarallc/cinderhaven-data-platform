-- Cinderhaven Data Platform: Raw Schema DDL (v2 — channel-isolated pipelines)
-- 41 tables across 3 isolated pipelines (retailer, distributor, DTC) + shared.
-- Schema: raw (landing zone, source-of-record)
--
-- Greenfield rebuild — no migration from v1. DROP CASCADE and recreate.

DROP SCHEMA IF EXISTS raw CASCADE;
CREATE SCHEMA raw;

-- ============================================================
-- SHARED TABLES (legitimately cross-channel)
-- ============================================================

CREATE TABLE raw.product_master (
    sku                     TEXT PRIMARY KEY,
    product_name            TEXT NOT NULL,
    product_line            TEXT NOT NULL,
    subcategory             TEXT,
    gtin14                  TEXT,
    upc                     TEXT,
    case_pack_qty           INTEGER NOT NULL,
    unit_weight_lbs         NUMERIC(8,4),
    case_weight_lbs         NUMERIC(8,4),
    case_length_in          NUMERIC(8,2),
    case_width_in           NUMERIC(8,2),
    case_height_in          NUMERIC(8,2),
    msrp                    NUMERIC(8,2) NOT NULL,
    brand_owner             TEXT,
    country_of_origin       TEXT,
    last_updated            TEXT,
    base_product_id         TEXT,                   -- U9: the recipe; every size of it shares one
    net_content_value       NUMERIC(8,2),           -- U9: A2.03's label size
    net_content_uom         TEXT,                   -- U9: oz or fl oz
    equivalized_oz          NUMERIC(8,2),           -- U9: label ounces, fl oz counted as oz
    pack_format             TEXT,                   -- U9: each or club
    available_from          DATE,                   -- U9: in the catalogue from (club packs: A7.26's Q2 y3)
    discontinued_date       DATE                    -- U10: the first day out of the catalogue; null while on sale
);

-- Point-in-time data quality history (one row per SKU per monthly snapshot).
-- Used by the chargeback prediction model to reconstruct data quality state
-- at shipment time (snapshot_date <= ship_date ORDER BY snapshot_date DESC LIMIT 1).
CREATE TABLE raw.product_master_history (
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    snapshot_date           DATE NOT NULL,
    gtin14_present          BOOLEAN NOT NULL,
    upc_present             BOOLEAN NOT NULL,
    case_dims_present       BOOLEAN NOT NULL,
    case_weight_present     BOOLEAN NOT NULL,
    data_quality_score      INTEGER NOT NULL,
    PRIMARY KEY (sku, snapshot_date)
);
CREATE INDEX idx_pmh_sku_date ON raw.product_master_history(sku, snapshot_date DESC);

CREATE TABLE raw.sku_costs (
    sku                         TEXT PRIMARY KEY REFERENCES raw.product_master(sku),
    cogs_per_unit               NUMERIC(8,2) NOT NULL,
    landed_cost_per_unit        NUMERIC(8,2) NOT NULL,
    wholesale_price             NUMERIC(8,2) NOT NULL,
    wholesale_walmart           NUMERIC(8,2),
    wholesale_costco            NUMERIC(8,2),
    wholesale_whole_foods       NUMERIC(8,2),
    wholesale_sprouts           NUMERIC(8,2),
    wholesale_regional          NUMERIC(8,2),
    wholesale_unfi              NUMERIC(8,2),
    wholesale_kehe              NUMERIC(8,2),
    wholesale_dtc               NUMERIC(8,2),
    trade_spend_pct_walmart     NUMERIC(5,4),
    trade_spend_pct_costco      NUMERIC(5,4),
    trade_spend_pct_whole_foods NUMERIC(5,4),
    trade_spend_pct_sprouts     NUMERIC(5,4),
    trade_spend_pct_kroger      NUMERIC(5,4),
    trade_spend_pct_regional    NUMERIC(5,4),
    trade_spend_pct_unfi        NUMERIC(5,4),
    trade_spend_pct_kehe        NUMERIC(5,4),
    trade_spend_pct_dtc         NUMERIC(5,4)
);

-- ============================================================
-- RETAILER PIPELINE (16 tables)
-- ============================================================

CREATE TABLE raw.retailers (
    retailer_id             TEXT PRIMARY KEY,
    name                    TEXT NOT NULL,
    dispute_portal_name     TEXT,
    dispute_portal_url      TEXT,
    dispute_method          TEXT,
    notes                   TEXT,
    -- Headline-surface category (spec DECISIONS 2026-09-02; plan U8). Rendered
    -- on public pages in place of the name.
    banner_type             TEXT NOT NULL CHECK (banner_type IN
                                ('national retailer', 'regional retailer', 'club retailer', 'natural retailer'))
);

CREATE TABLE raw.retailer_rules (
    retailer_id             TEXT NOT NULL REFERENCES raw.retailers(retailer_id),
    deduction_type          TEXT NOT NULL,
    dispute_window_days     INTEGER,
    auto_deduct             BOOLEAN NOT NULL DEFAULT FALSE,
    evidence_required       TEXT,
    typical_recovery_rate   NUMERIC(5,4),
    notes                   TEXT,
    PRIMARY KEY (retailer_id, deduction_type)
);

CREATE TABLE raw.retailer_requirements (
    retailer_id             TEXT NOT NULL REFERENCES raw.retailers(retailer_id),
    field                   TEXT NOT NULL,
    required                BOOLEAN NOT NULL DEFAULT FALSE,
    notes                   TEXT,
    PRIMARY KEY (retailer_id, field)
);

CREATE TABLE raw.retailer_deduction_codes (
    code_id                 TEXT PRIMARY KEY,
    retailer_id             TEXT NOT NULL REFERENCES raw.retailers(retailer_id),
    code                    TEXT NOT NULL,
    name                    TEXT NOT NULL,
    deduction_type          TEXT NOT NULL,
    is_published            BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE raw.retailer_edi_requirements (
    retailer_id             TEXT NOT NULL REFERENCES raw.retailers(retailer_id),
    category                TEXT NOT NULL,
    requirement             TEXT NOT NULL,
    penalty_if_violated     TEXT,
    is_verified             BOOLEAN NOT NULL DEFAULT FALSE,
    source_url              TEXT,
    PRIMARY KEY (retailer_id, category, requirement)
);

CREATE TABLE raw.retailer_orders (
    order_id                TEXT PRIMARY KEY,
    retailer_id             TEXT NOT NULL REFERENCES raw.retailers(retailer_id),
    po_number               TEXT NOT NULL,
    po_date                 DATE NOT NULL,
    requested_ship_date     DATE,
    total_units             INTEGER NOT NULL,
    total_value             NUMERIC(12,2) NOT NULL,
    -- R6 (spec 05, plan U10): the PO's lifecycle
    order_status            TEXT NOT NULL CHECK (order_status IN
                                ('open', 'revised', 'partially_cancelled', 'cancelled', 'shipped')),
    cancelled_date          DATE,
    cancelled_by            TEXT CHECK (cancelled_by IN ('retailer', 'cinderhaven')),
    -- the card on what this order invoiced: accrued, not taken. What was taken is on the payment: never add the two
    trade_allowance         NUMERIC(12,2) NOT NULL DEFAULT 0
);
CREATE INDEX idx_retailer_orders_retailer ON raw.retailer_orders(retailer_id);
CREATE INDEX idx_retailer_orders_po_date ON raw.retailer_orders(po_date);

CREATE TABLE raw.retailer_order_lines (
    order_id                TEXT NOT NULL REFERENCES raw.retailer_orders(order_id),
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    units_ordered           INTEGER NOT NULL,
    unit_price              NUMERIC(8,2) NOT NULL,      -- the price invoiced, on Cinderhaven's own file. Every invoiced dollar is read at this one
    line_total              NUMERIC(10,2) NOT NULL,
    po_unit_price           NUMERIC(8,2) NOT NULL,      -- the price on the retailer's own PO: the list in effect, or last year's where its own file is old
                            -- Equal: both files are right. Below unit_price: the retailer's file is old, or a wrong tier overbilled the line, and the
                            -- retailer may pay the difference short. Above it: Cinderhaven's file is old, or a wrong tier underbilled the line, and nobody deducts
    -- R6 (spec 05, plan U10): the quantity at receipt never changes; units_ordered always equals units_current
    units_originally_requested INTEGER NOT NULL,
    units_current           INTEGER NOT NULL,
    units_acknowledged      INTEGER,
    revision_count          INTEGER NOT NULL DEFAULT 0,
    is_cancelled            BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (order_id, sku),
    CHECK (units_ordered = units_current)
);

-- timing_residual: The part of this payment's operational deductions and chargebacks that its remittance advice listed with no reason on the day it came. A part of
-- them: never add it to them. A line's type is as of latest; where the advice gave none it came later from the backup, and
-- raw.deduction_type_changes dates the ones with no backup. Until seed_remittance_residual.RESIDUAL_ON is on, it is an amount on top.
CREATE TABLE raw.retailer_remittances (
    remittance_id           TEXT PRIMARY KEY,
    retailer_id             TEXT NOT NULL REFERENCES raw.retailers(retailer_id),
    received_date           DATE NOT NULL,
    format                  TEXT,
    gross_amount            NUMERIC(12,2) NOT NULL,
    net_amount              NUMERIC(12,2) NOT NULL,
    total_deductions        NUMERIC(12,2) NOT NULL,
    clarity                 TEXT,
    trade_allowance         NUMERIC(12,2) NOT NULL,
    chargebacks_applied     NUMERIC(12,2) NOT NULL,
    timing_residual         NUMERIC(12,2) NOT NULL
);
CREATE INDEX idx_retailer_remittances_retailer ON raw.retailer_remittances(retailer_id);

-- deduction_type and code_id are as of latest, here and in raw.distributor_deductions: a deduction that arrived unitemized had
-- neither on arrival (raw.deduction_type_changes). Once trade claims are written (seed_trade_claims.CLAIMS_ON), a promo_billback row is a part
-- of its payment's trade_allowance: never add the two.
-- remittance_id, here and there, is the payment that took it, never one that arrived before deduction_date. NULL while none has: its order is
-- unpaid, or no payment the account made since had come in by the window's end.
CREATE TABLE raw.retailer_deductions (
    deduction_id            TEXT PRIMARY KEY,
    retailer_id             TEXT NOT NULL REFERENCES raw.retailers(retailer_id),
    order_id                TEXT REFERENCES raw.retailer_orders(order_id),
    remittance_id           TEXT REFERENCES raw.retailer_remittances(remittance_id),
    deduction_type          TEXT NOT NULL,
    code_id                 TEXT REFERENCES raw.retailer_deduction_codes(code_id),
    amount                  NUMERIC(10,2) NOT NULL,
    deduction_date          DATE NOT NULL,
    dispute_deadline        DATE,
    is_post_audit           BOOLEAN NOT NULL DEFAULT FALSE
);
CREATE INDEX idx_retailer_deductions_retailer ON raw.retailer_deductions(retailer_id);
CREATE INDEX idx_retailer_deductions_date ON raw.retailer_deductions(deduction_date);

CREATE TABLE raw.retailer_disputes (
    dispute_id              TEXT PRIMARY KEY,
    deduction_id            TEXT NOT NULL REFERENCES raw.retailer_deductions(deduction_id),
    filed_date              DATE,
    filing_method           TEXT,
    evidence_quality        TEXT NOT NULL,
    outcome                 TEXT NOT NULL,
    recovered_amount        NUMERIC(10,2),
    closed_date             DATE,
    labor_hours             NUMERIC(6,2) NOT NULL,
    -- past the account's dispute window (A4.10): denied whatever its evidence
    filed_late              BOOLEAN NOT NULL DEFAULT FALSE,
    -- the part of the deduction Cinderhaven disputes, the whole of it unless only part was wrong. Recovery is measured on this
    disputed_amount         NUMERIC(10,2) NOT NULL CHECK (disputed_amount > 0)
);

CREATE TABLE raw.retailer_dispute_evidence (
    evidence_id             SERIAL PRIMARY KEY,
    dispute_id              TEXT NOT NULL REFERENCES raw.retailer_disputes(dispute_id),
    evidence_type           TEXT NOT NULL,
    was_submitted           BOOLEAN NOT NULL DEFAULT FALSE,
    was_required            BOOLEAN NOT NULL DEFAULT FALSE,
    format                  TEXT,
    notes                   TEXT
);

CREATE TABLE raw.retailer_shipments (
    shipment_id             TEXT PRIMARY KEY,
    order_id                TEXT NOT NULL REFERENCES raw.retailer_orders(order_id),
    ship_date               DATE NOT NULL,
    delivery_date           DATE,
    carrier                 TEXT,
    bol_number              TEXT,
    units_shipped           INTEGER NOT NULL,
    pallets_shipped         INTEGER,
    asn_sent                BOOLEAN NOT NULL DEFAULT FALSE,
    asn_sent_late           BOOLEAN NOT NULL DEFAULT FALSE
);
CREATE INDEX idx_retailer_shipments_order ON raw.retailer_shipments(order_id);

-- Per-SKU shipment detail: what was ordered vs. what actually shipped.
-- shortfall_reason is NULL when the line shipped complete.
CREATE TABLE raw.retailer_shipment_lines (
    shipment_id             TEXT NOT NULL REFERENCES raw.retailer_shipments(shipment_id),
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    units_ordered           INTEGER NOT NULL,
    units_originally_requested INTEGER NOT NULL,
    units_shipped           INTEGER NOT NULL,
    shortfall_reason        TEXT,
    PRIMARY KEY (shipment_id, sku)
);

-- What the retailer says they received (may differ from shipped).
-- discrepancy_reason is NULL when the receipt matches the shipment, and else receiving_miscount or carrier_damage (A6.21, A6.04).
CREATE TABLE raw.retailer_receipt_lines (
    shipment_id             TEXT NOT NULL,
    sku                     TEXT NOT NULL,
    units_received          INTEGER NOT NULL,
    discrepancy_reason      TEXT,
    PRIMARY KEY (shipment_id, sku),
    FOREIGN KEY (shipment_id, sku)
        REFERENCES raw.retailer_shipment_lines(shipment_id, sku)
);

CREATE TABLE raw.retailer_chargebacks (
    chargeback_id           SERIAL PRIMARY KEY,
    month                   DATE NOT NULL,
    retailer_id             TEXT NOT NULL REFERENCES raw.retailers(retailer_id),
    reason                  TEXT NOT NULL,
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    amount                  NUMERIC(10,2) NOT NULL,
    triggered_by_field      TEXT,
    -- N8 (03:97, plan U8): the order and shipment a chargeback answers to. Every
    -- row carries them.
    order_id                TEXT REFERENCES raw.retailer_orders(order_id),
    shipment_id             TEXT REFERENCES raw.retailer_shipments(shipment_id)
);
CREATE INDEX idx_retailer_chargebacks_retailer ON raw.retailer_chargebacks(retailer_id);

CREATE TABLE raw.retailer_post_audit_claims (
    claim_id                TEXT PRIMARY KEY,
    deduction_id            TEXT NOT NULL REFERENCES raw.retailer_deductions(deduction_id),
    auditor_name            TEXT,
    audit_period_start      DATE,
    audit_period_end        DATE,
    claim_type              TEXT,
    lookback_months         INTEGER
);

CREATE TABLE raw.retailer_pack_records (
    pack_record_id          SERIAL PRIMARY KEY,
    order_id                TEXT NOT NULL REFERENCES raw.retailer_orders(order_id),
    shipment_id             TEXT REFERENCES raw.retailer_shipments(shipment_id),
    pack_date               DATE NOT NULL,
    units_picked            INTEGER NOT NULL,
    units_packed            INTEGER NOT NULL,
    pack_verification       TEXT NOT NULL,
    label_scannable         BOOLEAN NOT NULL DEFAULT TRUE,
    evidence_format         TEXT
);

-- ============================================================
-- DISTRIBUTOR PIPELINE (8 tables)
-- ============================================================

CREATE TABLE raw.distributors (
    distributor_id          TEXT PRIMARY KEY,
    name                    TEXT NOT NULL,
    type                    TEXT NOT NULL,
    margin_pct              NUMERIC(5,4),
    payment_terms_days      INTEGER,
    banner_type             TEXT NOT NULL CHECK (banner_type = 'distributor')
);

CREATE TABLE raw.sku_distributors (
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    distributor_id          TEXT NOT NULL REFERENCES raw.distributors(distributor_id),
    PRIMARY KEY (sku, distributor_id)
);

CREATE TABLE raw.distributor_orders (
    order_id                TEXT PRIMARY KEY,
    distributor_id          TEXT NOT NULL REFERENCES raw.distributors(distributor_id),
    po_number               TEXT NOT NULL,
    po_date                 DATE NOT NULL,
    requested_ship_date     DATE,
    total_units             INTEGER NOT NULL,
    total_value             NUMERIC(12,2) NOT NULL,
    -- R6 (spec 05, plan U10): the PO's lifecycle
    order_status            TEXT NOT NULL CHECK (order_status IN
                                ('open', 'revised', 'partially_cancelled', 'cancelled', 'shipped')),
    cancelled_date          DATE,
    cancelled_by            TEXT CHECK (cancelled_by IN ('retailer', 'cinderhaven')),
    -- the card on what this order invoiced: accrued, not taken. What was taken is on the payment: never add the two
    trade_allowance         NUMERIC(12,2) NOT NULL DEFAULT 0
);
CREATE INDEX idx_distributor_orders_distributor ON raw.distributor_orders(distributor_id);
CREATE INDEX idx_distributor_orders_po_date ON raw.distributor_orders(po_date);

CREATE TABLE raw.distributor_order_lines (
    order_id                TEXT NOT NULL REFERENCES raw.distributor_orders(order_id),
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    units_ordered           INTEGER NOT NULL,
    unit_price              NUMERIC(8,2) NOT NULL,
    line_total              NUMERIC(10,2) NOT NULL,
    -- R6 (spec 05, plan U10): the quantity at receipt never changes; units_ordered always equals units_current
    units_originally_requested INTEGER NOT NULL,
    units_current           INTEGER NOT NULL,
    units_acknowledged      INTEGER,
    revision_count          INTEGER NOT NULL DEFAULT 0,
    is_cancelled            BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (order_id, sku),
    CHECK (units_ordered = units_current)
);

-- timing_residual: The part of this payment's operational deductions and chargebacks that its remittance advice listed with no reason on the day it came. A part of
-- them: never add it to them. A line's type is as of latest; where the advice gave none it came later from the backup, and
-- raw.deduction_type_changes dates the ones with no backup. Until seed_remittance_residual.RESIDUAL_ON is on, it is an amount on top.
CREATE TABLE raw.distributor_remittances (
    remittance_id           TEXT PRIMARY KEY,
    distributor_id          TEXT NOT NULL REFERENCES raw.distributors(distributor_id),
    received_date           DATE NOT NULL,
    gross_amount            NUMERIC(12,2) NOT NULL,
    net_amount              NUMERIC(12,2) NOT NULL,
    total_deductions        NUMERIC(12,2) NOT NULL,
    trade_allowance         NUMERIC(12,2) NOT NULL,
    chargebacks_applied     NUMERIC(12,2) NOT NULL,
    timing_residual         NUMERIC(12,2) NOT NULL
);
CREATE INDEX idx_distributor_remittances_distributor ON raw.distributor_remittances(distributor_id);

CREATE TABLE raw.distributor_deductions (
    deduction_id            TEXT PRIMARY KEY,
    distributor_id          TEXT NOT NULL REFERENCES raw.distributors(distributor_id),
    order_id                TEXT REFERENCES raw.distributor_orders(order_id),
    remittance_id           TEXT REFERENCES raw.distributor_remittances(remittance_id),
    deduction_type          TEXT NOT NULL,
    amount                  NUMERIC(10,2) NOT NULL,
    deduction_date          DATE NOT NULL
);
CREATE INDEX idx_distributor_deductions_distributor ON raw.distributor_deductions(distributor_id);

CREATE TABLE raw.distributor_disputes (
    dispute_id              TEXT PRIMARY KEY,
    deduction_id            TEXT NOT NULL REFERENCES raw.distributor_deductions(deduction_id),
    filed_date              DATE,
    -- Group D: §2.5 weakest-link tier (POD / data quality / filing
    -- timeliness — the §1.6 reduced factor set; no ASN or pack records
    -- on this channel). Persisted so tier-conditioned outcomes are
    -- queryable in the warehouse, matching the retailer table.
    evidence_quality        TEXT NOT NULL,
    outcome                 TEXT NOT NULL,
    recovered_amount        NUMERIC(10,2),
    closed_date             DATE,
    labor_hours             NUMERIC(6,2) NOT NULL,
    -- past the account's dispute window (A4.10): denied whatever its evidence
    filed_late              BOOLEAN NOT NULL DEFAULT FALSE,
    -- the part of the deduction Cinderhaven disputes, the whole of it unless only part was wrong. Recovery is measured on this
    disputed_amount         NUMERIC(10,2) NOT NULL CHECK (disputed_amount > 0)
);

CREATE TABLE raw.distributor_shipments (
    shipment_id             TEXT PRIMARY KEY,
    order_id                TEXT NOT NULL REFERENCES raw.distributor_orders(order_id),
    ship_date               DATE NOT NULL,
    delivery_date           DATE,
    carrier                 TEXT,
    units_shipped           INTEGER NOT NULL
);
CREATE INDEX idx_distributor_shipments_order ON raw.distributor_shipments(order_id);

-- Per-SKU shipment detail (distributor channel). No receipt lines:
-- distributors report discrepancies via deductions, not receiving docs.
CREATE TABLE raw.distributor_shipment_lines (
    shipment_id             TEXT NOT NULL REFERENCES raw.distributor_shipments(shipment_id),
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    units_ordered           INTEGER NOT NULL,
    units_originally_requested INTEGER NOT NULL,
    units_shipped           INTEGER NOT NULL,
    shortfall_reason        TEXT,
    PRIMARY KEY (shipment_id, sku)
);

CREATE TABLE raw.distributor_chargebacks (
    chargeback_id           SERIAL PRIMARY KEY,
    month                   DATE NOT NULL,
    distributor_id          TEXT NOT NULL REFERENCES raw.distributors(distributor_id),
    reason                  TEXT NOT NULL,
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    amount                  NUMERIC(10,2) NOT NULL,
    order_id                TEXT REFERENCES raw.distributor_orders(order_id),       -- N8, as the retailer table
    shipment_id             TEXT REFERENCES raw.distributor_shipments(shipment_id)
);
CREATE INDEX idx_distributor_chargebacks_distributor ON raw.distributor_chargebacks(distributor_id);

-- ============================================================
-- DTC PIPELINE — SHOPIFY (6 tables, and G4's two subscription tables)
-- ============================================================

-- G4 (plan U8): the subscriptions the window's subscription orders carry (U10
-- writes them) and the cancellations with their reason (disaster 1's, U11).
CREATE TABLE raw.shopify_subscriptions (
    subscription_id         TEXT PRIMARY KEY,
    email                   TEXT NOT NULL,
    sku                     TEXT REFERENCES raw.product_master(sku),     -- the box's own size; the rest of a box varies
    interval_days           INTEGER,
    started_date            DATE NOT NULL,
    status                  TEXT NOT NULL CHECK (status IN ('active', 'paused', 'cancelled'))
);

CREATE TABLE raw.shopify_subscription_cancellations (
    cancellation_id         TEXT PRIMARY KEY,
    subscription_id         TEXT NOT NULL UNIQUE REFERENCES raw.shopify_subscriptions(subscription_id),
    cancelled_date          DATE NOT NULL,
    reason                  TEXT NOT NULL
);

-- subtotal is the own site's sales: its lines at list (MSRP) less discount_amount, which holds the order's code or Subscribe
-- & Save's 15%. total adds shipping, which is not sales. discount_code's welcome code is used less than A8.16's
-- 55% of first orders, as A8.02's dollars leave no room for more: never cite its use or its rise (DECISIONS 2026-12-19).
CREATE TABLE raw.shopify_orders (
    order_id                TEXT PRIMARY KEY,
    order_number            INTEGER NOT NULL,
    created_at              TIMESTAMP NOT NULL,
    email                   TEXT NOT NULL,
    ship_to_state           TEXT NOT NULL,          -- the customer's one state (A8.20's shares; A8.17's halo)
    financial_status        TEXT NOT NULL,          -- follows raw.shopify_refunds; a lost chargeback leaves it 'paid'
    fulfillment_status      TEXT,                   -- every order here is settled and shipped. A8.16's 0.5% cancelled by fraud
                                                    -- screening is not in this table; losses and late parcels (A8.15) did ship
    subtotal                NUMERIC(10,2) NOT NULL,
    shipping_cost           NUMERIC(10,2) NOT NULL DEFAULT 0,
    total_tax               NUMERIC(10,2) NOT NULL DEFAULT 0,   -- 0: A8.19 has the brand registered in no state until a Florida
                                                    -- notice. Florida exempts this food except candy, a small sum left out
    total                   NUMERIC(10,2) NOT NULL,
    discount_code           TEXT,
    discount_amount         NUMERIC(10,2) NOT NULL DEFAULT 0,
    fulfillment_cost        NUMERIC(10,2) NOT NULL DEFAULT 0,   -- A8.12's parcel and surcharge, A8.13's 3PL: what the brand pays
    -- G4: set on a subscription order, NULL on a one-time order (group 8's two types).
    subscription_id         TEXT REFERENCES raw.shopify_subscriptions(subscription_id)
);
CREATE INDEX idx_shopify_orders_created ON raw.shopify_orders(created_at);

CREATE TABLE raw.shopify_order_lines (
    order_id                TEXT NOT NULL REFERENCES raw.shopify_orders(order_id),
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    product_name            TEXT NOT NULL,
    quantity                INTEGER NOT NULL,
    unit_price              NUMERIC(8,2) NOT NULL,
    line_total              NUMERIC(10,2) NOT NULL,
    PRIMARY KEY (order_id, sku)
);

CREATE TABLE raw.shopify_transactions (
    transaction_id          TEXT PRIMARY KEY,
    order_id                TEXT NOT NULL REFERENCES raw.shopify_orders(order_id),
    transaction_date        TIMESTAMP NOT NULL,
    order_amount            NUMERIC(10,2) NOT NULL,
    processing_fee          NUMERIC(10,2) NOT NULL,             -- A8.11: 3% of the order's subtotal, about 2.8% of order_amount
    platform_fee            NUMERIC(10,2) NOT NULL DEFAULT 0,   -- 0: no row registers one
    net_amount              NUMERIC(10,2) NOT NULL,
    gateway                 TEXT,
    card_brand              TEXT
);
CREATE INDEX idx_shopify_transactions_order ON raw.shopify_transactions(order_id);

CREATE TABLE raw.shopify_payouts (
    payout_id               TEXT PRIMARY KEY,
    payout_date             DATE NOT NULL,
    gross_amount            NUMERIC(12,2) NOT NULL,
    fees_amount             NUMERIC(10,2) NOT NULL,
    net_amount              NUMERIC(12,2) NOT NULL,
    status                  TEXT NOT NULL DEFAULT 'paid'
);

CREATE TABLE raw.shopify_refunds (
    refund_id               TEXT PRIMARY KEY,
    order_id                TEXT NOT NULL REFERENCES raw.shopify_orders(order_id),
    refund_date             TIMESTAMP NOT NULL,
    refund_amount           NUMERIC(10,2) NOT NULL,
    reason                  TEXT
);
CREATE INDEX idx_shopify_refunds_order ON raw.shopify_refunds(order_id);

-- A8.03: a dispute lands the month after its order, so the window's first month has none. A8.04's $15 fee has no column.
CREATE TABLE raw.shopify_chargebacks (
    chargeback_id           TEXT PRIMARY KEY,
    order_id                TEXT NOT NULL REFERENCES raw.shopify_orders(order_id),
    chargeback_date         DATE NOT NULL,
    chargeback_amount       NUMERIC(10,2) NOT NULL,
    reason                  TEXT,
    outcome                 TEXT
);

-- ============================================================
-- SHARED: STORES + DISTRIBUTION + PRICING + PROMOTIONS
-- ============================================================

-- U9 origin-R5: A7.04's doors. A distributor-served door carries distributor_id and no retailer_id; every
-- banner door the reverse (plan U9). acv_musd is A7.01's store ACV, $M a year; retail_format is N4's.
CREATE TABLE raw.stores (
    store_id                TEXT PRIMARY KEY,
    retailer_id             TEXT REFERENCES raw.retailers(retailer_id),
    distributor_id          TEXT REFERENCES raw.distributors(distributor_id),
    chain_name              TEXT NOT NULL,
    region                  TEXT,
    state                   TEXT,
    volume_tier             TEXT,
    retail_format           TEXT NOT NULL,
    acv_musd                NUMERIC(8,2) NOT NULL CHECK (acv_musd > 0),
    CHECK ((retailer_id IS NULL) <> (distributor_id IS NULL))
);
CREATE INDEX idx_stores_retailer ON raw.stores(retailer_id);

CREATE TABLE raw.distribution_log (
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    store_id                TEXT NOT NULL REFERENCES raw.stores(store_id),
    authorized_date         DATE NOT NULL,
    deauthorized_date       DATE,
    PRIMARY KEY (sku, store_id, authorized_date)
);

-- N21: a new item's submission, one a size, and the answer at each account it was offered to (U10; R4).
CREATE TABLE raw.item_submissions (
    submission_id           TEXT PRIMARY KEY,
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    submitted_date          DATE NOT NULL,
    decided_date            DATE NOT NULL,
    outcome                 TEXT NOT NULL CHECK (outcome IN ('accepted', 'rejected'))
);

CREATE TABLE raw.item_submission_lines (
    submission_id           TEXT NOT NULL REFERENCES raw.item_submissions(submission_id),
    retailer_id             TEXT NOT NULL REFERENCES raw.retailers(retailer_id),
    outcome                 TEXT NOT NULL CHECK (outcome IN ('accepted', 'rejected')),
    rejection_reason        TEXT,
    listed_date             DATE,                   -- the size's first day on that account's shelves
    PRIMARY KEY (submission_id, retailer_id),
    CHECK ((outcome = 'accepted') = (listed_date IS NOT NULL)),
    CHECK ((outcome = 'rejected') = (rejection_reason IS NOT NULL))
);

-- What each new placement cost (A4.16, A4.17, A4.29): a year's rows sum to the P&L's slotting line.
CREATE TABLE raw.placement_costs (
    placement_id            TEXT PRIMARY KEY,
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    account_id              TEXT NOT NULL,          -- a retailer or a distributor
    listed_date             DATE NOT NULL,
    settled_as              TEXT NOT NULL CHECK (settled_as IN ('deducted', 'invoiced', 'in_kind', 'free_fill')),
    places                  INTEGER NOT NULL,       -- divisions slotted, or doors given a free case
    amount                  NUMERIC(12,2) NOT NULL,
    deduction_id            TEXT REFERENCES raw.retailer_deductions(deduction_id),
    CHECK ((settled_as = 'deducted') = (deduction_id IS NOT NULL))
);

CREATE TABLE raw.price_history (
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    retailer_id             TEXT NOT NULL REFERENCES raw.retailers(retailer_id),
    effective_date          DATE NOT NULL,
    wholesale_price         NUMERIC(8,2) NOT NULL,
    shelf_price             NUMERIC(8,2),           -- U9 R2: A3.08's everyday shelf at the retailer's banner; NULL where it shelves no single size (Costco)
    PRIMARY KEY (sku, retailer_id, effective_date)
);

-- A7.18's retail events, in scan weeks (Sunday to Saturday). promo_cost is empty until U11 slice 9 prices what an event sells.
CREATE TABLE raw.promotions (
    promo_id                TEXT PRIMARY KEY,
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    retailer_id             TEXT NOT NULL REFERENCES raw.retailers(retailer_id),
    start_week              DATE NOT NULL,
    end_week                DATE NOT NULL,
    discount_depth_pct      NUMERIC(5,4) NOT NULL,
    promo_type              TEXT,
    promo_cost              NUMERIC(10,2),
    funding_mechanism       TEXT
);

-- A7.18's distributor events: a window in which the brand owes the distributor a manufacturer chargeback on each unit it
-- sells (ruled 2026-12-20: a table of its own). The rate is A4.13's, off the distributor's price, not a shelf depth.
CREATE TABLE raw.distributor_mcb_windows (
    mcb_id                  TEXT PRIMARY KEY,
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    distributor_id          TEXT NOT NULL REFERENCES raw.distributors(distributor_id),
    start_date              DATE NOT NULL,
    end_date                DATE NOT NULL,          -- the last day of the opening month
    mcb_rate_pct            NUMERIC(5,4) NOT NULL,
    UNIQUE (sku, distributor_id, start_date),
    CHECK (end_date >= start_date)
);

CREATE TABLE raw.scan_data (
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    store_id                TEXT NOT NULL REFERENCES raw.stores(store_id),
    week_ending             DATE NOT NULL,
    units_sold              INTEGER NOT NULL,
    dollars_sold            NUMERIC(10,2) NOT NULL,
    PRIMARY KEY (sku, store_id, week_ending)
);
CREATE INDEX idx_scan_data_store ON raw.scan_data(store_id);
CREATE INDEX idx_scan_data_week ON raw.scan_data(week_ending);

-- ============================================================
-- ORIGIN-R7 WRITE TARGETS (plan U8): N22, N35, N37, N17, N11
-- Schema only. U13 writes the in-window channel rows, U11 the two scripted
-- disasters' rows, Phase 4 the additive halves. G4's tables sit with the DTC
-- pipeline above; R6's raw.po_revisions (U10) follows the small-account tables it keys.
-- ============================================================

-- N22 / N37: the brand's marketplace accounts, Amazon (3P Seller Central with
-- FBA, A11.01) and Faire. Marketplace events resolve against these, never a listing.
CREATE TABLE raw.marketplace_accounts (
    marketplace_account_id  TEXT PRIMARY KEY,
    marketplace             TEXT NOT NULL CHECK (marketplace IN ('amazon', 'faire')),
    name                    TEXT NOT NULL,
    banner_type             TEXT NOT NULL CHECK (banner_type = 'marketplace')
);

-- N22: Amazon orders and order lines at SKU grain (seed_costing and the margin mart cost by SKU).
CREATE TABLE raw.amazon_orders (
    order_id                TEXT PRIMARY KEY,
    marketplace_account_id  TEXT NOT NULL REFERENCES raw.marketplace_accounts(marketplace_account_id),
    order_date              DATE NOT NULL,
    total_units             INTEGER NOT NULL,
    total_value             NUMERIC(12,2) NOT NULL
);
CREATE INDEX idx_amazon_orders_date ON raw.amazon_orders(order_date);

CREATE TABLE raw.amazon_order_lines (
    order_id                TEXT NOT NULL REFERENCES raw.amazon_orders(order_id),
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    quantity                INTEGER NOT NULL,
    unit_price              NUMERIC(8,2) NOT NULL,
    line_total              NUMERIC(10,2) NOT NULL,
    PRIMARY KEY (order_id, sku)
);

-- N22: one row per charge, group 9's seven marketplace_fees(t) components (A11.22,
-- A11.30, A11.31). Per-order fees carry their order; monthly fees carry none.
-- No vendor chargebacks and no shortage claims: a 3P brand has neither (A11.01).
CREATE TABLE raw.amazon_fees (
    fee_id                  TEXT PRIMARY KEY,
    marketplace_account_id  TEXT NOT NULL REFERENCES raw.marketplace_accounts(marketplace_account_id),
    order_id                TEXT REFERENCES raw.amazon_orders(order_id),
    fee_type                TEXT NOT NULL CHECK (fee_type IN
                                ('referral', 'fba_fulfillment', 'returnless_refund',
                                 'storage', 'inbound_placement', 'advertising', 'selling_plan')),
    fee_date                DATE NOT NULL,
    amount                  NUMERIC(10,2) NOT NULL,
    CHECK ((order_id IS NOT NULL) = (fee_type IN ('referral', 'fba_fulfillment', 'returnless_refund')))
);
CREATE INDEX idx_amazon_fees_order ON raw.amazon_fees(order_id);

-- N22: the brand's own offer's Buy Box share by SKU and week (A11.02).
CREATE TABLE raw.amazon_buy_box (
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    week_ending             DATE NOT NULL,
    buy_box_share           NUMERIC(5,4) NOT NULL CHECK (buy_box_share BETWEEN 0 AND 1),
    PRIMARY KEY (sku, week_ending)
);

-- N22: third-party sellers' listings of the brand's SKUs (disaster 1's week 2).
CREATE TABLE raw.amazon_3p_listings (
    listing_id              TEXT PRIMARY KEY,
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    seller_name             TEXT NOT NULL,
    listed_date             DATE NOT NULL,
    delisted_date           DATE,
    listed_price            NUMERIC(8,2) NOT NULL,
    units_listed            INTEGER
);

-- N35: MAP from year 3 (A3.12); the monitor of 3P listed price against DTC from
-- year 1, extended in year 3 to DTC price against MAP (owner, 2026-11-15); the
-- flagged violations are the monitor's output, each keyed to its reading and a DTC order.
CREATE TABLE raw.map_policy (
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    effective_date          DATE NOT NULL,
    map_price               NUMERIC(8,2) NOT NULL,
    PRIMARY KEY (sku, effective_date)
);

CREATE TABLE raw.map_price_monitor (
    reading_id              TEXT PRIMARY KEY,
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    reading_date            DATE NOT NULL,
    basis                   TEXT NOT NULL CHECK (basis IN ('3p_vs_dtc', 'dtc_vs_map')),
    observed_price          NUMERIC(8,2) NOT NULL,  -- 3P listed price, or the DTC price
    reference_price         NUMERIC(8,2) NOT NULL,  -- the DTC price, or MAP
    listing_id              TEXT REFERENCES raw.amazon_3p_listings(listing_id),
    map_effective_date      DATE,
    fired                   BOOLEAN NOT NULL,
    FOREIGN KEY (sku, map_effective_date) REFERENCES raw.map_policy(sku, effective_date),
    CHECK ((basis = 'dtc_vs_map') = (map_effective_date IS NOT NULL)),
    CHECK (reading_date >= map_effective_date)
);

-- A violation exists only under a policy in effect: its MAP's (sku, effective_date)
-- is a foreign key, and the violation falls on or after it.
CREATE TABLE raw.map_violations (
    violation_id            TEXT PRIMARY KEY,
    reading_id              TEXT NOT NULL REFERENCES raw.map_price_monitor(reading_id),
    order_id                TEXT NOT NULL REFERENCES raw.shopify_orders(order_id),
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    violation_date          DATE NOT NULL,
    observed_price          NUMERIC(8,2) NOT NULL,
    map_effective_date      DATE NOT NULL,
    FOREIGN KEY (sku, map_effective_date) REFERENCES raw.map_policy(sku, effective_date),
    CHECK (violation_date >= map_effective_date)
);

-- N37: the small-account tier, a channel of its own (owner, 2026-10-09): its own
-- accounts and order-to-cash tables, and no raw.retailers row.
CREATE TABLE raw.small_accounts (
    small_account_id        TEXT PRIMARY KEY,
    name                    TEXT NOT NULL,
    account_type            TEXT NOT NULL,
    origin                  TEXT NOT NULL CHECK (origin IN ('inbound', 'broker', 'faire', 'converted_from_dtc')),
    dtc_customer_id         TEXT,  -- the converted account's Shopify customer; no DTC customer table in the window
    rep                     TEXT,
    price_tier              TEXT NOT NULL,
    moq_cases               INTEGER,
    freight_policy          TEXT,
    payment_terms_days      INTEGER,
    first_order_date        DATE,
    last_order_date         DATE,
    banner_type             TEXT NOT NULL CHECK (banner_type = 'independent'),
    -- A converted account names its DTC customer and the rep who converted it; no other account has a DTC customer.
    CHECK (CASE WHEN origin = 'converted_from_dtc' THEN dtc_customer_id IS NOT NULL AND rep IS NOT NULL
                ELSE dtc_customer_id IS NULL END)
);

-- 05's order-level R6 columns; U13's writer fills them on insert, at revision zero. trade_allowance is not 05's: A11.29's
-- card for the order's year on what the order invoiced: accrued, not taken, whether or not the order is paid.
-- raw.small_account_remittances holds what was taken: never add the two.
CREATE TABLE raw.small_account_orders (
    order_id                TEXT PRIMARY KEY,
    small_account_id        TEXT NOT NULL REFERENCES raw.small_accounts(small_account_id),
    ordering_channel        TEXT NOT NULL CHECK (ordering_channel IN ('faire_marketplace', 'faire_direct', 'direct')),
    po_date                 DATE NOT NULL,
    requested_ship_date     DATE,
    total_units             INTEGER NOT NULL,
    total_value             NUMERIC(12,2) NOT NULL,
    freight_amount          NUMERIC(10,2) NOT NULL DEFAULT 0,
    handling_amount         NUMERIC(10,2) NOT NULL DEFAULT 0,
    order_status            TEXT NOT NULL CHECK (order_status IN
                                ('open', 'revised', 'partially_cancelled', 'cancelled', 'shipped')),
    cancelled_date          DATE,
    cancelled_by            TEXT,
    trade_allowance         NUMERIC(10,2) NOT NULL DEFAULT 0
);
CREATE INDEX idx_small_account_orders_account ON raw.small_account_orders(small_account_id);
CREATE INDEX idx_small_account_orders_po_date ON raw.small_account_orders(po_date);

-- 05's line columns; units_acknowledged is NULL for the non-EDI shops (A5.20).
CREATE TABLE raw.small_account_order_lines (
    order_id                    TEXT NOT NULL REFERENCES raw.small_account_orders(order_id),
    sku                         TEXT NOT NULL REFERENCES raw.product_master(sku),
    units_originally_requested  INTEGER NOT NULL,
    units_current               INTEGER NOT NULL,
    units_acknowledged          INTEGER,
    revision_count              INTEGER NOT NULL DEFAULT 0,
    is_cancelled                BOOLEAN NOT NULL DEFAULT FALSE,
    unit_price                  NUMERIC(8,2) NOT NULL,
    line_total                  NUMERIC(10,2) NOT NULL,
    PRIMARY KEY (order_id, sku)
);

CREATE TABLE raw.small_account_shipments (
    shipment_id             TEXT PRIMARY KEY,
    order_id                TEXT NOT NULL REFERENCES raw.small_account_orders(order_id),
    ship_date               DATE NOT NULL,
    delivery_date           DATE,
    carrier                 TEXT,
    units_shipped           INTEGER NOT NULL
);
CREATE INDEX idx_small_account_shipments_order ON raw.small_account_shipments(order_id);

CREATE TABLE raw.small_account_shipment_lines (
    shipment_id                 TEXT NOT NULL REFERENCES raw.small_account_shipments(shipment_id),
    sku                         TEXT NOT NULL REFERENCES raw.product_master(sku),
    units_originally_requested  INTEGER NOT NULL,
    units_shipped               INTEGER NOT NULL,
    shortfall_reason            TEXT,
    PRIMARY KEY (shipment_id, sku)
);

CREATE TABLE raw.small_account_receipt_lines (
    shipment_id             TEXT NOT NULL,
    sku                     TEXT NOT NULL,
    units_received          INTEGER NOT NULL,
    discrepancy_reason      TEXT,
    PRIMARY KEY (shipment_id, sku),
    FOREIGN KEY (shipment_id, sku)
        REFERENCES raw.small_account_shipment_lines(shipment_id, sku)
);

-- Faire pays the brand net of its commission and processing (A3.20); direct accounts pay in full.
CREATE TABLE raw.small_account_remittances (
    remittance_id           TEXT PRIMARY KEY,
    small_account_id        TEXT NOT NULL REFERENCES raw.small_accounts(small_account_id),
    ordering_channel        TEXT NOT NULL CHECK (ordering_channel IN ('faire_marketplace', 'faire_direct', 'direct')),
    received_date           DATE NOT NULL,
    gross_amount            NUMERIC(12,2) NOT NULL,
    fees_amount             NUMERIC(10,2) NOT NULL DEFAULT 0,
    trade_allowance         NUMERIC(10,2) NOT NULL DEFAULT 0,  -- as taken, beside what its order accrued: never add the two
    net_amount              NUMERIC(12,2) NOT NULL
);
CREATE INDEX idx_small_account_remittances_account ON raw.small_account_remittances(small_account_id);

-- R6 (spec 05, plan U10): every change to a purchase order after it was placed, all three order channels. Exactly one of
-- the three order keys is set. sku NULL is an action on the whole order; a whole-order cancel_order takes each open line
-- to zero and a whole-order date_change moves no units.
CREATE TABLE raw.po_revisions (
    revision_id             SERIAL PRIMARY KEY,
    order_id                TEXT REFERENCES raw.retailer_orders(order_id),
    distributor_order_id    TEXT REFERENCES raw.distributor_orders(order_id),
    n37_order_id            TEXT REFERENCES raw.small_account_orders(order_id),
    sku                     TEXT REFERENCES raw.product_master(sku),
    revision_number         INTEGER NOT NULL,
    revision_date           DATE NOT NULL,
    initiated_by            TEXT NOT NULL CHECK (initiated_by IN ('retailer', 'cinderhaven')),
    revision_type           TEXT NOT NULL CHECK (revision_type IN
                                ('cut', 'increase', 'cancel_line', 'cancel_order', 'date_change')),
    units_before            INTEGER,
    units_after             INTEGER,
    requested_ship_before   DATE,
    requested_ship_after    DATE,
    reason_code             TEXT NOT NULL,
    days_before_requested_ship INTEGER NOT NULL,  -- on the date in force; negative on a late_cancel
    CHECK (num_nonnulls(order_id, distributor_order_id, n37_order_id) = 1),
    UNIQUE (order_id, sku, revision_number),
    UNIQUE (distributor_order_id, sku, revision_number),
    UNIQUE (n37_order_id, sku, revision_number)
);
CREATE INDEX idx_po_revisions_date ON raw.po_revisions(revision_date);

-- Deductions that arrived with no type and were given one later, either wholesale channel's. changed_on is the day the partner's
-- backup named the type. Cinderhaven may have worked the type out from its own papers, and disputed, before it: from registry
-- rates, about 91% of the disputes on these deductions, 15% of all disputes, are filed before that day. Its early reading always
-- matches the backup, a known simplification: no rate of wrong guesses is registered.
CREATE TABLE raw.deduction_type_changes (
    deduction_id            TEXT PRIMARY KEY,
    changed_on              DATE NOT NULL,
    type_before             TEXT NOT NULL,
    type_after              TEXT NOT NULL,
    CHECK (type_before <> type_after)
);

-- Goods a wholesale customer sent back to the plant, as the warehouse logged them in: exactly one of the three shipment keys
-- is set. return_freight is what the haul back was billed, on its weight. It is the only freight itemised in raw: outbound
-- freight has no table.
CREATE TABLE raw.wholesale_returns (
    return_id                   TEXT PRIMARY KEY,
    retailer_shipment_id        TEXT REFERENCES raw.retailer_shipments(shipment_id),
    distributor_shipment_id     TEXT REFERENCES raw.distributor_shipments(shipment_id),
    small_account_shipment_id   TEXT REFERENCES raw.small_account_shipments(shipment_id),
    sku                         TEXT NOT NULL REFERENCES raw.product_master(sku),
    units_returned              INTEGER NOT NULL CHECK (units_returned > 0),
    received_date               DATE NOT NULL,
    weight_lbs                  NUMERIC(10,2) NOT NULL,
    return_freight              NUMERIC(10,2) NOT NULL,
    CHECK (num_nonnulls(retailer_shipment_id, distributor_shipment_id, small_account_shipment_id) = 1),
    UNIQUE (retailer_shipment_id, sku),
    UNIQUE (distributor_shipment_id, sku),
    UNIQUE (small_account_shipment_id, sku)
);
CREATE INDEX idx_wholesale_returns_date ON raw.wholesale_returns(received_date);

-- N22: A11.02's 3P/FBA event types and the Faire channel-conflict complaint
-- (disaster 2), keyed to the brand's marketplace account.
CREATE TABLE raw.marketplace_events (
    event_id                TEXT PRIMARY KEY,
    marketplace_account_id  TEXT NOT NULL REFERENCES raw.marketplace_accounts(marketplace_account_id),
    event_date              DATE NOT NULL,
    event_type              TEXT NOT NULL CHECK (event_type IN
                                ('fba_lost_damaged_reimbursement', 'customer_return_refund',
                                 'buy_box_loss', 'channel_conflict_complaint')),
    sku                     TEXT REFERENCES raw.product_master(sku),
    small_account_id        TEXT REFERENCES raw.small_accounts(small_account_id),  -- the complaining shop
    amount                  NUMERIC(10,2),
    resolution              TEXT,
    notes                   TEXT
);

-- N17: the invoice between a shipment and its remittance (03:81), keyed to exactly
-- one channel's shipment, as raw.po_revisions keys exactly one channel's order (05).
CREATE TABLE raw.invoices (
    invoice_id                  TEXT PRIMARY KEY,
    retailer_shipment_id        TEXT REFERENCES raw.retailer_shipments(shipment_id),
    distributor_shipment_id     TEXT REFERENCES raw.distributor_shipments(shipment_id),
    small_account_shipment_id   TEXT REFERENCES raw.small_account_shipments(shipment_id),
    invoice_date                DATE NOT NULL,
    terms                       TEXT NOT NULL,
    due_date                    DATE NOT NULL,
    invoice_amount              NUMERIC(12,2) NOT NULL,
    CHECK (num_nonnulls(retailer_shipment_id, distributor_shipment_id, small_account_shipment_id) = 1),
    CHECK (due_date >= invoice_date)
);

-- N11: the out-of-stock flag at SKU x store x week (03:99). Which episodes were
-- planted is quarantined (U4); nothing in raw references it.
CREATE TABLE raw.store_week_oos (
    sku                     TEXT NOT NULL REFERENCES raw.product_master(sku),
    store_id                TEXT NOT NULL REFERENCES raw.stores(store_id),
    week_ending             DATE NOT NULL,
    out_of_stock            BOOLEAN NOT NULL,
    PRIMARY KEY (sku, store_id, week_ending)
);

-- R7: the errors the company knows about (spec 06). An error nobody found has no row here.
CREATE TABLE raw.error_events (
    error_id            SERIAL PRIMARY KEY,
    occurred_date       DATE NOT NULL,
    actor               TEXT NOT NULL,
    actor_detail        TEXT,
    error_type          TEXT NOT NULL,
    entity_type         TEXT NOT NULL,
    entity_id           TEXT NOT NULL,
    detected_date       DATE NOT NULL,
    detected_by         TEXT NOT NULL,
    resolution          TEXT,               -- NULL while still open at the window's end
    financial_impact    NUMERIC(12,2),      -- NULL: not known yet, never 0.00. The dollars raw holds so far while resolution is NULL
    CHECK (detected_date >= occurred_date),
    CHECK (financial_impact IS NOT NULL OR resolution IS NULL)
);

-- Ownership (owned sequences follow their table) and grants travel with the schema (plan U4; roles in sql/truth_roles.sql):
-- DROP SCHEMA raw CASCADE takes its grants with it, so every rebuild restates them.
DO $$
DECLARE t record;
BEGIN
    EXECUTE 'ALTER SCHEMA raw OWNER TO cinderhaven_generator';
    FOR t IN SELECT c.relname, c.relkind FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
             WHERE n.nspname = 'raw' AND c.relkind IN ('r', 'p') LOOP
        EXECUTE format('ALTER %s raw.%I OWNER TO cinderhaven_generator',
                       'TABLE', t.relname);
    END LOOP;
END $$;
GRANT USAGE ON SCHEMA raw TO cinderhaven_dbt, cinderhaven_reader, cinderhaven_validator;
GRANT SELECT ON ALL TABLES IN SCHEMA raw TO cinderhaven_dbt, cinderhaven_reader, cinderhaven_validator;
-- pg_dump reads each serial's sequence: the reader's dump needs SELECT on them.
GRANT SELECT ON ALL SEQUENCES IN SCHEMA raw TO cinderhaven_reader;
