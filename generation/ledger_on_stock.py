"""The cash ledger on the stock the plant holds, for a rehearsal before the close (owner, 2026-12-26: "make the cash ledger read built stock";
ruling 20261226-1600). The rules are DECISIONS 2026-12-26, "The cash ledger on built stock: the rules, before a figure".

The vendored files are not edited: the vendored functions are swapped inside one process and put back. The peak, the first hold, its release and
the owners' note (A9.14, A10.07, A10.19) are worked out again by the registry's own rules, and a world reads the payments, purchases and hold days
that follow. What the plant PLANS on does not change, nor do the write-offs' dollars, so EBITDA is held. At the close this is a restatement in the
spec's own generator, and this module goes.

A reading is `how`, over `built`: {"held": 36 month means of finished goods, "sold": 3 years' cost of what sold}, built dollars, both loaded.
- "monthly": the built means month by month, the built Q4 build in them;
- "average": A9.12's days scaled until the ledger's own daily average is the built one in each year; its shape and +40% build stay.
"""
from __future__ import annotations

import hashlib
import json
import os
from contextlib import contextmanager
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
STOCK = HERE / "built_stock.json"
KEPT = HERE.parent / "output" / "ledger_on_stock"
YEARS = (2023, 2024, 2025)
MIDDLE = 15                                   # a month's mean is the stock at its middle, straight lines between
SEAM = "    relief = [cogs_y(yi[i]) * shape[i] for i in range(n)]\n"
SWAP = "    for i in range(n):\n        real = built_by_day(days[i])\n        inv[i], fg[i] = inv[i] - fg[i] + real, real\n"
SWAPPED = ("daily_ledger", "working_capital", "borrowing_base", "DIO", "WRITE_OFF")


