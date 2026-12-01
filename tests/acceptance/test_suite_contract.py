"""The suite contract (plan U7): the lints every acceptance suite is held to.

1. No count over an enumeration. An assertion compares `len(...)` with a typed
   number greater than zero: every count the package printed over a list was
   wrong, so suites assert "every X", never "N of X". `len(x) == 0` and
   `len(x) > 0` say empty / not empty and pass.
2. No registry-owned literal. A typed number that is an operand of a
   comparison -- where a suite holds a threshold -- and equals a figure the
   vendored registry publishes is a copy of a gate value; the suite reads it
   from `vendor/realism/` instead. Only comparison operands are read: the
   registry publishes some 1,600 figures, so fixture data and arithmetic
   collide with one by chance and say nothing. Integers below 10, years
   1900-2100 and powers of ten (tolerances, unit scales) are structure, not
   figures. A line carrying `# contract: not a registry value -- <why>` is
   exempt, and the reason is required.
3. No `truth` table outside the truth-reading suites. Only the modules named in
   TRUTH_READING may name a `truth.` relation; every other suite names none.
4. Hashes only in the competitor blocklist: every entry is a salted hash, so
   no plaintext brand sits in the repo. The file is pre-registered with the
   name-scan suite: once `test_name_scan.py` exists, so must the blocklist.

Each lint is proven on a planted fixture under tests/fixtures/suite_contract/.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import math
import re
from functools import lru_cache
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
VENDOR = ROOT / "vendor" / "realism"
FIX = ROOT / "tests" / "fixtures" / "suite_contract"

#: The suites that read `truth` by design, named by file, never by pattern: the R7 ledger suite (plan U7), and the
#: survivability check with its wrapper, which read the truth schema's consequence chains (platform DECISIONS 2026-11-30).
TRUTH_READING = ("test_r7_ledger.py", "r7_ledger_check.py", "survivability_check.py", "test_survivability.py")
#: The fields the registry fingerprints, read as the spec gate reads them (DECISIONS#fingerprint-every-figure-field).
FIGURE_FIELDS = ("value", "plausibility_anchor", "figure", "denominator", "measured")
EXEMPT = re.compile(r"#\s*contract:\s*not a registry value\s*--\s*\S")
TRUTH_REF = re.compile(r"\btruth\.[a-z_]\w*", re.I)
BLOCKLIST = HERE / "competitor_blocklist.json"
HASH = re.compile(r"^[0-9a-f]{64}$")


def suites() -> list[Path]:
    """Every module under tests/acceptance/, this one included, and the survivability check."""
    out = sorted(HERE.glob("*.py"))
    check = ROOT / "tests" / "survivability_check.py"
    return out + ([check] if check.exists() else [])


@lru_cache(maxsize=None)
def registry_figures() -> frozenset:
    """Every figure the vendored registry publishes, as floats, read with the vendored gate's own reader."""
    spec = importlib.util.spec_from_file_location("vendored_check_anchors", VENDOR / "check_anchors.py")
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)
    rows = yaml.safe_load((VENDOR / "anchors.yml").read_text(encoding="utf-8"))
    out = set()
    for r in rows:
        for field in FIGURE_FIELDS:
            for fig in gate.fingerprint_figures(r.get(field)):
                try:
                    out.add(float(fig.replace(",", "")))
                except ValueError:
                    pass
    return frozenset(out)


def _structural(v: float) -> bool:
    if v.is_integer() and (abs(v) < 10 or 1900 <= v <= 2100):
        return True
    return v != 0 and abs(math.log10(abs(v)) - round(math.log10(abs(v)))) < 1e-12


def _number(node):
    """The value of a typed number, signed, or None."""
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _number(node.operand)
        return None if v is None else (-v if isinstance(node.op, ast.USub) else v)
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return float(node.value)
    return None


def count_problems(path: Path) -> list[str]:
    """Lint 1: an assertion comparing len(...) with a typed number above zero."""
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    bad = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Compare):
            continue
        sides = [node.left] + list(node.comparators)
        has_len = any(isinstance(s, ast.Call) and isinstance(s.func, ast.Name) and s.func.id == "len" for s in sides)
        nums = [s.value for s in sides if isinstance(s, ast.Constant) and type(s.value) is int and s.value > 0]
        if has_len and nums:
            bad.append(f"{path.name}:{node.lineno}: len(...) compared with {nums[0]} -- assert over the "
                       f"enumeration, never a count of it")
    return bad


