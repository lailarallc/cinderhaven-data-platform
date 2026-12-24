"""What sql/canonical_gather.sql reads, from its own text, and what it answers (plan U11, ruling 20261223-1300)."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import verify_canonical  # noqa: E402

TABLE = re.compile(r"\b(raw|costing|copack|voidfinder|public_\w+)\.(\w+)")
REF = re.compile(r"ref\(\s*'(\w+)'\s*\)")
SOURCE = re.compile(r"source\(\s*'(\w+)'\s*,\s*'(\w+)'\s*\)")


def statements() -> list[str]:
    return verify_canonical.gather_statements(verify_canonical.GATHER_SQL.read_text(encoding="utf-8"))


def tables(sql: str) -> set[str]:
    """Every table the text reads, and every table behind the dbt models it reads, however far back."""
    out, models, seen = set(), set(), set()
    for schema, name in TABLE.findall(sql):
        out.add(f"{schema}.{name}")
        if schema.startswith("public_"):
            models.add(name)
    while models:
        name = models.pop()
        seen.add(name)
        [path] = (ROOT / "cinderhaven" / "models").rglob(f"{name}.sql")
        text = path.read_text(encoding="utf-8")
        out |= {f"{s}.{t}" for s, t in SOURCE.findall(text)}
        models |= set(REF.findall(text)) - seen
    return out


def gathered(cur) -> list[str]:
    """The gather's lines, in the caller's transaction."""
    lines = []
    for statement in statements():
        cur.execute(statement)
        lines += [str(r[0]) for r in cur.fetchall()]
    return sorted(lines)
