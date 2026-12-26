"""The plant's week walk with stockouts from a cause (owner, 2026-12-26: "Stockouts should come from a cause, not from holding back runs to
empty a shelf"). It is seed_costing.simulate's walk, one size at a time, with the cut before a stockout week taken out and two causes put in:
- the plant plans on what sells times `factor(week)`, its forecast, wherever simulate reads the real future (ruling 20261226-2200, R5);
- a run lands `late(order day)` weeks after it was due.
A size is out when the stock is gone. On each day online orders are served first, then wholesale by rank in whole cases (R10); what is not
served is lost. With neither cause the walk is simulate's own with no stockout week; tests/stockout_causes.py holds it to that in every world.
Nothing here is read by the generator."""
import math
from collections import defaultdict
from datetime import timedelta

WEEK = 7


def walk(c, sku, line, orders, weeks, least, factor, late, case, slug, opens, ends, lead, closed=()) -> dict:
    """`orders`: [(day, online?, rank, key, units)]. `factor`: None when the plant knows the true sales. `closed`: week indexes in which no run can be
    ordered. `opens`, `ends` and
    `lead` are the world's own: seed_config's catalogue dates move with the run seed, so a process of another seed must not read them.
    Returns {"held": [on hand by week], "short": [(week index, day, online?, key, units)], "runs": [(ordered, due, landed, units)],
    "off": {week index: units written off}, "start", "need", "plan"}."""
    policy = c.stock_policy()
    by_week = [[] for _ in weeks]
    for o in orders:
        by_week[max(0, (o[0] - weeks[0]).days + WEEK - 1) // WEEK].append(o)
    need = [sum(o[4] for o in v) for v in by_week]
    start = next(i for i, w in enumerate(weeks) if w >= opens)
    stop = next((i for i, w in enumerate(weeks) if ends and w >= ends), len(weeks))
    shelf_weeks = c.SHELF_LIFE_MONTHS[line] * 30 // WEEK
    plan = list(need) if factor is None else [n * factor(w) if n else 0 for w, n in zip(weeks, need)]
    average = sum(plan) / (stop - start)
    while len(plan) < len(weeks) + c.YEAR_WEEKS + 1:
        back = len(plan) - c.YEAR_WEEKS
        plan.append(0 if ends else plan[back] if back >= start else round(average))
    total = [0]
    for n in plan:
        total.append(total[-1] + n)

    def ahead(wi, days, safety=0.0):
        whole, part = divmod(days, WEEK)
        whole = wi + 1 + int(whole)
        units = total[whole] - total[wi + 1] + plan[whole] * part / WEEK
        left = max(1, min(c.YEAR_WEEKS, stop - wi - 1)) if ends else c.YEAR_WEEKS
        units += safety * (total[min(len(plan), wi + 1 + left)] - total[wi + 1]) / (WEEK * left)
        return math.ceil(min(units, total[-1] - total[wi + 1]) if ends else units)

    shelf, pipeline, runs, short, off, held = [], [], [], [], defaultdict(int), [0] * len(weeks)
    shelf_days = c.SHELF_LIFE_MONTHS[line] * 30
    last_week = lambda day: ((day - weeks[0]).days + shelf_days) // WEEK  # noqa: E731

    def dated_out(wi, to):
        out = sold_by = 0
        for units, final in [*((u, f) for u, f in shelf), *((u, k + shelf_weeks) for k, u in pipeline)]:
            if final >= to:
                break
            used = min(units, max(0, total[final + 1] - total[wi + 1] - sold_by))
            sold_by += used
            out += units - used
        return out

    launch = max(least, ahead(start - 1, WEEK * (lead + 1), policy.safety(weeks[start])))
    shelf.append([launch, last_week(opens)])
    runs.append((opens - timedelta(weeks=lead), opens, opens, launch))
    for wi in range(start, len(weeks)):
        w = weeks[wi]
        for k, u in [x for x in pipeline if x[0] == wi - 1]:
            shelf.append([u, last_week(weeks[k])])
        pipeline = [x for x in pipeline if x[0] != wi - 1]
        for day, online, _rank, key, units in sorted(by_week[wi], key=lambda o: (o[0], not o[1], o[2], o[3])):
            stock = sum(u for u, _ in shelf)
            serve = units if units <= stock else stock if online else stock // case * case
            if serve < units:
                short.append((wi, day, online, key, units - serve))
            while serve:
                n = min(serve, shelf[0][0])
                shelf[0][0] -= n
                serve -= n
                if not shelf[0][0]:
                    shelf.pop(0)
        for u, final in shelf:
            if final <= wi:
                off[wi] += u
        shelf[:] = [x for x in shelf if x[1] > wi]
        on_hand = held[wi] = sum(u for u, _ in shelf)
        incoming, due = sum(u for _, u in pipeline), w + timedelta(weeks=lead)
        point = ahead(wi, WEEK * (lead + 1), policy.safety(due))
        covered = wi + 1 + lead + math.ceil(policy.run_cover(due) / WEEK)
        fill = ahead(wi, WEEK * lead + policy.run_cover(due), policy.safety(due)) - on_hand - incoming + dated_out(wi, covered)
        going = dated_out(wi, wi + 1 + lead + 1)
        gap = total[wi + lead + 2] - total[wi + 1] - on_hand - incoming + going
        if wi < stop and wi not in closed and (on_hand + incoming - going < point or gap >= 0):
            size = math.ceil(max(fill, gap))
            if sku in slug and w.year == 2024 and w.month <= 6:
                size = int(size * 2.4)                # simulate's own over-production ahead of a launch that underperformed
            if size > 0:
                size, slip = max(size, least), late(w)
                pipeline.append((wi + lead + slip, size))
                pipeline.sort(key=lambda x: x[0])
                runs.append((w, due, due + timedelta(weeks=slip), size))
    return {"held": held, "short": short, "runs": runs, "off": dict(off), "start": start, "need": need, "plan": plan}
