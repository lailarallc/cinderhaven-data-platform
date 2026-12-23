"""The owner's .ps1 scripts on Windows PowerShell 5.1, the shell the owner runs them in.

Each runs whole, with stand-ins for flyctl, gh, git and python and nothing else of this machine's on the PATH:
it must reach its Python script with no Docker installed (the backup is native pg_dump, owner, 2026-12-20) and
hand back that script's exit code. The test holds the proxy's port itself; no real flyctl can be found or started.
"""
from __future__ import annotations

import os
import re
import shutil
import socket
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ("move_writer_tables.ps1", "rotate_and_place.ps1", "create_writer_logins.ps1", "create_consumer_logins.ps1",
           "create_platform_logins.ps1", "check_consumer_credentials.ps1", "backup_production.ps1")
POWERSHELL = shutil.which("powershell.exe")

# Windows-only, selected by marker rather than skipped: a skip fails the run (tests/skip_is_failure.py).
# Linux CI deselects it (-m "not db and not windows"); CI's windows-ps1 job runs it.
pytestmark = pytest.mark.windows


@pytest.fixture(autouse=True)
def _powershell_present():
    if POWERSHELL is None:
        pytest.fail("Windows PowerShell 5.1 (powershell.exe) not found; deselect with -m 'not windows'",
                    pytrace=False)


@pytest.mark.parametrize("script", SCRIPTS)
def test_the_script_reaches_python_without_docker_and_returns_its_exit_code(tmp_path, script):
    (tmp_path / "scripts").mkdir()
    fakes = tmp_path / "bin"
    fakes.mkdir()
    for tool in ("flyctl", "gh", "git"):
        (fakes / f"{tool}.cmd").write_text("@exit /b 0\r\n")
    (fakes / "python.cmd").write_text("@echo RAN %1\r\n@exit /b 7\r\n")
    with socket.create_server(("127.0.0.1", 0)) as proxy:
        text, n = re.subn(r"(?m)^\$port = \d+", f"$port = {proxy.getsockname()[1]}",
                          (ROOT / "scripts" / script).read_text(encoding="utf-8-sig"))
        assert n == 1, script
        (tmp_path / "scripts" / script).write_text(text, encoding="utf-8")
        system = Path(os.environ["SystemRoot"]) / "System32"
        env = dict(os.environ, PATH=f"{fakes}{os.pathsep}{system}")
        r = subprocess.run([POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                            str(tmp_path / "scripts" / script)],
                           capture_output=True, text=True, env=env, cwd=tmp_path, timeout=60)
    assert f"RAN scripts\\{script.replace('.ps1', '.py')}" in r.stdout, r.stdout + r.stderr
    assert r.returncode == 7 and "Fly proxy closed." in r.stdout, r.stdout + r.stderr
