"""tests/own_site_linked.py on made-up boxes: the ledger's put back give A8.02's, and each miss is found. No database."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "generation"))
import own_site as site  # noqa: E402
import own_site_linked as linked  # noqa: E402
import realism_bundle  # noqa: E402
import seed_own_site  # noqa: E402
from seed_config import ALL_SKUS, LAUNCH_SKUS  # noqa: E402


def _a_year_of_boxes(b):
    """[(year, month, cents)]: group 8's subscription orders by month, and dollars that add up to A8.01's."""
    dollars = site.registry(b, ALL_SKUS + LAUNCH_SKUS)["dollars"]
    series, out = b.series("monthly_orders")["subscription"], []
    for t, y in enumerate(site.YEARS):
        whole = seed_own_site.spread(round(b.constant("group8_dtc", "orders")(t)["subscription"]), [series[f"{y}-{m:02d}"] for m in range(1, 13)])
        n, total = sum(whole), round(dollars[y, "subscription"])
        each = iter([total // n + (i < total % n) for i in range(n)])
        out += [(y, m, next(each)) for m, count in enumerate(whole, 1) for _ in range(count)]
    return out, dollars


def test_boxes_never_sent_are_put_back_by_the_link_and_each_miss_is_found():
    import seed_case_pack as k
    b = realism_bundle.load()
    full, dollars = _a_year_of_boxes(b)
    gone = [next(x for x in full if x[:2] == (2024, m)) for m in (8, 9, 9, 12)]
    sent = list(full)
    for x in gone:
        sent.remove(x)
    count, month, money = ("the subscription orders of a year", "the subscription orders of a month", "the subscription dollars of a year")
    off = lambda sent_, gone_: linked.linked_problems(sent_, gone_, b, dollars)  # noqa: E731
    assert off(full, []) == [] == off(sent, gone)                          # the disaster off, and on
    assert off(sent, []) == sorted([money, count, month])                   # read without the link
    assert count in off(sent, gone[1:]) and money in off(sent, gone[1:])                    # the ledger misses one
    assert off(sent, [(y, m, v + 1) for y, m, v in gone]) == [money]                        # its sale is wrong
    assert month in off(sent, [(2024, 1, v) for _y, _m, v in gone])                         # its day is
    assert not any(ch.isdigit() for says in (count, month, money) for ch in says)
    texts = [(f"{k.BOX_NEVER_SENT}: 2024-09-05, 2712 cents",)]
    answers = {linked.BOXES_SQL: [(2024, 9, "28.40")], linked.UNSENT_SQL: texts}
    assert linked.read_linked(answers.get) == ([(2024, 9, 2840)], [(2024, 9, 2712)])
    assert k.BOX_NEVER_SENT.startswith(linked.UNSENT_SQL.split("LIKE '")[1].split("%")[0])
