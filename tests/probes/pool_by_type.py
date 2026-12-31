"""The pool by A4.05's type and year, as the average over the ruled 30 worlds and nothing else: `ci_seeds.py pool`, on one
runner of the private spec repository (rulings 20261226-0015 and 20261226-0100).

The pool by type with disaster 1 in it, beside the pool with the disaster off, shows the disaster, and figures with it off are public for good. So no reading by
type runs in the public repository on a commit that has the disaster's switch (ci_seeds.BY_TYPE), and this one refuses to run with the disaster off. Whole thousands of dollars; no share, no world's own line, no average of the worlds that have
the disaster alone. It has no `measure`, so `probe` and `seed0` refuse it."""
from __future__ import annotations

WORLD, THOUSAND = "deduction_types", 1000
DISASTER_1 = "seed_case_pack.CASE_PACK_ON"


def refuse_off(on: list[str], there: bool) -> None:
    """`on`: the switches that are on. `there`: whether this commit has disaster 1's."""
    if there and DISASTER_1 not in on:
        raise ValueError("the pool by type with disaster 1 off: beside the reading with it on, that is the disaster")


def average(worlds: dict[int, dict]) -> dict[str, int]:
    """{year and type: $K}, with how many worlds it is over and how many of them have disaster 1."""
    found = {"worlds": len(worlds), "of them with disaster 1": sum(bool(w.get("disaster_1", {}).get("disaster 1")) for w in worlds.values())}
    mean = lambda f: round(sum(f(w[WORLD]) for w in worlds.values()) / len(worlds) / THOUSAND)  # noqa: E731
    first = next(iter(worlds.values()))[WORLD]
    for name in first:
        year = name.split()[0]
        pool = f"{year} pool, $"
        if name == pool:
            found[f"{year} pool, $K"] = mean(lambda w, at=pool: w[at])
        else:
            found[name.replace(", points", ", $K")] = mean(lambda w, at=name, whole=pool: w[at] * w[whole] / 100)
    return found
