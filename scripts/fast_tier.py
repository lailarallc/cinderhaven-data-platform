"""The fast tier, split over processes, with a result a pipe cannot hide.

    python scripts/fast_tier.py [test files]        no files: every test_*.py under tests/

`pytest | tail` exits 0 on a red. That let a red through on 2026-11-11 and 2026-12-22 (FAILURES), so this prints little
enough that nobody pipes it, exits 1 unless every part exits 0, and says RED or GREEN on its last line, which `tail` keeps.
A part that selected no test is red: a run that tested nothing is no pass. Each part has a temp folder of its own: pytest clears
old folders out of the one every session shares, and took one another part was about to read (2026-12-24, twice).
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FAST = "not db and not windows and not pages"  # ci.yml's fast tier
PARTS = 8


def main(argv: list[str]) -> int:
    files = argv or sorted(str(p.relative_to(ROOT)) for p in (ROOT / "tests").rglob("test_*.py"))
    parts = [files[i::PARTS] for i in range(PARTS) if files[i::PARTS]]
    logs = Path(tempfile.mkdtemp(prefix="fast-tier-"))
    started, running = time.time(), []
    for i, part in enumerate(parts):
        log = logs / f"part{i + 1}.txt"
        with log.open("w", encoding="utf-8") as f:
            running.append((log, subprocess.Popen(
                [sys.executable, "-m", "pytest", "-q", "-c", str(ROOT / "pytest.ini"), "-p", "no:cacheprovider",
                 "--basetemp", str(logs / f"tmp{i + 1}"), "-o", "tmp_path_retention_policy=failed", "-m", FAST, *part],
                cwd=ROOT, stdout=f, stderr=subprocess.STDOUT)))
    codes = []
    for log, p in running:
        codes.append(p.wait())
        lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
        print(f"part {len(codes)}: exit {codes[-1]}, {lines[-1] if lines else 'no output'}")
        for line in lines:
            if line.startswith(("FAILED", "ERROR")):
                print("  " + line[:300])
    red = sum(c != 0 for c in codes)
    print(f"logs: {logs}")
    print(f"FAST TIER: {'RED, do not commit' if red or not codes else 'GREEN'} "
          f"({len(files)} files, {red} of {len(codes)} parts failed, {time.time() - started:.0f} s)", flush=True)
    return 1 if red or not codes else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
