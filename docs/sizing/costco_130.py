"""What moves with Costco at 130 clubs instead of A7.04's 60 (owner, 2026-12-26: "Costco: 130 clubs"), before the spec changes.

    gh workflow run by-hand.yml --ref u10-costco-130 -f jobs="docs/sizing/costco_130.py registry; docs/sizing/costco_130.py shelf"

registry  every figure the four generators give, the account factor solved afresh, against vendor/realism/outputs.json
shelf     tests/shelf_expectation.py's 200 worlds, which A7.32, A1.04 and A11.21 are printed from; the fixture is left in tests/fixtures

Worked out in a copy of the repository; nothing in vendor/ is edited here."""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "generation"))
OLD, NEW = b'"Costco": [0, 0, 60]', b'"Costco": [0, 0, 130]'
SOLVE = """
import json, sys
sys.path[:0] = ['generation', 'vendor/realism']
import realism_bundle as rb
gate = rb.gate_module(rb.VENDOR)
import group8_dtc as D, group9_ledger as G, group10_floors as F, group11_compliance as L
ten = F.outputs()
eleven = L.outputs(ten['printed']['A11.27'][gate.FACTOR])
json.dump(dict(group8_dtc=D.outputs(), group9_ledger=G.outputs(), group10_floors=ten, group11_compliance=eleven), open('new.json', 'w'), default=gate._encode)
"""


def copy(into: Path) -> Path:
    import realism_bundle as rb
    there = into / "repo"
    shutil.copytree(ROOT, there, ignore=shutil.ignore_patterns(".git", "output", "__pycache__"))
    vendor = there / "vendor" / "realism"
    path = vendor / "group10_floors.py"
    text = path.read_bytes()
    assert text.count(OLD) == 2, text.count(OLD)
    path.write_bytes(text.replace(OLD, NEW))
    m = json.loads((vendor / "MANIFEST.json").read_text(encoding="utf-8"))
    m["files"]["group10_floors.py"] = rb.sha256(path)
    m["memo_sha256"] = rb.memo_key(vendor, rb.gate_module(vendor))
    (vendor / "MANIFEST.json").write_text(json.dumps(m), encoding="utf-8")
    return there


def leaves(x, at=()):
    if isinstance(x, dict):
        for k, v in x.items():
            yield from leaves(v, (*at, str(k)))
    elif isinstance(x, list):
        for i, v in enumerate(x):
            yield from leaves(v, (*at, str(i)))
    else:
        yield at, x


def main() -> None:
    import pc_guard
    pc_guard.require("a sizing")
    with tempfile.TemporaryDirectory() as folder:
        there = copy(Path(folder))
        if sys.argv[1] == "shelf":
            subprocess.run([sys.executable, "tests/shelf_expectation.py"], cwd=there, check=True)
            old, new = (json.loads((r / "tests/fixtures/shelf_expectation.json").read_text(encoding="utf-8")) for r in (ROOT, there))
            shutil.copy(there / "tests/fixtures/shelf_expectation.json", ROOT / "tests/fixtures/shelf_expectation.json")
            for k in next(iter(old["worlds"].values())):
                a, b = ([w[k] for w in f["worlds"].values()] for f in (old, new))
                print(f"{k}: {sum(a) / len(a):.6f} -> {sum(b) / len(b):.6f}")
            subprocess.run([sys.executable, "-c", "import sys; sys.path[:0] = ['tests', 'generation']; import shelf_expectation as s; "
                            "print('account spread', s.account_spread())"], cwd=there, check=True)
            return
        subprocess.run([sys.executable, "-c", SOLVE], cwd=there, check=True)
        new = dict(leaves(json.loads((there / "new.json").read_text(encoding="utf-8"))))
    old = dict(leaves(json.loads((ROOT / "vendor/realism/outputs.json").read_text(encoding="utf-8"))["generators"]))
    print("figures", len(old), "->", len(new))
    moved = [k for k in old.keys() | new.keys() if old.get(k) != new.get(k)]
    by_row = {}
    for k in sorted(moved):
        by_row.setdefault(k[:4], []).append((k[4:], old.get(k), new.get(k)))
    for row, some in by_row.items():
        print(" > ".join(row) + f" ({len(some)}): " + "; ".join(f"{'.'.join(i)} {a} -> {b}" for i, a, b in some[:12]))


if __name__ == "__main__":
    main()
