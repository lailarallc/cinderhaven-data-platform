"""The canonical provenance check (plan U7, pre-registered for U12's relock step 4).

U12 writes a provenance block into `reference/canonical_values.yml`, keyed by figure, so no key a consumer reads
changes shape. Three things are checked over it:

1. every canonical figure names at least one anchor ID, and every named ID exists in the registry copy in
   `vendor/realism/` (the copy the seeders read at generation; the relock does not re-vendor it);
2. every figure carries a citability state, `marked` or `clear`;
3. a marked figure names exactly the rows that mark it, and a clear figure has none -- both as U5's
   `not_for_citation()` computes over the figure's anchor IDs. A figure derived only from pinned rows is clear.

The figures are `verify_canonical.documented()`'s: every numeric leaf outside its NOT_FIGURES. The block entry shape
pre-registered here is `{figure: {"anchors": [ids], "citability": "marked" | "clear", "marking_rows": [ids]}}`.
"""
from __future__ import annotations

BLOCK = "provenance"
STATES = ("marked", "clear")


def problems(figures, block: dict, index: dict, not_for_citation) -> list[str]:
    """Every way the block fails the three checks. `figures` is the documented keys; `index` the vendored registry
    by anchor_id; `not_for_citation(ids, index)` U5's function."""
    bad = [f"{k}: in the provenance block, not a canonical figure" for k in sorted(set(block) - set(figures))]
    for fig in sorted(figures):
        e = block.get(fig)
        if not isinstance(e, dict):
            bad.append(f"{fig}: no provenance -- a figure nobody can defend")
            continue
        ids = e.get("anchors") or []
        if not ids:
            bad.append(f"{fig}: names no anchor ID")
        bad += [f"{fig}: {i} is not in the vendored registry" for i in ids if i not in index]
        state = e.get("citability")
        if state not in STATES:
            bad.append(f"{fig}: citability {state!r}, not one of {STATES}")
            continue
        marked, rows = not_for_citation(ids, index)
        want = "marked" if marked else "clear"
        if state != want:
            bad.append(f"{fig}: recorded {state}, its anchors make it {want}")
        if sorted(e.get("marking_rows") or []) != rows:
            bad.append(f"{fig}: marking rows {sorted(e.get('marking_rows') or [])} are not {rows}")
    return bad
