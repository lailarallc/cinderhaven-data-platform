"""The 48 month-index gates' fixture (tests/season_expectation.py; ruling 20261221-0400, conditions 2, 4 and 6)."""
import season_expectation as e

FOUND = e.load()
GATE = e.GATE


def test_the_fixture_holds_its_worlds():
    assert len(FOUND["worlds"]) == e.WORLDS
    assert min(map(int, FOUND["worlds"])) == e.FIRST_SEED
    assert len(e.centres()) == 48


def test_january_carries_the_outage_tilt():
    """Ruling 20261221-1055, condition 8: January +0.3% to +0.9% over A7.19's in every category, or look again."""
    jan = {k: c for k, (c, se) in e.centres().items() if k.endswith(" Jan]")}
    assert len(jan) == 4 and all(1.003 <= c <= 1.009 for c in jan.values()), jan


def test_honest_worlds_pass_every_gate():
    """The standing confirmation rule (DECISIONS 2026-12-21): what was red once is the registered gate, green on its one
    confirmation run."""
    assert FOUND["plants"]["honest"] == sorted(FOUND["first_red"]) == list(e.REGISTERED)
    if not e.REGISTERED:
        assert "confirmation" not in FOUND            # the one confirmation block is spent only on a registered gate
        return
    confirmed = FOUND["confirmation"]
    assert [int(s) for s in confirmed["ratios"]] == list(e.CONFIRM)
    assert set(confirmed["gates"]) == set(e.REGISTERED)
    assert all(v["passed"] for v in confirmed["gates"].values()), confirmed["gates"]


def test_the_month_gates_widen_no_other_gate():
    """Ruling 0700, condition 5: k is 13 for a common gate, 21 for one apart, 69 for a month's. A5.12's nine are a family of
    their own (ruling 20261221-1500), as are the plant's nine, A1.01's three wholesale years, A4.14's one share A5.22's three and the scored fill's and the stock's six each (owner,
    2026-12-21), and leave all three as they were."""
    import seed_runs
    gates = [g for g in seed_runs._platform_gates() if g.centre is not None]
    k = lambda pick: {seed_runs.family_size(gates, g) for g in gates if pick(g)}  # noqa: E731
    assert sum(g.name.startswith(GATE) for g in gates) == 48 and all(g.alone == g.name.startswith(GATE) for g in gates)
    assert (k(lambda g: not g.apart and not g.family), k(lambda g: g.apart and not g.alone), k(lambda g: g.alone)) == ({13}, {21}, {69})
    families = {f: {seed_runs.family_size(gates, g) for g in gates if g.family == f} for f in {g.family for g in gates} - {""}}
    assert families == {"a512": {9}, "plant": {9}, "invoiced": {3}, "trade": {1}, "copack": {3}, "scored": {6}, "stock": {6}} and not any(g.apart or g.alone for g in gates if g.family)


def test_a_two_percent_lift_in_one_month_fails():
    assert f"{GATE}[sauces Mar]" in FOUND["plants"][e.PLANTS[0]]


def test_gifting_without_its_lift_fails():
    assert {f"{GATE}[gifting Nov]", f"{GATE}[gifting Dec]"} <= set(FOUND["plants"][e.PLANTS[1]])


def test_the_retired_december_fails():
    assert f"{GATE}[flat Dec]" in FOUND["plants"][e.PLANTS[2]]


def test_a_centre_without_the_outage_tilt_fails_january():
    assert {f"{GATE}[{c} Jan]" for c in ("sauces", "flat", "gifting", "condiments")} <= set(FOUND["plants"][e.PLANTS[3]])


def test_a_ten_percent_lift_fails_on_the_thinnest_layout():
    """Ruling 0400, condition 2: the width there sits in 4.5% to 6.5%, and a 10% February still fails."""
    thin = FOUND["thin"]
    assert 0.045 <= thin["width"] <= 0.065, thin["width"]
    assert any(p.startswith("gifting Feb") for p in thin["problems"]), thin["problems"]
