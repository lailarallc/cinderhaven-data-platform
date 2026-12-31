"""U9's draw arms on raw.scan_data (U9 close-out, owner 2026-12-15). PYTEST_DONT_REWRITE

Four of U9's owed parity arms are draws: the scan seeder's noise terms (generation/seed_scan_data.py). A draw is
tested across seeds (plan, "Draws are tested across seeds"): each run seed's statistic is recorded and
tests/seed_runs.py tests the cross-seed mean against the centre the generator reads, at 17(a)'s family-wise width.
The estimators were fixed from the seeder's model before any seed was measured; none is fitted to a seed.

- A7.03: the measured velocity by window year, the solve's own measure: units over door-SKU-weeks, Costco out,
  the distributor-served independents weighted at A7.28's reporting share on both sides. Centre: A7.03's printed
  velocity (the solve's target, `scan_identity()`'s upw).
- A1.04: measured scan revenue by window year, $M: the same doors and weights in dollars, each year's weekly mean over
  the identity's 52 weeks. Centre: `scan_revenue()`, A1.04's identity with each size at its own shelf (owner, 2026-12-19).
- A11.28 week term: within a door-SKU, y1's weekly units against their known factors (seasonality and story
  trend divided out): the excess of the variance over Poisson, as a log-normal's log-sd. Centre SIGMA_WEEK.
- A11.27 door term: within a (SKU, banner) cell, the log-sd of the door-SKUs' y1 rates, less each rate's own
  sampling noise. A7.02's ACV term is part of it, as SIGMA_DOOR is. Centre SIGMA_DOOR.
- A11.21 account factor (A11.27's solved log-sd keys): the residual log-sd of the cells' mean rates after SKU and
  banner effects, on the fit's residual degrees of freedom, less the cells' sampling noise. Centre: the sigma the seeder
  draws the factor at (shelf_plan.account_sigma, A11.21's solved factor). The seeder's own check: it does not watch the
  spread A11.21 signs for a carried set (ruling 20261221-0030).
- A10.16 catalogue multiplier: the log-sd of the SKU effects of that fit, less the account factor's share
  averaged into each and the cells' noise. Centre SIGMA_VELOCITY.

The four sigma estimators read y1's weeks of the door-SKUs authorized at window start, so no ramp (A7.08) enters.
Registered before the rerun (owner, 2026-12-16, DECISIONS 2026-12-16):
- all four read none of a door-SKU's weeks with a day of a supplier outage (A7.14's episodes,
  truth.outage_episodes): they are spreads of demand, an outage A7.14's planted mechanism. Until then outages were
  in: week sigma read 0.331 against 0.30 at every seed, door sigma 0.566 against 0.55;
- the week and door terms are each corrected for their estimator's bias, measured on the built worlds' own layouts
  (WEEK_BIAS, DOOR_BIAS, 2026-12-20), in the reported figure only: sigma_door takes the raw week term and two_way the raw
  door term, as both were calibrated; the account term for its own (ACCOUNT_BIAS, 2026-12-21), measured on the close run's
  window-start layouts alone, since a two-way fit on 31 residual degrees of freedom reads its square root low.
"""
from __future__ import annotations

import math
import statistics
import sys
from pathlib import Path

_GEN = str(Path(__file__).resolve().parents[1] / "generation")
if _GEN not in sys.path:  # seed_runs.py runs as a script, outside pytest's pythonpath
    sys.path.append(_GEN)

DOOR_BIAS = -0.0038  # contract: not a registry value -- sigma_door's mean miss on 210 redraws at 0.55 over 30 built worlds'
#                      layouts, every week in and no truth read: 0.54615 (se 0.00109), tests/door_bias.py, bias run 51994724895 (DECISIONS 2026-12-26)
WEEK_BIAS = -0.0005  # contract: not a registry value -- sigma_week's mean miss on 210 redraws at 0.30 over 30 built worlds'
#                      weeks, every week in and no truth read: 0.29953 (se 0.00010), tests/week_bias.py, bias run 51994724895 (DECISIONS 2026-12-26)
ACCOUNT_BIAS = -0.0035  # contract: not a registry value -- two_way's mean miss on 2,010 redraws at A11.21's solved 0.57 over the
#                        close run's 30 window-start y1 layouts, no sales or truth read: 0.56651 (se 0.00163), tests/account_bias.py
#                        (ruling 20261221-0030, DECISIONS 2026-12-21)
# ci_seeds.calibration_key of the store sales both were measured on; a close run refuses any other. This branch's own: calibration run 52838398469 read both the same at four decimals (DECISIONS 2026-12-30)
CALIBRATED_ON = "128b5aaf988fc9484e2d2869d8dafea1433ca4c36c8c5c47b96912ca8e9d5f6c"
YEAR0 = 2023  # contract: not a registry value -- window year 1 (seed_config.WINDOW_START's year)


