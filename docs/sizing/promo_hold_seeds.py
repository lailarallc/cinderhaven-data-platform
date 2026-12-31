"""U11 slice 9: the lift's hold line on many seeds, both lines, each seed kept as it finishes. The method is promo_cash.py's, unchanged.

    python docs/sizing/promo_hold_seeds.py PATH_TO_SPEC_REPO OUT_FOLDER 0          one seed
    python docs/sizing/promo_hold_seeds.py PATH_TO_SPEC_REPO OUT_FOLDER 2720-2749  a block, once, after its registration is on main
    python docs/sizing/promo_hold_seeds.py --compare OLD_FOLDER NEW_FOLDER         two kept runs of the same seeds, by seed: what a change moved

A seed already in OUT_FOLDER is not run again, so a stopped run goes on from where it was. A folder holds one commit's results. Prints the table,
earliest hold first, with the count. Registry rates only: no database, no built world. No line is a pass mark."""
import contextlib
import io
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

AT_ONCE = 4               # each seed is one worker, which waits while the one sizing process it starts does the work
SIGNED = "2024-11-28"     # the registry's own first hold
ROOT = Path(__file__).resolve().parents[2]


def one(seed: int) -> dict:
    """In a process of its own: promo_cash reads the spec's path off the command line."""
    import promo_cash as pc
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        pc.net_line(seed)
    out = {d: v for d, v in pc.goods(seed).items() if str(d) < SIGNED}
    return {"seed": seed, "net": re.search(r"first hold (\S+);", said.getvalue())[1], "net line": said.getvalue().strip(),
            "goods": pc.run(("goods", out))[1], "goods $": round(sum(out.values()))}


def seeds(words: list[str]) -> list[int]:
    out = []
    for w in words:
        first, _, last = w.partition("-")
        out += range(int(first), int(last or first) + 1)
    return out


def code() -> str:
    """The commit the run is on. It must hold every tracked file as it is, or a result could not say what made it."""
    git = lambda *a: subprocess.run(["git", "-C", str(ROOT), *a], capture_output=True, text=True, check=True).stdout.strip()  # noqa: E731
    if git("status", "--porcelain", "--untracked-files=no"):
        raise SystemExit("commit first: the run is on a named commit")
    return git("rev-parse", "HEAD")


def table(rows: list[dict]) -> str:
    lines = []
    for key, name in (("net", "net of what the orders bring in"), ("goods", "goods only, receipts left out")):
        days = sorted((r[key], r["seed"]) for r in rows)
        n = {w: sum(f(d) for d, _ in days) for w, f in (("earlier", lambda d: d < SIGNED), ("the same", lambda d: d == SIGNED), ("later", lambda d: d > SIGNED))}
        lines.append(f"{name}: {len(days)} seeds, " + ", ".join(f"{v} {w}" for w, v in n.items()) + f" (signed {SIGNED})")
        lines += [f"  {d}  seed {s}" for d, s in days]
    return "\n".join(lines)


def compare(old: dict, new: dict) -> str:
    """By seed, both lines: the first hold in one run and in the other, with the counts. `old`, `new`: {seed: a kept result}."""
    if set(old) != set(new):
        raise SystemExit(f"not the same seeds: {sorted(set(old) ^ set(new))}")
    out = [f"old {', '.join(sorted({r['commit'] for r in old.values()}))}; new {', '.join(sorted({r['commit'] for r in new.values()}))}"]
    for key, name in (("net", "net of what the orders bring in"), ("goods", "goods only, receipts left out")):
        pairs = sorted((old[s][key], new[s][key], s) for s in old)
        n = {"earlier": sum(b < a for a, b, _ in pairs), "the same": sum(a == b for a, b, _ in pairs), "later": sum(b > a for a, b, _ in pairs)}
        out.append(f"{name}: {len(pairs)} seeds, " + ", ".join(f"{v} {w}" for w, v in n.items()) + " than before")
        out += [f"  seed {s:<5} {a}  ->  {b}  {'the same' if a == b else 'earlier' if b < a else 'later'}" for a, b, s in pairs]
    return "\n".join(out)


def main(spec: str, folder: Path, wanted: list[int]) -> int:
    commit = code()
    folder.mkdir(parents=True, exist_ok=True)
    kept = {r["seed"]: r for r in (json.loads(p.read_text(encoding="utf-8")) for p in folder.glob("seed_*.json"))}
    if other := {r["commit"] for r in kept.values()} - {commit}:
        raise SystemExit(f"{folder} holds results of {', '.join(sorted(other))}, not {commit}")

    def work(seed: int) -> str:
        r = subprocess.run([sys.executable, __file__, spec, "--one", str(seed)], capture_output=True, text=True)
        if r.returncode:
            return f"seed {seed} FAILED: {r.stderr.strip().splitlines()[-1]}"
        got = {**json.loads(r.stdout.splitlines()[-1]), "commit": commit}
        part = folder / f"seed_{seed}.part"           # whole or not there: a stopped run leaves no half result
        part.write_text(json.dumps(got, indent=1), encoding="utf-8")
        part.replace(folder / f"seed_{seed}.json")
        kept[seed] = got
        return f"{got['net line']}; goods only, hold {got['goods']}, ${got['goods $']:,}"

    todo = [s for s in wanted if s not in kept]
    print(f"{len(wanted)} seeds, {len(wanted) - len(todo)} already kept, on {commit}", flush=True)
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for line in pool.map(work, todo):
            print(line, flush=True)
    print(table([kept[s] for s in wanted if s in kept]))
    return 0 if all(s in kept for s in wanted) else 1


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[2] / "generation"))
    import pc_guard
    pc_guard.require("a sizing")
    if sys.argv[2:3] == ["--one"]:
        print(json.dumps(one(int(sys.argv[3]))))
        sys.exit()
    if sys.argv[1:2] == ["--compare"] and len(sys.argv) == 4:
        print(compare(*({r["seed"]: r for r in (json.loads(p.read_text(encoding="utf-8")) for p in Path(f).glob("seed_*.json"))} for f in sys.argv[2:])))
        sys.exit()
    if len(sys.argv) < 4:
        raise SystemExit(__doc__)
    sys.exit(main(sys.argv[1], Path(sys.argv[2]), seeds(sys.argv[3:])))