def literal_problems(path: Path, figures=None) -> list[str]:
    """Lint 2: a comparison operand equal to a registry figure, on a line without the exemption."""
    figures = registry_figures() if figures is None else figures
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    bad = []
    for node in ast.walk(ast.parse(text, filename=str(path))):
        if not isinstance(node, ast.Compare):
            continue
        for side in [node.left] + list(node.comparators):
            v = _number(side)
            if v is None or _structural(v) or v not in figures or EXEMPT.search(lines[side.lineno - 1]):
                continue
            bad.append(f"{path.name}:{side.lineno}: compares with {v:g}, a figure the registry publishes -- read "
                       f"it from vendor/realism/, or mark the line '# contract: not a registry value -- <why>'")
    return bad


def truth_problems(path: Path) -> list[str]:
    """Lint 3: a `truth.` relation named outside the truth-reading suites."""
    if path.name in TRUTH_READING:
        return []
    return [f"{path.name}:{i}: names {m.group(0)} -- only {', '.join(TRUTH_READING)} read truth"
            for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
            for m in TRUTH_REF.finditer(line)]


def blocklist_problems(blocklist: Path = BLOCKLIST, scan: Path = HERE / "test_name_scan.py") -> list[str]:
    """Lint 4: every blocklist entry is a hash; the blocklist exists once the name-scan suite does."""
    if not blocklist.exists():
        return [f"{scan.name} exists and {blocklist.name} does not"] if scan.exists() else []
    data = json.loads(blocklist.read_text(encoding="utf-8"))
    return [f"{blocklist.name}: entry {i} is not a salted hash" for i, e in enumerate(data.get("entries", []))
            if not (isinstance(e, dict) and HASH.match(str(e.get("hash", ""))) and set(e) <= {"hash", "test"})]


# ------------------------------------------------------------------ the lints, on every suite
@pytest.mark.parametrize("path", suites(), ids=lambda p: p.name)
def test_no_suite_counts_an_enumeration(path):
    assert not count_problems(path), "\n".join(count_problems(path))


@pytest.mark.parametrize("path", suites(), ids=lambda p: p.name)
def test_no_suite_types_a_registry_figure(path):
    bad = literal_problems(path)
    assert not bad, "\n".join(bad)


@pytest.mark.parametrize("path", suites(), ids=lambda p: p.name)
def test_no_suite_outside_the_truth_readers_names_truth(path):
    bad = truth_problems(path)
    assert not bad, "\n".join(bad)


def test_the_blocklist_holds_hashes_only():
    bad = blocklist_problems()
    assert not bad, "\n".join(bad)


def test_every_acceptance_module_carries_the_marker(request):
    """The directory mark (conftest) reaches every module here: this one is the witness."""
    assert request.node.get_closest_marker("acceptance") is not None


# ------------------------------------------------------------------ teeth: each lint fails its planted fixture
def test_a_planted_count_over_an_enumeration_fails():
    assert count_problems(FIX / "planted_count.py")


def test_a_planted_copy_of_a_gate_value_fails():
    planted = FIX / "planted_literal.py"
    # The plant is A1.01's window-end revenue; if the registry stops publishing it, the plant must move with it.
    assert 46.7 in registry_figures(), "the planted figure left the registry: replant"  # contract: not a registry value -- the plant's own witness
    assert literal_problems(planted)


def test_the_exemption_needs_a_reason():
    assert literal_problems(FIX / "planted_literal_bare_exemption.py")


def test_a_planted_truth_read_outside_the_ledger_suite_fails():
    assert truth_problems(FIX / "planted_truth_read.py")


def test_a_plaintext_blocklist_entry_fails(tmp_path):
    bl = tmp_path / "competitor_blocklist.json"
    bl.write_text(json.dumps({"salt": "x", "entries": [{"hash": "0" * 64}, {"name": "plain"}]}), encoding="utf-8")
    assert blocklist_problems(bl, tmp_path / "absent.py") == ["competitor_blocklist.json: entry 1 is not a salted hash"]


def test_the_name_scan_suite_without_its_blocklist_fails(tmp_path):
    scan = tmp_path / "test_name_scan.py"
    scan.write_text("", encoding="utf-8")
    assert blocklist_problems(tmp_path / "competitor_blocklist.json", scan)