def _gen():
    import seed_config
    import seed_scan_data
    return seed_config, seed_scan_data


def centres(bundle) -> dict[str, float]:
    import shelf_plan
    F = lambda n: bundle.constant("group10_floors", n)  # noqa: E731
    v = bundle.printed("group10_floors", "A7.03", "A7.03 velocity, units per SKU per store per week")
    out = {f"a703_velocity[y{t + 1}]": float(v[t]) for t in range(3)}
    out.update({"a1128_sigma_week": F("SIGMA_WEEK"), "a1127_sigma_door": F("SIGMA_DOOR"),
                "a1127_sigma_account": shelf_plan.account_sigma(bundle), "a1016_sigma_velocity": F("SIGMA_VELOCITY")})
    out.update({f"a104_scan_revenue[y{t + 1}]": float(r["revenue"]) for t, r in enumerate(F("scan_revenue")())})
    return out


WEEKS = 52  # contract: not a registry value -- the weeks group 10's identity puts in a year


def revenue_by_year(cur, reporting: float) -> tuple[list[float], list[float]]:
    """(A1.04's dollars, what was paid), $M a year. A1.04 prices every measured unit at its everyday shelf (its formula: units x size
    shelf), so it is read off the units: a promoted price is not a miss on it. What shoppers paid is the dollars column, a quantity of its
    own. Until promotions sell the two are the same to the cent (owner queue 20261223-2023, for owner review)."""
    C, _S = _gen()
    cur.execute("""
        SELECT d.sku, s.retailer_id, extract(year FROM d.week_ending)::int - %s, sum(d.units_sold), sum(d.dollars_sold)
        FROM raw.scan_data d JOIN raw.stores s USING (store_id)
        WHERE s.retailer_id IS DISTINCT FROM 'RET-COSTCO' AND extract(year FROM d.week_ending) < %s
        GROUP BY 1, 2, 3""", (YEAR0, YEAR0 + 3))
    everyday, paid = [0.0] * 3, [0.0] * 3
    for sku, rid, t, units, dollars in cur.fetchall():
        chain, weight = (C.RETAILER_BANNER[rid], 1.0) if rid else ("independents", reporting)
        everyday[t] += weight * float(units) * C.shelf_price(chain, sku, t)
        paid[t] += weight * float(dollars)
    ends = _S.get_week_endings(C.WINDOW_START, C.WINDOW_END)
    a_year = [WEEKS / sum(w.year == YEAR0 + t for w in ends) / 1e6 for t in range(3)]
    return [v * k for v, k in zip(everyday, a_year)], [v * k for v, k in zip(paid, a_year)]


def chain_weights(bundle) -> list[dict]:
    """Each chain's weight in A7.03's blend by window year: its registered live door-SKU-weeks, the independents' at A7.28's
    share, Costco out. The registry's own weights (scan_identity's live_meas), not the built world's."""
    F = lambda n: bundle.constant("group10_floors", n)  # noqa: E731
    live, share = F("live_door_sku_weeks"), F("A728_DISTRIBUTOR_REPORTING")
    return [{b: live(b, t) * (share if b == "independents" else 1.0) for b, doors in F("A704_DOORS").items()
             if b != "Costco" and doors[t]} for t in range(3)]


def built_grid(pairs, ends) -> list[dict]:
    """[{chain: authorized door-SKU-weeks}] by year, from (chain, first day, day gone or None, door-SKUs): a week counts whole
    from the day the door-SKU opens, and the last is the one before the day it leaves, as seed_scan_data counts them."""
    out = [{} for _ in range(3)]
    for chain, first, gone, n in pairs:
        for end in ends:
            if end >= first and (gone is None or end < gone):
                year = out[end.year - YEAR0]
                year[chain] = year.get(chain, 0) + n
    return out


def blend(units, grid, weights) -> list[float]:
    """A7.03 by year: each chain's units over its own built grid, blended at the registry's weights. The calendar counts a
    ramped door's weeks whole, so the built grid leans to chains opening doors (ruling 20261220-1900)."""
    return [sum(w * units[t][b] / grid[t][b] for b, w in weights[t].items()) / sum(weights[t].values()) for t in range(3)]


