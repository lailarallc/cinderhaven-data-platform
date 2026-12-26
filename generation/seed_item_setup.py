"""Item-setup errors, planted (plan U11 slice 6a; A6.01, A6.16, A6.22; owner, 2026-12-23).

A new size goes live at a partner with a wrong or missing attribute (seed_error_injection.setup_errors). Until the partner's
file is right, each line of that size shipped there may be charged back as a label fault. Three consequences reach raw:

- a `label_fine` chargeback, in the month the load arrived, with its order and shipment;
- a `data_defect` revision, where Cinderhaven changed a PO that carried the size (seed_po_revisions), at $0;
- a raw.error_events row, if somebody at Cinderhaven found the error (written by the last ledger step).

The two wholesale seeders draw the charges (`charges`) beside their shipments, because the remittance nets them off. This
module's step runs after both. It checks that every charge and data_defect revision has an error behind it, and writes one
truth.setup_errors row for every error, charged or not. None of that reads a fate. The charged errors' ledger rows come last, with
every other stream's (seed_error_ledger.py): `named` hands them over, `record` notes their ids.

What the undated setups cost is not here: 112 setups that stood on the window's first day have no registered date, so they
get no error. The label dollars sit below A6.26's 40% of label/ASN by that much. Reported, not closed.
"""
from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date

import psycopg2

import realism_bundle
import seed_error_injection as injection
import seed_lot_errors
import seed_orders
from seed_config import A622_LIFT, A622_LIFTED, A622_START, DATABASE_URL, SETUP_CHARGE_SEED, keyed_rng
from seed_error_injection import Consequence, Error, Named, SetupError
from seed_ladder import CENTS, cents
from truth_writer import link_truth, populate_truth

STREAM = injection.PRE_WINDOW_STREAM
CHARGE_TYPE = "label_pallet_asn"          # A4.05's type; the chargeback tables call it label_fine
REASON = "label_fine"
SETUP_COLUMNS = ("account_id", "sku", "live_date", "attributes", "file_corrected_date")
#: (raw table, its account column, its order column on raw.po_revisions)
CHANNELS = (("retailer", "order_id"), ("distributor", "distributor_order_id"))


@dataclass(frozen=True)
class Charge:
    account: str
    sku: str
    month: str
    amount: float
    field: str                            # what the partner says was wrong: one of the error's attributes
    order_id: str
    shipment_id: str


def chance(account: str) -> float:
    """A6.22's starting P(deduction | label fault), lifted where the retailer deducts by machine. U11's solve moves it."""
    return min(1.0, A622_START["label_fault"] * (A622_LIFT if account in A622_LIFTED else 1))


def fine(rng, b) -> float:
    """One fine: a log-normal with A10.17's mean, as wide as its band."""
    g10 = lambda n: b.constant("group10_floors", n)  # noqa: E731
    low, high = g10("A1017_BAND")[CHARGE_TYPE]
    sigma = math.log(high / low) / g10("P10_P90_Z")
    return cents(rng.lognormvariate(math.log(g10("A1017_MEAN")[CHARGE_TYPE]) - sigma * sigma * injection.HALF, sigma)) / CENTS


def charges(errors: dict[tuple[str, str], SetupError], account_of: dict[str, str], shipments, lines, b, names: dict[str, str]) -> list[Charge]:
    """The label charges on `shipments`, whose first four fields are the id, the order, the ship day and the day it arrived. `lines`
    {shipment: [(size, ordered, shipped, ...)]}, `account_of` {order: account}, `errors` {(account, size): error}. A line is charged at
    most once. A load that has not arrived is not charged. Each line draws on its own stream, keyed by what its order is: `names`,
    seed_deductions.order_names'."""
    out = []
    for shipment_id, order_id, shipped_on, arrived in (s[:4] for s in shipments):
        account = account_of[order_id]
        for sku, _ordered, units in (ln[:3] for ln in lines[shipment_id]):
            e = errors.get((account, sku))
            if not e or not units or arrived is None or not e.uncorrected(date.fromisoformat(str(shipped_on))):
                continue
            rng = keyed_rng(SETUP_CHARGE_SEED, names[order_id], sku)
            if rng.random() < chance(account):
                day = date.fromisoformat(str(arrived))
                out.append(Charge(account, sku, str(day.replace(day=1)), fine(rng, b), rng.choice(e.attributes), order_id, shipment_id))
    return out


def by_pair(plan) -> dict[tuple[str, str], SetupError]:
    """{(account, size): error} off the POs the seeders ship, [(account, seed_po_revisions.Order)]."""
    return {(account, sku): e for account, o in plan for sku, e in o.wrong.items()}