def ledger_dollars(built: dict, cogs) -> list:
    """The month means in the ledger's dollars, $M: the days of its year's cost of goods the plant held, on the ledger's cost of goods."""
    return [held / built["sold"][k // 12] * cogs[k // 12] for k, held in enumerate(built["held"])]


def by_day(months: list):
    """The stock on a day, $M. Flat at the first month's mean before its middle, all of 2022 with it, and at the last month's after."""
    mids = [date(YEARS[0] + k // 12, k % 12 + 1, MIDDLE) for k in range(len(months))]

    def at(d):
        if d <= mids[0]:
            return months[0]
        for k in range(len(mids) - 1):
            if d < mids[k + 1]:
                return months[k] + (months[k + 1] - months[k]) * (d - mids[k]).days / (mids[k + 1] - mids[k]).days
        return months[-1]
    return at


def averages(led) -> list:
    return [sum(v for d, v in led["fg"].items() if d.year == y) / sum(d.year == y for d in led["fg"]) for y in YEARS]


@contextmanager
def put(G, F, built: dict, how: str):
    """The ledger on built stock while the block runs, then as vendored. EBITDA must not move."""
    def forget():
        F._CACHE.clear()
        G._MEMO.clear()
    forget()
    P = G.pnl()
    before, months = P["ebitda"], ledger_dollars(built, P["cogs"])
    want = [sum(months[12 * t:12 * t + 12]) / 12 for t in range(len(YEARS))]
    was = {name: getattr(G, name) for name in SWAPPED}
    try:
        if how == "monthly":
            text = Path(G.__file__).read_text(encoding="utf-8")
            assert text.count(SEAM) == 1
            G.built_by_day = by_day(months)
            start = text.index("def daily_ledger(")
            exec(compile(text[start:text.index("\ndef ", start)].replace(SEAM, SWAP + SEAM), "daily_ledger on built stock", "exec"), G.__dict__)

            def capital(cogs):
                """The year's figures on the same series: finished goods its mean, the build its highest month over the mean."""
                wc = was["working_capital"](cogs)
                build = [max(months[12 * t:12 * t + 12]) - want[t] for t in range(len(YEARS))]
                raw = [i - f for i, f in zip(wc["inv"], wc["fg"])]
                inv = [f + r for f, r in zip(want, raw)]
                opening = months[0] + wc["inv_pre"] * G.DAYS_RAW_PACK / G.DIO[0]
                return {**wc, "fg": want, "inv": inv, "build": build, "fg_share": [f / i for f, i in zip(want, inv)],
                        "nwc": [n + i - w for n, i, w in zip(wc["nwc"], inv, wc["inv"])],
                        "nwc_pre": wc["nwc_pre"] + opening - wc["inv_pre"], "inv_pre": opening}

            def base(wc):
                bb = was["borrowing_base"](wc)
                leg = [min(0.5 * (f + b), G.INV_SUBLIMIT) for f, b in zip(wc["fg"], wc["build"])]
                return {**bb, "inv_leg": leg, "base": [x - old + new for x, old, new in zip(bb["base"], bb["inv_leg"], leg)]}
            G.working_capital, G.borrowing_base = capital, base
            forget()
        elif how == "average":
            for _ in range(12):
                ratio = [w / a for w, a in zip(want, averages(F._daily()))]
                dio = [G.DAYS_RAW_PACK + (d - G.DAYS_RAW_PACK) * r for d, r in zip(G.DIO, ratio)]
                G.WRITE_OFF = [w * d / n for w, d, n in zip(G.WRITE_OFF, G.DIO, dio)]
                G.DIO = dio
                forget()
        elif how != "planned":
            raise ValueError(how)
        if any(abs(a - b) > 1e-9 for a, b in zip(before, G.pnl()["ebitda"])):
            raise RuntimeError("EBITDA moved: more than the stock changed")
        yield
    finally:
        for name, v in was.items():
            setattr(G, name, v)
        forget()


def figures(G, F) -> dict:
    alone, call = F._daily(), F.equity_call()
    capital = G.working_capital(G.pnl()["cogs"])
    walk = G.ledger(G.pnl()["ebitda"], capital, G.borrowing_base(capital))["peak"]
    return {"A9.14's November peak need, as signed is worked out $M": [round(v, 3) for v in walk],
            "average stock, the ledger's own $M": [round(v, 3) for v in averages(alone)],
            "A9.13's daily peak need each year $M, and its day": [[round(e["peak"], 3), str(e["peak_day"])] for e in G.daily_events(alone)],
            "first hold, no note": str(F.hold_day()), "note $M": call["size"], "note date": str(call["date"]),
            "holds with the note in": [str(d) for d in call["holds"]],
            "each supplier's hold and release, the note in":
                {s: [str(r["hold"]), str(r["release"])] for s, r in call["after"]["supplier"].items()}}


def apply(bundle) -> None:
    """`bundle`'s payments, purchases and holds from the ledger on built stock, where built_stock.json names a reading to build a world on.
    Kept on disk by what it was worked out from: every process of a world reads it."""
    want = json.loads(STOCK.read_text(encoding="utf-8")) if STOCK.is_file() else {}
    if not want:
        return
    import realism_bundle as rb
    G, F, gate = bundle._m["group9_ledger"], bundle._m["group10_floors"], bundle._gate
    prints = rb.AP_SCHEDULE, rb.COPACK_PURCHASES, rb.MATERIALS_PURCHASES
    key = hashlib.sha256(json.dumps([want, bundle.manifest["spec_commit"], Path(__file__).read_text(encoding="utf-8")]).encode()).hexdigest()
    kept = KEPT / f"{key}.json"
    if not kept.is_file():
        F._SOLVED["acct"] = bundle.solved_factor()
        with put(G, F, want, want["world_reads"]):
            printed = G.outputs()["printed"]
        KEPT.mkdir(parents=True, exist_ok=True)
        tmp = kept.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps([printed[a][label] for _g, a, label in prints], default=gate._encode), encoding="utf-8")
        os.replace(tmp, kept)
    for (g, a, label), v in zip(prints, json.loads(kept.read_text(encoding="utf-8"), object_hook=gate._decode)):
        bundle._overrides["printed", g, a, label] = v
