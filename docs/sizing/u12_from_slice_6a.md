# What U12's Depends-on needs from U11 slice 6a

2026-12-24. The plan is in the spec repo and is not edited from here: this is the text to carry into its U12 Dependencies line. Nothing below read production.

## 1. The truth gate's table list, and every copy of it

- `quarantine/truth_gate.py` `TRUTH_TABLES` names **12** tables on the U11 branch. It names **6** on main. The six new ones: `injection_consequences`, `setup_errors`, `deduction_errors`, `uncharged_events`, `promo_marks` (slice 9's), `remittance_residual` (slice 10's).
- **A consumer's copy with six does not see the other six.** Code there that names `truth.deduction_errors` passes its gate. That table says which deductions were a mistake, which is what the deduction tools are asked to work out.
- `scripts/refresh_canonical.py` ships the file, so U12's refresh (classes A, B and D) and U22's (class C) carry the new list. `scripts/check_gate_presence.py` fails a repo whose copy is not the platform's.
- On this PC three consumer checkouts hold a copy, each with six: `cost-of-saying-yes`, `graded-answers-audit`, `price-point-architecture`. No other checkout under `projects/active` has a `quarantine/` folder. The fleet check gives the full answer.
- **Order:** the refresh runs after U11 is on main. A table U12 or Phase 4 adds later means a second refresh.
- The database role is the control that holds until then: no consumer login has USAGE on `truth`. `tests/test_truth_roles.py` pins the tables the validator may read.

- **2026-12-25:** the list now names **15**. Added since: `lot_errors` (slice 13's), `displaced_deductions` and `surge_sales` (slice 11's, disaster 1).

## 2. Raw columns and tables that change under a reader

- `raw.retailer_order_lines.po_unit_price` is new and NOT NULL. `stg_retailer_order_lines` carries it from today. `RAW_REFERENCE_COMMIT` has to move to a commit that has it, with the rest of U11's DDL.
- **`fct_retailer_shipment_lines` is the one mart that should read it**, beside `unit_price`: where a retailer took a price deduction, it is the units times the difference, summed over the order's lines. A gap can also stand with no deduction. `fct_retailer_deductions` can then point to its lines by `order_id`. No mart is changed yet.
- **`int_invoiced_lines` must not read it**, nor anything built on that model: an invoiced dollar is `unit_price`'s.
- **`timing_residual` changes its meaning once `seed_remittance_residual.RESIDUAL_ON` is on.** It is then a part of a payment's deduction lines and chargebacks, not an amount beside them. A reader that adds it to them, or takes it off a net, counts it twice.
  The sum in both reconciliation marts, `total_timing_residual`, is about five times larger and reads the same way. `scripts/query_canonical.py` prints a "classification rate" of shortfall less this column: on the new meaning that is not a rate of anything unexplained, so U12 drops it.
- **`quality_rejection` leaves the receipts' reasons and `receiving_discrepancy` the chargebacks'** (A6.21, slice 10). A check or a reader that lists either expects a row that no longer comes.
- `raw.error_events` is empty until `LEDGER_ON`. Do not relock a figure that reads it before then.

## 3. Consumers whose figures move because of 6a

Already in DECISIONS, 2026-12-23, "For U12's and the consumer pass's Depends-on": `product-data-health-audit`, `chargeback-prediction-model`, `price-point-architecture`. Added here: any tool that reads chargebacks or deductions by reason. Late fines, notice fines, miscounts and damage now follow events, on the accounts that charge for them.

## 4. The 30-seed run

- The truth job builds the wholesale steps since 2026-12-24. Its time and memory are not measured: read them on a six-seed run before the close run U12 waits for.
