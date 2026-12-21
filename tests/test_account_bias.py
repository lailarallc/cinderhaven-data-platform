"""ACCOUNT_BIAS is the committed measurement, inside the range the ruling set before it was taken (ruling 20261221-0030)."""
import json

import pytest

import account_bias
import scan_draws


def test_the_registered_bias_is_the_measured_one_and_inside_the_ruled_range():
    found = json.loads(account_bias.PATH.read_text(encoding="utf-8"))
    assert found["draws"] >= 2000 and found["factor"] == pytest.approx(account_bias.factor_sigma())
    assert scan_draws.ACCOUNT_BIAS == round(found["bias"], 4)
    assert -0.007 <= scan_draws.ACCOUNT_BIAS <= -0.002   # contract: not a registry value -- ruling 20261221-0030's range


def test_the_redraw_recovers_a_large_layouts_sigma():
    """On many cells the fit's square root has nothing to lose: the redraw reads the factor it was given."""
    import random
    cells = {f"b{j}": [[f"s{i}", 40] for i in range(30)] for j in range(12)}
    got = [account_bias.redraw(cells, 0.57, 0.9, 0.55, random.Random(i)) for i in range(8)]
    assert sum(got) / len(got) == pytest.approx(0.57, abs=0.01)
