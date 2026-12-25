"""tests/scored_terms.py's figures beside their rows (U10 slice 4). Nothing is written, nothing is judged."""


def measure(cur) -> dict:
    import realism_bundle
    import scored_terms
    rows = scored_terms.centres(realism_bundle.load())
    return scored_terms.measure(cur) | {f"{k} row": v for k, v in rows.items()}
