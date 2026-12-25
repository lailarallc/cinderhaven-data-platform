"""Which acceptance tests' failure text may leave a seed run, and that text cut short.

The seed run's files are public. A test's assertion message is kept only when nothing it reaches could have read truth:
- its file is under tests/acceptance/ and is not one of TRUTH_READING;
- neither it, nor a helper, constant or fixture of its file that it uses, names truth in code or imports a module of
  tests/ that does, however far down. An import at the top of a file counts against every test in it.
While an error or a disaster is switched on, no message leaves at all (PLANTS). What cannot be read or found is not public. Only an AssertionError's own text is kept: a driver's error can quote a row.
"""
from __future__ import annotations

import ast
import re
from functools import lru_cache
from pathlib import Path

import answer_key

#: The suites that read `truth` by design, named by file, never by pattern: the R7 ledger suite (plan U7), and the
#: survivability check with its wrapper, which read the truth schema's consequence chains (platform DECISIONS 2026-11-30).
TRUTH_READING = ("test_r7_ledger.py", "r7_ledger_check.py", "survivability_check.py", "test_survivability.py")
#: `defect_profile`: the seeders' own answer key, which truth's defect ledger holds (tests/test_import_ban.py).
#: The functions that draw it are found by name beside their module's (tests/answer_key.py `reads`).
SECRET = re.compile(r"truth|defect_profile", re.I)
LONGEST = 600

#: The switches that plant an error or a disaster. With one on, a failing test's message can hold the answer key's (ruling 20261225-1230): which test
#: failed is all that leaves the runner.
PLANTS = {"seed_case_pack": ("CASE_PACK_ON",), "seed_price_inversion": ("INVERSION_ON",), "seed_lot_errors": ("LOT_ERRORS_ON",), "seed_over_ship": ("ON",),
          "seed_error_injection": ("LEDGER_ON",), "seed_assessment": ("UNDERBILL_ON", "OVERAGE_FEE_ON", "SHORT_DATED_ON"), "seed_over_settlement": ("OVERSETTLE_ON",),
          "seed_promo_calendar": ("MARKS_ON",), "seed_trade_claims": ("CLAIMS_ON",)}


def planted_on(root: Path = Path(__file__).resolve().parent.parent) -> list[str]:
    """The switches of PLANTS that are on in the code as it stands, committed so or turned on in a runner's copy. One that is not found is a fault."""
    on = []
    for module, flags in PLANTS.items():
        text = (root / "generation" / f"{module}.py").read_text(encoding="utf-8")
        for flag in flags:
            found = re.findall(rf"(?m)^{flag} = (True|False)\b", text)
            if len(found) != 1:
                raise RuntimeError(f"{module}.{flag} is not one plain True or False")
            on += [f"{module}.{flag}"] * (found[0] == "True")
    return on


def _docstrings(tree) -> set[int]:
    return {id(n.body[0].value) for n in ast.walk(tree)
            if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body
            and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}


def _words(node, docs: set[int]) -> set[str]:
    """Every name and string in `node`'s code, docstrings left out."""
    out = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
            out.add(n.value)
        for field in ("id", "attr", "arg", "name", "module"):
            if isinstance(getattr(n, field, None), str):
                out.add(getattr(n, field))
    return out


def _imports(node) -> set[str]:
    """Every module `node` imports, or could by a name it holds as a string (importlib, a child process)."""
    out = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value.removesuffix(".py").isidentifier():
            out.add(n.value.removesuffix(".py"))
        elif isinstance(n, ast.Import):
            out |= {part for a in n.names for part in a.name.split(".")}
        elif isinstance(n, ast.ImportFrom):
            out |= {*(n.module or "").split("."), *(a.name for a in n.names)}
    return out


@lru_cache(maxsize=None)
def _module_reads_truth(root: Path, module: str, above: tuple[str, ...] = ()) -> bool:
    if SECRET.search(module):
        return True
    path = next((p for p in (root / "tests" / f"{module}.py", root / "tests" / "acceptance" / f"{module}.py") if p.exists()), None)
    if path is None or module in above:
        return False
    if path.name in TRUTH_READING:
        return True
    tree = ast.parse(path.read_text(encoding="utf-8"))
    words = _words(tree, _docstrings(tree))
    return (any(SECRET.search(w) for w in words) or bool(answer_key.reads(words))
            or any(_module_reads_truth(root, m, (*above, module)) for m in sorted(_imports(tree))))


@lru_cache(maxsize=None)
def _truth_side_names(path: Path, root: Path) -> frozenset | None:
    """The file's top-level names that can reach truth, or None when the whole file can."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docs, uses, bad = _docstrings(tree), {}, set()
    drawn = answer_key.reads(_words(tree, docs))
    for node in tree.body:
        if id(getattr(node, "value", None)) in docs:
            continue
        words = _words(node, docs)
        reads = any(SECRET.search(w) for w in words) or bool(words & drawn) or any(_module_reads_truth(root, m) for m in _imports(node))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names = {node.name}
            if "autouse" in words:
                names.add("*")
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names = {n.id for t in targets for n in ast.walk(t) if isinstance(n, ast.Name)}
        else:
            names = {"*"}
        for n in names:
            uses.setdefault(n, set()).update(words)
            if reads:
                bad.add(n)
    while more := {n for n, w in uses.items() if n not in bad and w & bad}:
        bad |= more
    return None if "*" in bad else frozenset(bad)


def is_public(test: str, root: Path) -> bool:
    """`test`: a pytest id, its file relative to `root`."""
    file, _, name = test.partition("::")
    path, suites = (Path(root) / file).resolve(), (Path(root) / "tests" / "acceptance").resolve()
    if not name or path.parent != suites or path.name in TRUTH_READING or not path.exists():
        return False
    bad = _truth_side_names(path, Path(root))
    return bad is not None and re.split(r"::|\[", name)[0] not in bad


def message(test: str, root: Path, text: str) -> str | None:
    """What of a failed test's assertion text may leave: None unless the test is public and the text names no truth, and None for every test while a
    switch of PLANTS is on in `root`'s code. Every route out takes its text from here: the seed runs' files and the by-hand jobs' log."""
    if (Path(root) / "generation").is_dir() and planted_on(Path(root)):
        return None
    return short(text) if is_public(test, root) and not SECRET.search(text) else None


def short(message: str) -> str:
    """One line, LONGEST characters at most."""
    line = " ".join(message.split())
    return line if len(line) <= LONGEST else line[:LONGEST - 3] + "..."
