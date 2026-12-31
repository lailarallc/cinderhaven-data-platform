"""No page prints store sales at everyday shelf prices beside what shoppers paid without both names.

    python tests/scan_revenue_names.py [root]      exits 1 and names each page

A1.04 is units at the everyday shelf. What shoppers paid, with promotions, is a quantity of its own (owner, 2026-12-23, spec
DECISIONS#u10-a104-name; owner queue 20261223-2023). Once promotions sell the two part by several percent, and a reader who
sees both takes one for a mistake in the other. Reads files only: A1.04's figures come from the vendored bundle, the paid
figures from the canon this repo publishes. A page that prints one alone passes. While the two are equal, no page can fail.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
EVERYDAY, PAID = "store sales at everyday shelf prices", "store sales at the prices paid"
CANON = "reference/canonical_values.yml"
PAGES = ("*.md", "reference/*.md", "docs/**/*.md", "docs/**/*.html", "output/**/*.html", "output/**/*.md")
#: records of decisions and of work, not pages a reader is handed
RECORDS = ("DECISIONS.md", "FAILURES.md", "HANDOFF.md", "PLAN.md", "docs/plans/", "docs/sizing/", "docs/brainstorms/", "docs/solutions/")


def forms(dollars: float) -> set[str]:
    """How a page prints an amount: whole dollars, or millions to two places or one."""
    return {f"{dollars:,.0f}", *(f"{dollars / 1e6:.{n}f}{unit}" for n in (1, 2) for unit in ("M", " million", "m"))}


def prints(text: str, amounts) -> bool:
    return any(re.search(rf"(?<![\d.,]){re.escape(f)}(?![\d])", text) for a in amounts for f in forms(a))


def problem(text: str, everyday: list[float], paid: list[float]) -> str | None:
    """What a page lacks, if it prints both quantities. An amount both of them have says nothing about which it is."""
    same = set().union(*map(forms, everyday)) & set().union(*map(forms, paid))
    alone = lambda mine: [a for a in mine if not forms(a) & same]  # noqa: E731
    flat = " ".join(re.sub(r"<[^>]+>|[*_`]", " ", text).split()).lower()
    named = {EVERYDAY: EVERYDAY in flat, PAID: PAID in flat}
    shown = {EVERYDAY: named[EVERYDAY] or prints(text, alone(everyday)), PAID: named[PAID] or prints(text, alone(paid))}
    if all(shown.values()) and not all(named.values()):
        return "prints both and does not name " + " or ".join(f'"{n}"' for n, there in named.items() if not there)
    return None


def everyday_dollars() -> list[float]:
    sys.path.append(str(ROOT / "generation"))
    import realism_bundle
    return [float(y["revenue"]) * 1e6 for y in realism_bundle.load().constant("group10_floors", "scan_revenue")()]


def paid_dollars(root: Path) -> list[float]:
    canon = yaml.safe_load((root / CANON).read_text(encoding="utf-8"))
    found = [float(v) for v in canon["revenue"]["retail_scan"].values() if isinstance(v, (int, float))]
    if not found:
        raise SystemExit(f"{CANON} publishes no revenue.retail_scan: the check would read nothing")
    return found


def pages(root: Path) -> list[Path]:
    out = {p for pattern in PAGES for p in root.glob(pattern)}
    return sorted(p for p in out if not p.relative_to(root).as_posix().startswith(RECORDS))


def problems(root: Path, everyday: list[float], paid: list[float]) -> list[str]:
    found = pages(root)
    if not found:
        raise SystemExit(f"{root}: no page to read")
    return [f"{p.relative_to(root).as_posix()}: {bad}" for p in found
            if (bad := problem(p.read_text(encoding="utf-8", errors="replace"), everyday, paid))]


def main(argv: list[str]) -> int:
    root = Path(argv[0]) if argv else ROOT
    bad = problems(root, everyday_dollars(), paid_dollars(root))
    print("\n".join(bad) or "CLEAN -- no page prints the two store-sales figures without both names")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.path.append(str(Path(__file__).resolve().parents[1] / "generation"))
    import pc_guard
    pc_guard.require("a check of the published pages")
    sys.exit(main(sys.argv[1:]))