def velocity_by_year(cur, bundle) -> list[float]:
    """A7.03 as the row defines it: 12 oz sauce units over authorized door-SKU-weeks, never-stocked and went-dark pairs'
    weeks among them (owner, 2026-12-18), Costco out and the independents at A7.28's share on both sides. Units and grid
    are the world's; `chain_weights` are the registry's."""
    C, S = _gen()
    real = S.real_per_sauce_unit(bundle)
    chain = lambda rid: C.RETAILER_BANNER[rid] if rid else "independents"  # noqa: E731
    units = [{} for _ in range(3)]
    cur.execute("""
        SELECT d.sku, s.retailer_id, extract(year FROM d.week_ending)::int - %s, sum(d.units_sold)
        FROM raw.scan_data d JOIN raw.stores s USING (store_id)
        WHERE s.retailer_id IS DISTINCT FROM 'RET-COSTCO' GROUP BY 1, 2, 3""", (YEAR0,))
    for sku, rid, t, u in cur.fetchall():
        units[t][chain(rid)] = units[t].get(chain(rid), 0.0) + float(u) / real[sku]
    cur.execute("""
        SELECT s.retailer_id, first, gone, count(*)
        FROM (SELECT sku, store_id, min(authorized_date) AS first, max(deauthorized_date) AS gone FROM raw.distribution_log
              GROUP BY 1, 2) a
        JOIN raw.stores s USING (store_id) WHERE s.retailer_id IS DISTINCT FROM 'RET-COSTCO' GROUP BY 1, 2, 3""")
    grid = built_grid([(chain(rid), first, gone, n) for rid, first, gone, n in cur.fetchall()],
                      S.get_week_endings(C.WINDOW_START, C.WINDOW_END))
    return blend(units, grid, chain_weights(bundle))


def y1_pairs(cur, outages_out: bool = True):
    """{(sku, store): (banner, [(units, known factor)])} for y1's weeks of the window-start door-SKUs, Costco and the launches out (a
    launch listed on the window's first day still climbs A7.08's ramp), and
    no week with a day of a supplier outage (A7.14's episodes, truth.outage_episodes): the four terms are spreads of
    demand, and an outage is A7.14's mechanism (owner, 2026-12-16, DECISIONS). `outages_out=False` reads no truth and
    leaves every week in: the calibration's design (tests/week_bias.py), whose figure is public."""
    import realism_bundle
    C, S = _gen()
    from seed_season import week_index
    real = S.real_per_sauce_unit(realism_bundle.load())  # a size's units are known multiples of A7.03's
    weeks = S.get_week_endings(C.WINDOW_START, C.WINDOW_END)
    n_weeks = len(weeks)
    no_outage = """
          AND NOT EXISTS (SELECT 1 FROM truth.outage_episodes o
                          WHERE o.sku = d.sku AND o.store_id = d.store_id
                            AND o.start_date <= d.week_ending AND o.end_date >= d.week_ending - 6)"""
    cur.execute("""
        WITH ws AS (SELECT sku, store_id FROM raw.distribution_log WHERE sku <> ALL (%s) GROUP BY 1, 2
                    HAVING min(authorized_date) <= %s)
        SELECT d.sku, d.store_id, s.retailer_id, d.week_ending, d.units_sold
        FROM raw.scan_data d JOIN ws USING (sku, store_id) JOIN raw.stores s USING (store_id)
        WHERE d.week_ending < %s AND s.retailer_id IS DISTINCT FROM 'RET-COSTCO'""" + (no_outage if outages_out else ""),
                ([p["sku"] for p in C.LAUNCH_SKUS], C.WINDOW_START, C.WINDOW_START.replace(year=YEAR0 + 1)))
    out: dict = {}
    for sku, store, rid, week, units in cur.fetchall():
        i = (week - weeks[0]).days // 7
        c = week_index(sku, week) * S.story_trend(sku, rid, i / n_weeks) * real[sku]
        bn = C.RETAILER_BANNER[rid] if rid else "independents"
        out.setdefault((sku, store), (bn, []))[1].append((units, c))
    return out


def pair_rates(pairs) -> dict:
    """{(sku, store): (banner, rate m, sum c, sum c^2, units, weeks)}: m = units over the known factors' sum."""
    out = {}
    for k, (bn, obs) in pairs.items():
        u = sum(x for x, _ in obs)
        cs = sum(c for _, c in obs)
        c2 = sum(c * c for _, c in obs)
        out[k] = (bn, u / cs if cs else 0.0, cs, c2, u, len(obs))
    return out


def sigma_week(pairs, rates) -> float:
    """exp(s^2) - 1 = sum((u - c m)^2 - c m) / sum(c^2 m^2), the deviations taken n/(n-1) for m's own estimate."""
    num = den = 0.0
    for k, (bn, obs) in pairs.items():
        m, n = rates[k][1], len(obs)
        if m <= 0 or n < 2:
            continue
        num += n / (n - 1) * sum((u - c * m) ** 2 for u, c in obs) - sum(c * m for _, c in obs)
        den += sum((c * m) ** 2 for _, c in obs)
    return math.sqrt(math.log1p(num / den))


