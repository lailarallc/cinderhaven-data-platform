"""docs/sizing/remittance_residual.py: the row's residual on made-up payments, and its reading of the seeders' rows. PYTEST_DONT_REWRITE"""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

import pytest
import yaml

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / d) for d in ("generation", "docs/sizing")]
import po_world  # noqa: E402
import realism_bundle  # noqa: E402
import remittance_residual as sized  # noqa: E402


def test_the_base_and_the_tolerance_are_the_rows():
    rows = yaml.safe_load((realism_bundle.VENDOR / "anchors.yml").read_text(encoding="utf-8"))
    said = next(" ".join(r["value"].split()) for r in rows if r["anchor_id"] == "A4.19")
    assert said.startswith(f"Remittance residual target {100 * sized.ROW:.0f}% of REMITTANCE GROSS AMOUNT (denominator named), tolerance +/-{100 * sized.ROOM} pts.")


def test_the_registrys_dollars_are_the_ones_the_owner_ruled_on():
    """Spec DECISIONS, 2026-11-24: $585K / $731K / $841K, small shops in; about 40 / 34 / 30% of the pool as
    signed that day. The dollars are the ruling's still. A4.01's pool was signed smaller on 2026-12-29, so they are a larger share of it."""
    e, small = sized.expected(), sized.g9("SHARE")["small"]
    assert [round(x / (1 - s / 100), -3) for x, s in zip(e["new"], small)] == [585_000, 731_000, 841_000]
    assert [round(100 * x / (1 - s / 100) / p) for x, s, p in zip(e["new"], small, e["signed pool"])] == [53, 44, 39]


def test_a_payment_keeps_no_more_residual_than_its_operational_lines():
    pay = lambda i, day, operational: {"id": i, "account": "RET-X", "day": day, "gross": 1000.0, "operational": operational, "old": 3.0,  # noqa: E731
                                       "untyped": 0.0, "untyped in raw": 0.0}
    got = sized.carve([pay("a", "2023-05-01", 500.0), pay("b", "2023-06-01", 4.0), pay("c", "2025-01-02", 0.0)], 1)
    assert 19 <= got["2023"]["new"] <= 29 and got["2023"]["too small"] == 1 and 11 <= got["2023"]["missing"] <= 21
    assert got["2025"]["new"] == 0 and got["all"]["payments"] == 3 and got["to hold"]["old"] == 6 == got["2023"]["old"]


def test_the_floor_lifts_a_payment_to_its_untyped_lines_and_no_other():
    pay = lambda i, untyped, shown: {"id": i, "account": "RET-X", "day": "2024-05-01", "gross": 1000.0, "operational": 500.0, "old": 3.0,  # noqa: E731
                                     "untyped": untyped, "untyped in raw": shown}
    got = sized.carve([pay("a", 100.0, 40.0), pay("b", 5.0, 0.0)], 1)["all"]
    alone = sized.carve([pay("b", 0.0, 0.0)], 1)["all"]["new"]
    assert (got["untyped binds"], got["untyped in raw binds"], got["untyped over the band"]) == (1, 1, 1)
    assert got["with untyped"] == 100 + alone and got["with untyped in raw"] == 40 + alone and got["untyped"] == 105


def test_the_floors_are_the_types_steps_own_reading(monkeypatch):
    """What raw can show is what the step writes, and `other`; what arrived untyped holds it on every payment."""
    updates = []
    world = po_world.build(monkeypatch, updates)
    rows = [(d["deduction_id"], d[f"{ch}_id"], d["deduction_type"], d["amount"], date.fromisoformat(d["deduction_date"]), d["remittance_id"])
            for ch in ("retailer", "distributor") for d in world[f"raw.{ch}_deductions"]]
    shown, want = {r[0] for r in sized.types.plan([r[:5] for r in rows], sized.b, po_world.keys(world))}, {}
    for i, _, kind, amount, _, of in rows:
        if i in shown or kind == "other":
            want[of] = want.get(of, 0) + float(amount)
    read = sized.payments(world, updates, po_world.keys(world))
    assert all(abs(p["untyped in raw"] - want.get(p["id"], 0)) < .005 for p in read), "raw shows another floor than the sizing's"
    assert all(p["untyped in raw"] <= p["untyped"] + .005 and p["untyped"] <= p["operational"] + .005 for p in read), "the stages do not nest"
    assert any(p["untyped in raw"] < p["untyped"] for p in read)


def test_what_it_reads_off_the_seeders_adds_up_to_every_payment(monkeypatch):
    """Operational lines and trade are all a payment loses, but for trade's own rows in the deduction tables. A4.19's residual is inside the lines."""
    from seed_remittance_residual import RESIDUAL_ON
    assert RESIDUAL_ON
    updates = []
    world = po_world.build(monkeypatch, updates)
    read = {p["id"]: p for p in sized.payments(world, updates, po_world.keys(world))}
    outside = {}
    for ch in ("retailer", "distributor"):
        for d in world[f"raw.{ch}_deductions"]:
            if d["deduction_type"] not in sized.TYPES:
                outside[d["remittance_id"]] = outside.get(d["remittance_id"], 0) + float(d["amount"])
    done = {r[-1]: r for sql, rows in updates if "_remittances " in sql for r in rows}
    assert len(read) == len(done) and set(read) == set(done)
    off = [i for i, p in read.items() if abs(float(done[i][1]) - float(done[i][2]) - p["operational"] - outside.get(i, 0)) > .02]
    assert not off, "a payment loses dollars the sizing does not read"


def test_a_built_worlds_run_seed_is_refused(monkeypatch):
    monkeypatch.setenv("CINDERHAVEN_RUN_SEED", "0")
    with pytest.raises(SystemExit, match="built world"):
        sized.main()
