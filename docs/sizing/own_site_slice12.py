"""U11 slice 12, sized before anything is built: disaster 2's own-site promo, its floor, and the own site's customer errors.

    python docs/sizing/own_site_slice12.py SPEC          SPEC: the spec's checkout or vendor/realism. About two minutes, on a runner
    on GitHub: seed=5000 docs/sizing/own_site_slice12.py vendor/realism

The run seed matters. Section 5 prices a made-up ledger with the seeder's own deduction sizes (seed_assessment.size). At a built world's run seed that is
the answer key's own function, and the by-hand job rightly sends nothing.

Registry rates only: no database, no built world, no drawn order. No row says how many own-site promos ran, when, or on which sizes, and none says how
many orders the shops place, so nothing here picks a number: each table runs over several. What an ordinary shopper does at 25% off is in no row either;
the site-wide lines hold jars level."""
from __future__ import annotations

import random
import statistics
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "generation"), str(ROOT / "tests")]
import promo_cash  # noqa: E402

DEPTH, PROMO = 0.25, 6.74                # A3.18
TIER_3, HANDLING, SHOP_CASES = 5.00, 6.00, 3                     # A3.17: list, handling an order, the first order's cases
FLOOR, MAP, DEEPEST = 7.17, 7.49, 0.202  # A3.18 after the disaster (A3.17's band top); A3.12; A8.16's cap
CASE, RESALE_CASES = 12, 8               # A2.07's case; the scripted resale order
PARCEL = (20, 22, 24)                    # A3.26
SHOPS, LOW_ORDERS = 3, 4                 # A11.04: converted accounts in 2025, and orders an account a year
WEEKS, YEARS = 52, (2023, 2024, 2025)
SIGNED, CALLED = date(2024, 11, 28), date(2025, 3, 31)           # the registry's first hold; the first scripted day
NAMED = 2339                             # assessment_close.py: errors the ledger names today, three years, expected


def one_time(G, t: int) -> float:
    """The year's one-time own-site dollars, A8.01 on A8.02's split."""
    return G.own_site_dollars(t) * (1 - G.SS_SHARE[t])


def cost(G, t: int) -> float:
    """A3.01's landed cost of a jar in window year t, A9.16's index and A9.17's tariff in it."""
    return G.COST_12 * G._cost_index()[t] * (1 + G.TARIFF[t])


def per_jar(G, parcel: float) -> dict[str, float]:
    """What a jar leaves in 2025: sold to a shop on the site's promo, eight cases a parcel, and sold to it at tier 3. The shop pays wholesale freight and
    handling, so neither is Cinderhaven's; the small tier's own trade is (A11.29). A8.13's pick, carton and packing fall on the whole order."""
    jars, pound = RESALE_CASES * CASE, parcel / G.CASE_LB
    site = PROMO * (1 - G.PAYMENT) - cost(G, 2) - G.PER_UNIT - pound * G.CASE_LB / CASE - (G.CARTON + G.PICK + G.PACK_MATERIAL) / jars
    return {"on the promo": site, "at tier 3": TIER_3 * (1 - float(G.trade_rate_card(2)["small"])) - cost(G, 2)}


def site_wide(G, t: int, weeks: float) -> dict[str, float]:
    """A site-wide promo of `weeks` at 25% off in window year t, jars held level, the codes not stacked on it."""
    lost = one_time(G, t) * weeks / WEEKS * (1 - PROMO / G.JAR_ONE_TIME[t])
    return {"revenue": -lost, "jar": G.JAR_ONE_TIME[t] - (G.JAR_ONE_TIME[t] - PROMO) * weeks / WEEKS, "ebitda": -lost * (1 - G.PAYMENT)}


def resale(G, orders: int) -> dict[str, float]:
    """`orders` scripted resale orders in 2025, on top of A8.01's year."""
    jars = orders * RESALE_CASES * CASE
    base = one_time(G, 2) / G.JAR_ONE_TIME[2]
    return {"revenue": jars * PROMO, "discount": jars * (G.DTC_PRICE - PROMO), "jar": (one_time(G, 2) + jars * PROMO) / (base + jars),
            "ebitda": jars * per_jar(G, PARCEL[1])["on the promo"], "wholesale margin on the same jars": jars * per_jar(G, PARCEL[1])["at tier 3"]}


def disputes(G) -> list[tuple[float, float, float]]:
    """[(lost, won, $ a lost one costs)] by year: group 8's count on A8.03's lag, A8.04's fee."""
    import group8_dtc as D
    out = []
    for t, y in enumerate(YEARS):
        n, r = sum(v for (year, _), v in D.chargebacks().items() if year == y), G.own_site_returns(t)
        out.append((n * (1 - G.CB_WIN), n * G.CB_WIN, 1e6 * (r["disputes"] + r["fees"]) / (n * (1 - G.CB_WIN))))
    return out


