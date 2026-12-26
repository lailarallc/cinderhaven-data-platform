"""Did each post-audit deduction keep its claim (ruling 20261227-0200)? Seed 0 built twice, at the last commit before the misprints and the over-shipped loads and at the
one with both, read as the role that cannot read truth. Words only; the rule was fixed before the run. A branch never merged.

The first commit is before the misprints as well, so what moved is not shown to be the loads' alone."""
from __future__ import annotations

from collections import Counter, defaultdict

BEFORE, AFTER = "73e6740", "4976335"
A = "(a) every post-audit deduction in both worlds has the same claim"
B = "(b) every claim with no match in the other world is of a deduction with no match there"
C = "(c) claims and post-audit deductions are one to one in both worlds"
D = "(d) the claims are the same with the claim's number and deduction_id left out (1 yes, 0 no)"
CHECKS = (A, B, C)


def read(cur) -> dict:
    cur.execute("SELECT deduction_id, order_id, deduction_date, amount FROM raw.retailer_deductions WHERE deduction_type = 'post_audit' ORDER BY deduction_id")
    deductions = cur.fetchall()
    cur.execute("SELECT deduction_id, auditor_name, audit_period_start, audit_period_end, claim_type, lookback_months FROM raw.retailer_post_audit_claims")
    return {"deductions": deductions, "claims": cur.fetchall()}


def keys(deductions) -> dict:
    """{deduction id: (order, day, its rank among the rows alike in those, the largest first)}: seed_deductions.deduction_keys', which the draws are made on."""
    alike = defaultdict(list)
    for i, order, day, dollars in deductions:
        alike[order, day].append((-dollars, i))
    return {i: (*what, rank) for what, twins in alike.items() for rank, (_, i) in enumerate(sorted(twins, key=lambda t: t[0]), 1)}


def figures(was: dict, now: dict) -> dict[str, int]:
    if not all(w["deductions"] and w["claims"] for w in (was, now)):
        raise ValueError("a table that is compared is empty")
    keyed = [keys(w["deductions"]) for w in (was, now)]
    one = all(Counter(c[0] for c in w["claims"]) == Counter(list(k)) for w, k in zip((was, now), keyed))
    # a claim on no post-audit deduction has no key: it is left under its own id, so it matches nothing and (c) says so
    claims = [{k.get(c[0], c[0]): c[1:] for c in w["claims"]} for w, k in zip((was, now), keyed)]
    held = [set(k.values()) for k in keyed]
    return {A: int(all(claims[0].get(k, 0) == claims[1].get(k, 1) for k in held[0] & held[1])),
            B: int(all(k not in held[1 - i] for i in (0, 1) for k in claims[i].keys() - claims[1 - i].keys())),
            C: int(one),
            D: int(Counter(c[1:] for c in was["claims"]) == Counter(c[1:] for c in now["claims"]))}
