"""scripts/fast_tier.py: a red exits 1 and is the last line, so neither an exit code nor a `tail` can lose it."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PASSES, FAILS = "def test_a():\n    assert True\n", "def test_b():\n    assert False\n"
NOT_FAST = "import pytest\n\n@pytest.mark.db\ndef test_c():\n    assert True\n"


@pytest.mark.parametrize("files, code, word", [
    ([PASSES], 0, "GREEN"),
    ([*[PASSES] * 8, FAILS], 1, "RED"),                       # the red shares its part with a pass
    ([PASSES, NOT_FAST], 1, "RED"),                        # a part that ran nothing
])
def test_the_result_is_the_exit_code_and_the_last_line(tmp_path, files, code, word):
    paths = []
    for i, body in enumerate(files):
        paths.append(tmp_path / f"test_made_up_{i}.py")
        paths[-1].write_text(body, encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "fast_tier.py"), *map(str, paths)],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == code, r.stdout + r.stderr
    assert r.stdout.splitlines()[-1].startswith(f"FAST TIER: {word}")
    assert ("FAILED" in r.stdout) == (FAILS in files)
