"""What each Costco rotation reads by design on A10.05's sell-through line, before any built world is read (ruling 20261227-0600, F3).

    gh workflow run by-hand.yml --ref <branch> -f jobs="docs/sizing/club_sell_through.py"

Nothing late and nothing short: a club pack's sales follow A7.19's months, with and without A7.08's new-item ramp from April 1, and each PO of
seed_orders.schedule brings its depot's quarter of the sales of the days it serves. Read by tests/survivability_series.rotations. No world is built."""
import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "generation"), str(ROOT / "tests")]

import pc_guard  # noqa: E402

if __name__ == "__main__":
    pc_guard.require("a sizing")
    import realism_bundle
    import seed_orders
    import survivability_series as ss
    from seed_config import CLUB_SKUS
    from seed_scan_data import A708_RAMP_FLOOR, A708_RAMP_WEEKS
    from seed_season import week_index
    b, day = realism_bundle.load(), timedelta(days=1)
    pos = [po for v in seed_orders.schedule(None, "Costco", b).values() for po in v]
    weeks = [w for w in seed_orders.week_ends() if w >= ss.CLUB_OPENS]
    weeks.append(weeks[-1] + 7 * day)               # the days after the last scan week
    for ramped in (False, True):
        for p in CLUB_SKUS:
            pace = {w: week_index(p["sku"], w) * (min(1, A708_RAMP_FLOOR + (1 - A708_RAMP_FLOOR) * i / A708_RAMP_WEEKS) if ramped else 1)
                    for i, w in enumerate(weeks)}
            by_day = {w - i * day: n / 7 for w, n in pace.items() for i in range(7)}
            came = []
            for i, po in enumerate(pos):
                until = next((x.arrives for x in pos[i + 1:] if x.ship_to == po.ship_to), ss.WINDOW[1] + day)
                came.append((i, po.arrives, sum(n for d, n in by_day.items() if po.arrives <= d < until) / 4))
            got = ss.rotations(ss.by_depot(came, 4), [(w, pace[w]) for w in weeks[:-1]])
            print(f"{p['sku']}, {'season and ramp' if ramped else 'season alone'}: " + " / ".join(f"{v:.2f}%" for *_, v in got))