def _noise(rate, s_week) -> float:
    """A door-SKU rate's own sampling variance in logs: Poisson plus the week term, by the delta method."""
    _bn, m, cs, c2, _u, _n = rate
    return 1.0 / (m * cs) + math.expm1(s_week ** 2) * c2 / cs ** 2


def sigma_door(rates, s_week) -> float:
    """Pooled within-cell variance of log rates, less the rates' mean sampling variance."""
    cells: dict = {}
    for (sku, _store), r in rates.items():
        if r[1] > 0:
            cells.setdefault((sku, r[0]), []).append(r)
    ss = df = noise = 0.0
    for rs in cells.values():
        if len(rs) < 2:
            continue
        xs = [math.log(r[1]) for r in rs]
        mu = statistics.fmean(xs)
        ss += sum((x - mu) ** 2 for x in xs)
        df += len(xs) - 1
        noise += sum(_noise(r, s_week) for r in rs) * (len(xs) - 1) / len(xs)
    return math.sqrt(max(0.0, (ss - noise) / df))


def two_way(rates, s_door) -> tuple[float, float]:
    """(account sigma, catalogue sigma) from the (SKU, banner) cells' log mean rates: g = mu + a_sku + b_banner + e.
    e's variance on the fit's residual df, less the cells' noise (a mean of n door draws: expm1(s_door^2) / n), is
    the account factor's; the SKU effects' variance, less what each averages of e and the noise, the catalogue's."""
    cells: dict = {}
    for (sku, _store), r in rates.items():
        cells.setdefault((sku, r[0]), []).append(r[1])
    g = {k: math.log(statistics.fmean(v)) for k, v in cells.items() if statistics.fmean(v) > 0}
    noise = {k: math.expm1(s_door ** 2) / len(cells[k]) for k in g}
    skus = sorted({s for s, _ in g})
    banners = sorted({b for _, b in g})
    a = dict.fromkeys(skus, 0.0)
    b = dict.fromkeys(banners, 0.0)
    mu = statistics.fmean(g.values())
    for _ in range(200):
        for s in skus:
            a[s] = statistics.fmean(g[k] - mu - b[k[1]] for k in g if k[0] == s)
        for bn in banners:
            b[bn] = statistics.fmean(g[k] - mu - a[k[0]] for k in g if k[1] == bn)
        shift = statistics.fmean(a.values())
        a = {s: v - shift for s, v in a.items()}
        mu += shift
    ss = sum((g[k] - mu - a[k[0]] - b[k[1]]) ** 2 for k in g)
    df = len(g) - len(skus) - len(banners) + 1
    s_acct2 = max(0.0, ss / df - statistics.fmean(noise.values()))
    n_b = {s: sum(1 for k in g if k[0] == s) for s in skus}
    spill = statistics.fmean((s_acct2 + statistics.fmean(noise[k] for k in g if k[0] == s)) / n_b[s] for s in skus)
    s_cat2 = max(0.0, statistics.variance(a.values()) - spill)
    return math.sqrt(s_acct2), math.sqrt(s_cat2)


#: The four spreads leave out the weeks truth.outage_episodes names, so they are truth-derived: judged on the truth side,
#: pass or fail only (owner, 2026-12-19). The velocity and revenue arms read raw tables alone.
TRUTH_SIDE = ("a1128_sigma_week", "a1127_sigma_door", "a1127_sigma_account", "a1016_sigma_velocity")


def measure(cur, bundle) -> dict[str, float]:
    """One seed's raw-table statistics, keyed as `centres` keys them."""
    out = {f"a703_velocity[y{t + 1}]": v for t, v in enumerate(
        velocity_by_year(cur, bundle))}
    everyday, paid = revenue_by_year(cur, bundle.constant("group10_floors", "A728_DISTRIBUTOR_REPORTING"))
    out.update({f"a104_scan_revenue[y{t + 1}]": v for t, v in enumerate(everyday)})
    out.update({f"scan_dollars_paid[y{t + 1}]": v for t, v in enumerate(paid)})     # no centre: printed, judged by the bridge
    return out


def measure_truth_side(cur) -> dict[str, float]:
    """One seed's four spreads. Reads truth: the values go to the truth-side store and nowhere else."""
    pairs = y1_pairs(cur)
    rates = pair_rates(pairs)
    s_week = sigma_week(pairs, rates)
    s_door = sigma_door(rates, s_week)
    s_acct, s_cat = two_way(rates, s_door)
    return {"a1128_sigma_week": s_week - WEEK_BIAS, "a1127_sigma_door": s_door - DOOR_BIAS, "a1127_sigma_account": s_acct - ACCOUNT_BIAS,
            "a1016_sigma_velocity": s_cat}