def hiding(b, extra: int, cost_each: float, found: bool, seed: int = 7, outside: bool = False) -> str:
    """A6.07's solve on a made-up ledger of today's size with `extra` own-site errors: what the others' chance of hiding becomes. `outside`: as built,
    in the ledger and in neither share (owner, 2026-12-24)."""
    import seed_assessment as sa
    import seed_error_injection as inj
    rng = random.Random(seed)
    kinds, weight = ("receiving_miscount", "label_pallet_asn", "late_otif"), (5, 2, 3)
    error = lambda i, dollars, **k: inj.Error("made_up", date(YEARS[0], 1, 1), "retailer", "made_up", "made_up", f"X{i}", dollars,  # noqa: E731
                                              "receiving_miscount", "duplicate_deduction", "cinderhaven", **k)
    batch = [error(i, sa.size(rng, rng.choices(kinds, weight)[0], b)) for i in range(NAMED)]
    try:
        chances = inj.hidden_chances(batch + [error(f"d{i}", cost_each, **({"always_found": inj.LEDGER_END, "announced": outside} if found else {})) for i in range(extra)])
    except (ValueError, ZeroDivisionError) as why:
        return f"refused: {str(why)[:90]}"
    rest = [e.cost for e in batch]
    said = f"the rest hide {statistics.fmean(chances[:NAMED]):.0%} of the time, {sum(p * x for p, x in zip(chances, rest)) / sum(rest):.0%} of their dollars"
    if outside:
        return f"{said}: never found, {statistics.fmean(chances[:NAMED]):.0%} of the errors that could go unfound and {statistics.fmean(chances):.0%} of the whole ledger"
    return said if found or not extra else f"{said}, a dispute {statistics.fmean(chances[NAMED:]):.0%}"


def main() -> None:
    import realism_bundle
    G, _F = promo_cash.setup()
    b, base = realism_bundle.load(), G.pnl()["ebitda"]
    print("1. ONE 12 oz JAR IN 2025, $ left after its costs\n" + f"{'parcel a case':>16}{'on the promo':>16}{'at tier 3, after trade':>24}")
    for p in PARCEL:
        x = per_jar(G, p)
        print(f"{p:16}{x['on the promo']:16.2f}{x['at tier 3']:24.2f}")
    print(f"a first wholesale order of {SHOP_CASES} cases lands at " + " / ".join(f"{(SHOP_CASES * (CASE * TIER_3 + p) + HANDLING) / (SHOP_CASES * CASE):.2f}" for p in PARCEL))
    print("\n2. A SITE-WIDE PROMO at 25% off, jars held level, by weeks a year: revenue, A8.02's one-time jar, A9.02's EBITDA")
    for t, y in enumerate(YEARS):
        print(f"{y}: as printed ${one_time(G, t):,.0f} one-time, a jar {G.JAR_ONE_TIME[t]:.2f}, EBITDA {base[t]:.3f}M")
        for w in (1 / 7, 1, 2, 4, 8):
            x = site_wide(G, t, w)
            print(f"   {w:5.2f} weeks {x['revenue']:12,.0f}{x['jar']:8.3f}{base[t] + x['ebitda'] / 1e6:10.3f}")
    print("\n3. THE SHOPS' RESALE ORDERS on top of 2025, by orders a shop")
    print(f"A8.01's own site as printed ${G.own_site_dollars(2) / 1e6:.3f}M, a jar {G.JAR_ONE_TIME[2]:.4f}, EBITDA {base[2]:.3f}M")
    for n in (1, 2, 3, 4, 6, 8, 12):
        x = resale(G, n * SHOPS)
        print(f"   {n:3} each: revenue {x['revenue']:8,.0f}, discount {x['discount']:7,.0f}, own site ${(G.own_site_dollars(2) + x['revenue']) / 1e6:.3f}M, a jar {x['jar']:.4f}, "
              f"EBITDA {base[2] + x['ebitda'] / 1e6:.3f}M; margin on the promo {x['ebitda']:7,.0f}, at tier 3 {x['wholesale margin on the same jars']:7,.0f}")
    order = 1e6 * G.GROSS[2] * (1 - G.S_DTC) * G.SHARE["small"][2] / 100
    print(f"a small account is ${LOW_ORDERS * 450:,} a year (A11.04: {LOW_ORDERS} orders of about $450); the tier ${order:,.0f}")
    print("\n4. THE FLOOR: a 12 oz jar at the deepest promo it leaves, and at MAP")
    for name, price in (("no floor, 25% off", PROMO), ("the floor", FLOOR), ("A8.16's cap", G.DTC_PRICE * (1 - DEEPEST)), ("MAP", MAP)):
        print(f"   {name:20}{price:6.2f}  {1 - price / G.DTC_PRICE:6.1%} off")
    print("\n5. THE OWN SITE'S DISPUTES, expected, by year: lost, won, $ a lost one costs")
    lost = disputes(G)
    for y, (n, w, dollars) in zip(YEARS, lost):
        print(f"   {y}{n:8.0f}{w:7.0f}{dollars:9.2f}")
    n, dollars = round(sum(x[0] for x in lost)), statistics.fmean(x[2] for x in lost)
    print(f"beside {NAMED:,} errors the ledger names today:")
    for name, extra, found in (("none of them in the ledger", 0, True), ("the lost ones, always found", n, True), ("the lost ones, drawn like the rest", n, False),
                               ("the lost fraud and cancel disputes, always found", round(n * 0.55), True)):
        print(f"   {name:52}{hiding(b, extra, dollars, found)}")
    print(f"   {'the lost ones, in it and outside the shares (as built)':52}{hiding(b, n, dollars, True, outside=True)}")
    print(f"\n6. THE FIRST SUPPLIER HOLD, signed {SIGNED}")
    hold = lambda dated: promo_cash.run(("goods", dated))[1]  # noqa: E731
    print(f"   nothing added: {hold({})}")
    print(f"   disaster 2, its first dollar on {CALLED}: {hold({CALLED: 1e4})} with $10,000 out that day")
    for w in (1, 2, 4, 8):
        out = {date(YEARS[t], 4, 15): -site_wide(G, t, w)["ebitda"] for t in (0, 1)}
        print(f"   a site-wide promo of {w} weeks in 2023 and in 2024, each year's cost on 15 April: {hold(out)}")


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    main()
