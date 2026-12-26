"""Rule 11 on what is written: each random mechanism draws on its own stream, so one account's orders move no other account's draws.

`moved_rows` and `handed_on` know no seeder, so any unit's rows can be put through them (tests/test_keyed_draws.py is the wholesale
seeders').
"""
from __future__ import annotations

import ast
from collections import Counter
from pathlib import Path

#: a call to one of these is a mechanism of its own
MECHANISM = ("generate_", "seed_")


def moved_rows(before: dict, after: dict, moved: str) -> dict[str, tuple[int, int]]:
    """{mechanism: (rows only in before, rows only in after)} for the accounts that did not move, where the two worlds differ. Each world is
    {mechanism: [(account, *values)]}, its ids already replaced by what the row is of. A mechanism that wrote those accounts nothing
    proves nothing, so it is refused."""
    out = {}
    for name in sorted(before.keys() | after.keys()):
        was, now = (Counter(r for r in w.get(name, ()) if r[0] != moved) for w in (before, after))
        if not was:
            raise ValueError(f"{name}: no row of another account, so nothing is tested")
        if was != now:
            out[name] = (sum((was - now).values()), sum((now - was).values()))
    return out


def handed_on(path: Path) -> list[str]:
    """The generators made by init_rng in one function of a source file and passed to more than one mechanism there. It sees
    only calls named generate_* or seed_*: one generator used through helpers of other names, as seed_small_accounts does (roster,
    orders_per_account, draw_order), is not seen."""
    out = []
    for fn in (n for n in ast.walk(ast.parse(path.read_text(encoding="utf-8"))) if isinstance(n, ast.FunctionDef)):
        made = {t.id for n in ast.walk(fn) if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call)
                and getattr(n.value.func, "id", None) == "init_rng" for t in n.targets if isinstance(t, ast.Name)}
        for name in sorted(made):
            to = [getattr(c.func, "id", getattr(c.func, "attr", "")) for c in ast.walk(fn) if isinstance(c, ast.Call)
                  and any(isinstance(a, ast.Name) and a.id == name for a in [*c.args, *(k.value for k in c.keywords)])]
            to = [f for f in to if f.startswith(MECHANISM)]
            if len(to) > 1:
                out.append(f"{path.name} {fn.name}: {name} goes to {', '.join(sorted(to))}")
    return out
