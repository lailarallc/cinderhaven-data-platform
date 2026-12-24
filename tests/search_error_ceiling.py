"""A1.11's ceiling (plan U13; first run in U11): the largest error-growth multiplier the company survives.

`python tests/search_error_ceiling.py START STEP` regenerates the harness world at START and steps down until
`survivability_check.py` passes in window year 3, never below the character's own floor, then prints the value and
the metric that binds one step above it. Both are recorded on A1.11 in the spec registry, the row is re-signed, and
a re-vendor brings the value back; nothing here writes a figure.

The multiplier scales R7a's injected events, so before U11 lands them every trial would build the same world. The
command refuses until then.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Callable, NamedTuple, Optional

ROOT = Path(__file__).resolve().parents[1]
CONSTANT = "ERROR_RATE_GROWTH_VS_REVENUE"


class Ceiling(NamedTuple):
    value: float
    binding: Optional[str]      # what failed one step above; None when START itself passed, so the ceiling is higher


def search(trial: Callable[[float], tuple[bool, Optional[str]]], start: float, step: float, floor: float) -> Ceiling:
    """The first multiplier, stepping down from `start`, that `trial` passes. `trial(m)` is (passed, binding metric)."""
    if step <= 0 or start <= floor:
        raise ValueError(f"search down from above the floor {floor} by a step above 0, not from {start} by {step}")
    binding, k = None, 0
    while (m := round(start - k * step, 9)) > floor:
        passed, metric = trial(m)
        if passed:
            return Ceiling(m, binding)
        binding, k = metric, k + 1
    raise RuntimeError(f"no multiplier above the floor {floor} survives; {binding} binds at the lowest one tried")


def child_command(multiplier: float) -> list[str]:
    """seed_all.py with the block's constant replaced in that process only: no file holds a trial value."""
    code = (f"import runpy, sys; sys.path.insert(0, 'generation'); import seed_config; "
            f"seed_config.{CONSTANT} = {multiplier!r}; runpy.run_path('generation/seed_all.py', run_name='__main__')")
    return [sys.executable, "-c", code]


def reads_the_constant(generation: Path = ROOT / "generation") -> list[str]:
    """The seeders that read the multiplier: none until U11's R7a."""
    return sorted(p.name for p in generation.glob("seed_*.py")
                  if p.name != "seed_config.py" and CONSTANT in p.read_text(encoding="utf-8"))


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    if not reads_the_constant():
        print(f"no seeder reads {CONSTANT} yet (U11's R7a): every trial would build the same world. Not run.")
        return 1
    raise SystemExit("U11 wires `trial`: build with child_command(m), then survivability_check.run on that world")


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    pc_guard.require("a world build a step")
    sys.exit(main(sys.argv[1:]))