# ---------------------------------------------------------------- the record
def error_of(e: SetupError, cost: float) -> Error:
    """The ledger's form of a setup error. Its cost is what the window's charges add up to; 2022's are not generated."""
    return Error(stream=STREAM, occurred=e.live, actor="cinderhaven_staff", error_type=STREAM, entity_type="account_sku",
                 entity_id=f"{e.account}|{e.sku}", cost=cost, deduction_type=CHARGE_TYPE, lag=STREAM, cost_borne_by="cinderhaven",
                 control="item_setup_preflight")


def trace(errors: dict[tuple[str, str], SetupError], charged: dict, revised: dict) -> list[Named]:
    """Every error that was charged, with its rows in raw: `charged` {(account, size): [(table, chargeback id, dollars)]}, `revised`
    {(account, size): [revision id]}. A charge or a revision with no such error is refused."""
    if set(charged) - set(errors) or set(revised) - set(charged):
        raise RuntimeError("a label charge has no setup error behind it, or a data_defect revision has no charged one")
    injection.check_charge_days(STREAM, (errors[pair].live for pair in charged))
    return [Named(error_of(errors[pair], sum(cents(v) for *_, v in charged[pair]) / CENTS),
                  (*(Consequence(table, {"chargeback_id": i}, float(v)) for table, i, v in charged[pair]),
                   *(Consequence("raw.po_revisions", {"revision_id": i}) for i in revised.get(pair, ()))))
            for pair in sorted(charged)]


def read(cur, errors: dict[tuple[str, str], SetupError]) -> tuple[dict, dict]:
    """What the two seeders wrote for these errors: planted()'s `charged` and `revised`. A misprinted lot's label charge is not a setup's."""
    charged, revised, misprints = defaultdict(list), defaultdict(list), seed_lot_errors.charged()
    for channel, _ in CHANNELS:
        cur.execute(f"SELECT {channel}_id, sku, chargeback_id, amount, shipment_id FROM raw.{channel}_chargebacks WHERE reason = %s ORDER BY chargeback_id",
                    (REASON,))
        for account, sku, i, amount, shipment in cur.fetchall():
            if (shipment, sku) in misprints:
                continue
            charged[account, sku].append((f"raw.{channel}_chargebacks", i, amount))
    for channel, order_column in CHANNELS:
        cur.execute(f"SELECT o.{channel}_id, r.revision_id, r.revision_date, r.sku, array_agg(l.sku) FROM raw.po_revisions r "
                    f"JOIN raw.{channel}_orders o ON o.order_id = r.{order_column} JOIN raw.{channel}_order_lines l ON l.order_id = o.order_id "
                    "WHERE r.reason_code = 'data_defect' GROUP BY 1, 2, 3, 4 ORDER BY 2")
        for account, i, day, sku, on_po in cur.fetchall():
            # a whole-order row answers to the first size of its PO that was wrong that day and was charged
            cause = next((s for s in ([sku] if sku else sorted(on_po)) if (account, s) in charged and (account, s) in errors
                          and errors[account, s].uncorrected(day)), None)
            revised[account, cause].append(i)
    return charged, revised


def drawn(cur) -> dict[tuple[str, str], SetupError]:
    """{(account, size): error} off the shelf log, as the two seeders drew them."""
    first = {account: sales.first for account, sales in seed_orders.load_sales(cur).items()}
    return {(e.account, e.sku): e for e in injection.setup_errors(injection.setups(first))}


def named(conn) -> list[Named]:
    """This stream's errors for the last ledger step."""
    with conn.cursor() as cur:
        errors = drawn(cur)
        return trace(errors, *read(cur, errors))


def record(conn, ids: Sequence[tuple[Named, int]]) -> None:
    link_truth(conn, "setup_errors", ("account_id", "sku"), "injection_id", [(*n.error.entity_id.split("|"), i) for n, i in ids])


def main():
    if not injection.injecting():
        print("The pre-injection world plants no setup error.")
        return
    conn = psycopg2.connect(DATABASE_URL)
    with conn, conn.cursor() as cur:
        errors = drawn(cur)
        trace(errors, *read(cur, errors))
        populate_truth(conn, "setup_errors", SETUP_COLUMNS,
                       [(e.account, e.sku, e.live, list(e.attributes), e.corrected) for _, e in sorted(errors.items())])
    conn.close()
    print("Setup errors recorded.")               # never how many: an aggregate of truth is truth (DECISIONS 2026-11-09)


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a world build")
    main()
