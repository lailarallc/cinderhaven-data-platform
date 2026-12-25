"""The finished world's Subscribe & Save orders and dollars, read with disaster 1's link. PYTEST_DONT_REWRITE

With disaster 1 in it a world has fewer boxes than A8.02 is signed at: twelve subscribers leave early. The ledger's entry names each box never sent, and
put back they give A8.02's orders and the subscription year's dollars (owner, 2026-12-24; ruling 20261225-0230, condition 4). No limit is changed for it.
Apart from own_site.py, which reads no truth, so that its own checks' messages stay public."""
from __future__ import annotations

import re
from collections import defaultdict
from fractions import Fraction

from own_site import YEARS, whole

#: One row for each box disaster 1's ledger entry says was never sent, its day and its cents in the reason (seed_case_pack.BOX_NEVER_SENT)
UNSENT_SQL = "SELECT not_in_raw FROM truth.injection_consequences WHERE not_in_raw LIKE 'its subscriber had left%'"
UNSENT = re.compile(r"so this box was never sent: (\d{4})-(\d\d)-\d\d, (\d+) cents")
BOXES_SQL = """SELECT extract(year FROM created_at)::int, extract(month FROM created_at)::int, subtotal FROM raw.shopify_orders
    WHERE subscription_id IS NOT NULL"""


def read_linked(query) -> tuple[list, list]:
    """(the world's boxes, the ones the ledger says were never sent), each [(year, month, cents)]."""
    return ([(y, m, whole(v)) for y, m, v in query(BOXES_SQL)],
            [tuple(map(int, UNSENT.search(text).groups())) for text, in query(UNSENT_SQL)])


def linked_problems(sent: list, unsent: list, bundle, dollars: dict) -> list[str]:
    """Which of A8.02's subscription orders by month and by year, and of the subscription year's `dollars` (registry's), the two together are not.
    It says which check failed, and never by how much: the difference is the answer key's."""
    boxes, bad = [*sent, *unsent], set()
    n, by_month, got = defaultdict(int), defaultdict(int), defaultdict(int)
    for y, m, v in boxes:
        n[y] += 1
        by_month[f"{y}-{m:02d}"] += 1
        got[y] += v
    want = {ym: x for ym, x in bundle.series("monthly_orders")["subscription"].items() if int(ym[:4]) in YEARS}
    if dict(n) != {y: round(bundle.constant("group8_dtc", "orders")(t)["subscription"]) for t, y in enumerate(YEARS)}:
        bad.add("the subscription orders of a year")
    if set(by_month) != set(want) or any(abs(by_month[ym] - x) >= 1 for ym, x in want.items()):
        bad.add("the subscription orders of a month")
    if any(abs(got[y] - dollars[y, "subscription"]) > Fraction(1, 2) for y in YEARS):
        bad.add("the subscription dollars of a year")
    return sorted(bad)
