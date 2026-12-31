"""scripts/fast_tier.py: a red exits 1 and is the last line, so neither an exit code nor a `tail` can lose it."""
from __future__ import annotations

import os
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
    own = tmp_path / "temp"                       # the machine's shared one can lose a file while the run inside reads it
    own.mkdir()
    # pytest lists every folder above a test file, the shared one among them, unless it is told where to stop
    env = os.environ | dict.fromkeys(("TEMP", "TMP", "TMPDIR"), str(own)) | {"PYTEST_ADDOPTS": f'--confcutdir="{tmp_path.as_posix()}"'}
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "fast_tier.py"), *map(str, paths)],
                       capture_output=True, text=True, encoding="utf-8", env=env)
    assert r.returncode == code, r.stdout + r.stderr
    assert r.stdout.splitlines()[-1].startswith(f"FAST TIER: {word}")
    assert ("FAILED" in r.stdout) == (FAILS in files)
    assert list(own.glob("fast-tier-*")), "the run inside did not use its own temp folder"


def _repeated(paths) -> list[str]:
    names = [p.name for p in paths]
    return sorted({n for n in names if names.count(n) > 1})


def test_no_two_test_files_share_a_name():
    """pytest cannot collect both in one run. The fast tier runs its files in parts, so it can miss it; the acceptance run stops."""
    assert _repeated([Path("tests/test_a.py"), Path("tests/acceptance/test_a.py"), Path("tests/test_b.py")]) == ["test_a.py"]
    assert _repeated((ROOT / "tests").rglob("test_*.py")) == []
