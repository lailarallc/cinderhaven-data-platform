"""The first hold, the note and EBITDA with the deduction pool at the level the worlds build, in place of A4.01's (owner, 2026-12-25).

    python docs/sizing/built_pool_hold.py vendor/realism 77.4,79.9,79.9        by hand on GitHub, about three minutes

The second argument is the pool as built, % of A4.01's signed dollars by year, from a 30-world read. The ledger then charges that share of 4.5 / 5.25 / 6.0%
of gross, and everything it derives from the rate follows: the cash, the days to pay, what is won back. Beside it, every line at the signed rate.

It shows what the gap is worth. It is no proposal: A4.01 stands, and nothing is moved to reach it or to excuse it (owner: "with no tuning")."""
from __future__ import annotations

import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(Path(__file__).resolve().parent), str(ROOT / "generation"), str(ROOT / "tests")]
import keystroke_hold  # noqa: E402
import price_inversion_hold  # noqa: E402
import promo_cash  # noqa: E402
from lot_errors_hold import both  # noqa: E402

YEARS, WHOLE = 3, 100
AT = (("at A4.01's signed level", False), ("at the built level", True))


def levels(text: str) -> tuple[float, ...]:
    """The three years' shares of the signed pool, from "a,b,c" in %."""
    got = tuple(float(x) / WHOLE for x in text.split(","))
    if len(got) != YEARS or not all(0 < x <= 1 for x in got):
        raise SystemExit("the built level is three percentages of the signed pool, each over 0 and at most 100")
    return got


def jobs(disasters: dict) -> list[tuple]:
    earlier = tuple(c for _, c in price_inversion_hold.EARLIER)
    return [("the signed rows", (), {}), ("+ section 1a's costs", earlier, {}), ("+ both disasters", earlier, disasters)]


def at(share: tuple[float, ...] | None, job: tuple):
    """price_inversion_hold.case with A4.01 at `share` of itself. In a process of its own: it changes the ledger's inputs."""
    G, F = promo_cash.setup()
    if share:
        if G.OPDED != F.OPDED:
            raise RuntimeError("two copies of A4.01 disagree")
        G.OPDED = F.OPDED = [rate * x for rate, x in zip(G.OPDED, share, strict=True)]
        F._CACHE.clear()
    return [round(rate * WHOLE, 2) for rate in G.OPDED], price_inversion_hold.case(job)


def main() -> None:
    import seed_config
    if seed_config.RUN_SEED != 0:
        raise SystemExit("disaster 1's cost is run seed 0's item's: run it at seed 0")
    share = levels(sys.argv[2])
    keystroke_hold.basis(promo_cash.SPEC)
    import realism_bundle
    G, _F = promo_cash.setup()
    b = realism_bundle.load()
    disasters = both(price_inversion_hold.expected(b, G), keystroke_hold.expected(b, keystroke_hold.unsent(b))["cost"])
    print(f"spec commit {keystroke_hold.BASIS}; the pool as built, % of A4.01's dollars: {sys.argv[2]}")
    with ProcessPoolExecutor(4, max_tasks_per_child=1) as pool:
        runs = [(said, pool.submit(at, share if built else None, job)) for said, built in AT for job in jobs(disasters)]
        for n, (said, run) in enumerate(runs):
            rate, row = run.result()
            if n == 0 and not keystroke_hold.is_signed(row):
                raise SystemExit("the signed line does not come back: nothing after it is read")
            if n % len(jobs({})) == 0:
                print(f"\n{said}: {' / '.join(map(str, rate))}% of gross\n{'':30}{'first hold':14}{'note, $M':24}EBITDA, $M")
            print(f"{row[0]:30}{str(row[1]):14}{row[2]:24}{row[3]}", flush=True)


if __name__ == "__main__":
    import pc_guard
    pc_guard.require("a sizing")
    main()
