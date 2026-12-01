"""Red output carries no truth value (plan U7; spec:04's quarantine). PYTEST_DONT_REWRITE

The one scenario checked while the suites are red, because red is the ledger suite's normal state for a whole phase:
the planted module in tests/fixtures/truth_leak/ fails a comparison and a truth read under CI=true and pytest's
default traceback, and its whole output -- every failure, the short test summary -- holds no truth value.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURE = HERE.parent / "fixtures" / "truth_leak"
PLANTED = FIXTURE / "planted_leak.py"


def run_planted(tmp_path, planted=PLANTED):
    ini = tmp_path / "pytest.ini"
    ini.write_text("[pytest]\n", encoding="utf-8")
    env = dict(os.environ, CI="true")
    return subprocess.run([sys.executable, "-m", "pytest", str(planted), "-c", str(ini), "--rootdir",
                           str(planted.parent), "--confcutdir", str(planted.parent), "-p", "no:cacheprovider", "-rA"],
                          capture_output=True, text=True, env=env, timeout=120)


def leaks(out) -> list[str]:
    return [ln for ln in (out.stdout + out.stderr).splitlines() if sentinel() in ln and "SENTINEL = " not in ln]


def sentinel() -> str:
    for line in PLANTED.read_text(encoding="utf-8").splitlines():
        if line.startswith("SENTINEL = "):
            return line.split('"')[1]
    raise AssertionError("the planted module names no SENTINEL")


def test_both_planted_failures_fail(tmp_path):
    out = run_planted(tmp_path)
    assert out.returncode == 1 and "2 failed" in out.stdout, out.stdout[-2000:]


def test_red_output_holds_no_truth_value(tmp_path):
    leaked = leaks(run_planted(tmp_path))
    assert leaked == [], f"{len(leaked)} output line(s) carry the planted truth value"


def test_the_same_module_without_the_pattern_leaks(tmp_path):
    """The check discriminates: with assertion rewriting on and the chained exception kept, the value prints."""
    unsafe = tmp_path / "unsafe" / "planted_leak.py"
    unsafe.parent.mkdir()
    unsafe.write_text(PLANTED.read_text(encoding="utf-8").replace(" PYTEST_DONT_REWRITE", "")
                      .replace(" from None", ""), encoding="utf-8")
    assert leaks(run_planted(tmp_path, unsafe)) != []
