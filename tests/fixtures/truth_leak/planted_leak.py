"""A planted truth-reading module, written to the truth-reading suites' pattern (plan U7). PYTEST_DONT_REWRITE

It fails twice on purpose: once on a comparison over a truth value, once on a truth read that raises with the row's
content in its message. tests/acceptance/test_truth_leak.py runs it with CI=true and pytest's default traceback and
asserts that neither failure prints the value. The pattern it proves:
- the module carries PYTEST_DONT_REWRITE, so a failed assert prints no operand;
- a truth read re-raises its failure by name, `from None`, so no chained exception carries the row;
- messages name ids, never a row's content.
"""

SENTINEL = "TRUTH-SENTINEL-4c1e9b"   # stands in for a truth row's content


def read_truth_row():
    """A truth read whose driver error quotes the row, as a constraint or cast error can."""
    try:
        raise ValueError(f"bad value in row: {SENTINEL}")
    except ValueError:
        raise RuntimeError("truth read failed on ledger row L1") from None


def test_a_failed_comparison_over_a_truth_value():
    value = SENTINEL
    assert value == "something else"


def test_a_failed_truth_read():
    read_truth_row()
