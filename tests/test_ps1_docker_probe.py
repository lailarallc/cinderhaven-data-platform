"""The owner scripts' Docker probe on Windows PowerShell 5.1, the shell the owner runs them in.

Production, 2026-11-17: with Docker down, move_writer_tables.ps1 ended at `docker info *> $null` with a
NativeCommandError. Under $ErrorActionPreference = 'Stop', 5.1 turns a native command's stderr into a
terminating error, so the start-Docker branch never ran. Each script's own Test-DockerUp line is run here
under 'Stop' against a fake docker that is down (writes stderr, exits 1) or up (exits 0).
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ("move_writer_tables.ps1", "rotate_and_place.ps1", "create_writer_logins.ps1")
POWERSHELL = shutil.which("powershell.exe")

# Windows-only, selected by marker rather than skipped: a skip fails the run (tests/skip_is_failure.py).
# Linux CI deselects it (-m "not db and not windows"); CI's windows-ps1 job runs it.
pytestmark = pytest.mark.windows


@pytest.fixture(autouse=True)
def _powershell_present():
    if POWERSHELL is None:
        pytest.fail("Windows PowerShell 5.1 (powershell.exe) not found; deselect with -m 'not windows'",
                    pytrace=False)


def _probe_line(script: str) -> str:
    text = (ROOT / "scripts" / script).read_text(encoding="utf-8-sig")
    found = re.findall(r"^function Test-DockerUp \{.*\}$", text, re.MULTILINE)
    assert len(found) == 1, script
    assert "if (-not (Test-DockerUp)) {" in text, script
    bare = [ln for ln in text.splitlines() if re.match(r"\s*docker\s", ln)]
    assert not bare, f"{script}: a bare docker call reaches PowerShell's stderr handling: {bare}"
    return found[0]


@pytest.mark.parametrize("script", SCRIPTS)
@pytest.mark.parametrize("up", [False, True])
def test_the_probe_reports_docker_down_or_up_without_ending_the_script(tmp_path, script, up):
    fake = "@exit /b 0\r\n" if up else "@echo failed to connect to the docker API 1>&2\r\n@exit /b 1\r\n"
    (tmp_path / "docker.cmd").write_text(fake)
    (tmp_path / "probe.ps1").write_text(
        "$ErrorActionPreference = 'Stop'\n" + _probe_line(script) + "\n"
        "if (-not (Test-DockerUp)) { Write-Output 'START-BRANCH' } else { Write-Output 'DOCKER-UP' }\n")
    env = dict(os.environ, PATH=f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    r = subprocess.run([POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(tmp_path / "probe.ps1")],
                       capture_output=True, text=True, env=env, cwd=tmp_path, timeout=60)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.strip() == ("DOCKER-UP" if up else "START-BRANCH"), r.stdout + r.stderr
