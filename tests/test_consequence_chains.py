"""What a missed target does in the data (A10.02, A10.03, A10.07; ruling 20261225-2130). No database."""
from __future__ import annotations

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "generation"))
import realism_bundle  # noqa: E402


class Heard(random.Random):
    """A trial's stream that counts the breaches chain_schedule draws on it: it picks a breach's quarter once, and only then."""
    picked = 0

    def randrange(self, *args):
        self.picked += 1
        return super().randrange(*args)


def breaches_drawn(bundle, trial: int) -> tuple[int, dict]:
    """(the breaches the trial drew in any year, the delists of them that land inside the window)."""
    rng = Heard()
    rng.setstate(bundle.constant("group10_floors", "trial_rng")(trial, "chain").getstate())
    delists = bundle.constant("group11_compliance", "chain_schedule")(rng)
    return rng.picked, delists


def test_the_pinned_trial_drew_no_walmart_breach_in_any_year():
    """Its replay records exits alone, so a breach whose delist falls after 2025-12-31 would not show there."""
    b = realism_bundle.load()
    assert breaches_drawn(b, b.manifest["pinned_trial"]["index"]) == (0, {})


def test_the_count_sees_a_breach_whose_delist_falls_after_the_window():
    """Some other trial draws one: a count that is always 0 would prove nothing."""
    b = realism_bundle.load()
    assert any(n and not out for n, out in (breaches_drawn(b, t) for t in range(1, 500)))
