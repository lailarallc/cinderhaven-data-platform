"""tests/stock_terms.py's figures beside the ledger's own (U10 slice 4). Nothing is written, nothing is judged."""


def measure(cur) -> dict:
    import realism_bundle
    import stock_terms
    return stock_terms.measure(cur) | {f"{k} ledger": v for k, v in stock_terms.centres(realism_bundle.load()).items()}
