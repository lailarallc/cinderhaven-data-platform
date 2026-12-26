"""The peak, the hold and the owners' note with the cash ledger on built stock (owner, 2026-12-26): one set of worlds, one reading.

    gh workflow run by-hand.yml --ref <branch> -f jobs="docs/sizing/ledger_on_stock.py SET READING; ..."

SET names a file in docs/sizing/shelf: the PROBE lines of a 30-world run of tests/probes/shelf_by_month.py, as GitHub printed them, the run's
number in the name. READING is planned, average or monthly (generation/ledger_on_stock.py). `planned` refuses unless it gives the vendored note
back. No world, no database; nothing vendored is changed."""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "generation"))
MONTHS = [f"{y}-{m:02d}" for y in (2023, 2024, 2025) for m in range(1, 13)]


def built(lines: str) -> dict:
    """36 month means of finished goods and 3 years' cost of what sold, both at loaded cost, $M, over seeds 0 to 29, each there once."""
    found = [(int(m[1]), json.loads(m[2])["shelf_by_month"]) for m in re.finditer(r"^PROBE (\d+) (\{.*\})$", lines, re.M)]
    if sorted(s for s, _ in found) != list(range(30)):
        raise RuntimeError(f"seeds {sorted(s for s, _ in found)}")

    def mean(month, what):
        return sum(w.get(f"{month} {made} {what} $", 0.0) for _, w in found for made in ("in", "co")) / 30 / 1e6
    loaded, lots = (sum(mean(m, what) for m in MONTHS) for what in ("sold loaded", "sold"))
    print("expected near 1.24: what sold, loaded over the lots' alone", round(loaded / lots, 4))
    return {"held": [round(mean(m, "held"), 6) for m in MONTHS],
            "sold": [round(sum(mean(m, "sold loaded") for m in MONTHS[12 * t:12 * t + 12]), 6) for t in range(3)]}


def main() -> None:
    import pc_guard
    pc_guard.require("a sizing")
    import ledger_on_stock as los
    import realism_bundle
    name, how = sys.argv[1:3]
    bundle = realism_bundle.load()
    F, G = bundle._m["group10_floors"], bundle._m["group9_ledger"]
    F._SOLVED["acct"] = bundle.solved_factor()
    stock = built((ROOT / f"docs/sizing/shelf/{name}.txt").read_text(encoding="utf-8"))
    print(f"== {name}, {how}")
    print("the ledger's cost of goods $M", [round(c, 3) for c in G.pnl()["cogs"]])
    months = los.ledger_dollars(stock, G.pnl()["cogs"])
    print("main expected near 1.84 / 2.34 / 2.63: the built stock in the ledger's dollars $M",
          [round(sum(months[12 * t:12 * t + 12]) / 12, 3) for t in range(3)])
    with los.put(G, F, stock, how):
        found = los.figures(G, F)
    if how == "planned":
        size = bundle.printed("group10_floors", "A10.19", "A10.19's size and band, group 10's doc")[0]
        assert found["A9.14's November peak need, as signed is worked out $M"] == [3.694, 6.962, 10.368]
        assert abs(found["note $M"] - size) < 1e-9, (found["note $M"], size)
    print(json.dumps(stock | {"world_reads": how}))
    print(json.dumps(found, indent=1))


if __name__ == "__main__":
    main()
