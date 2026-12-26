"""The peak, the hold and the owners' note with the cash ledger on built stock (owner, 2026-12-26): one reading, one set of month means.

    gh workflow run by-hand.yml --ref <branch> -f jobs="docs/sizing/ledger_on_stock.py SET READING; ..."

SET names a set in docs/sizing/built_stock_sets.json: 36 month means of finished goods and 3 years' cost of what sold, with the run they are from; READING is planned, average or monthly (generation/ledger_on_stock.py).
`planned` refuses unless it gives the vendored note back. No world, no database; nothing vendored is changed."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "generation"))


def main() -> None:
    import pc_guard
    pc_guard.require("a sizing")
    import ledger_on_stock as los
    import realism_bundle
    name, how = sys.argv[1:3]
    bundle = realism_bundle.load()
    F, G = bundle._m["group10_floors"], bundle._m["group9_ledger"]
    F._SOLVED["acct"] = bundle.solved_factor()
    built = json.loads((ROOT / "docs/sizing/built_stock_sets.json").read_text(encoding="utf-8"))[name]
    with los.put(G, F, built, how):
        found = los.figures(G, F)
    if how == "planned":
        size = bundle.printed("group10_floors", "A10.19", "A10.19's size and band, group 10's doc")[0]
        assert abs(found["note $M"] - size) < 1e-9, (found["note $M"], size)
    print(f"== {name}, {how}")
    print(json.dumps(found, indent=1))


if __name__ == "__main__":
    main()
