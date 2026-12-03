"""The line-ending hook refuses a flip in either direction (owner, 2026-12-02)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_line_endings.py"
sys.path.insert(0, str(ROOT / "scripts"))
import check_line_endings as c  # noqa: E402

LF, CRLF = b"a\nb\n", b"a\r\nb\r\n"


@pytest.mark.parametrize("old,new,refused", [
    (LF, CRLF, True), (CRLF, LF, True),
    (LF, b"a\nb\nc\r\n", True), (CRLF, b"a\r\nb\r\nc\n", True),   # one line
    (None, CRLF, True), (b"", CRLF, True),
    (b"a\r\nb\n", LF, True), (b"a\r\nb\n", CRLF, True),           # mixed, flipped whole
    (LF, b"a\nc\n", False), (CRLF, b"a\r\nc\r\n", False), (None, LF, False),
    (b"a\r\nb\n", b"a\r\nc\n", False),
    (b"\0a\n", b"\0a\r\n", False),                                # binary
])
def test_both_directions(old, new, refused):
    assert bool(c.problem(old, new)) is refused


@pytest.fixture
def repo(tmp_path):
    def git(*a):
        subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "user.name=t", "-c", "user.email=t@t", *a],
                       cwd=tmp_path, check=True, capture_output=True)
    git("init", "-q")
    (tmp_path / ".gitattributes").write_bytes(b"raw/** -text\n")
    (tmp_path / "raw").mkdir()
    for name, body in (("lf.md", LF), ("crlf.md", CRLF), ("raw/x.md", LF)):
        (tmp_path / name).write_bytes(body)
    git("add", "-A")
    git("commit", "-q", "-m", "base")
    return tmp_path, git


def run(repo, *args):
    r = subprocess.run([sys.executable, str(SCRIPT), *args], cwd=repo, capture_output=True, text=True)
    return r.returncode, r.stdout


@pytest.mark.parametrize("name,body,code", [
    ("crlf.md", LF, 1), ("lf.md", CRLF, 1), ("new.md", CRLF, 1),
    ("crlf.md", CRLF + b"c\r\n", 0), ("lf.md", LF + b"c\n", 0), ("raw/x.md", CRLF, 0),
])
def test_the_staged_change_is_read(repo, name, body, code):
    path, git = repo
    (path / name).write_bytes(body)
    git("add", "-A")
    got, out = run(path)
    assert got == code, out
    assert (name in out) is bool(code)


def test_a_renamed_file_is_compared_with_its_old_name(repo):
    path, git = repo
    (path / "crlf.md").write_bytes(b"".join(b"line %d\r\n" % i for i in range(40)))
    git("add", "-A")
    git("commit", "-q", "-m", "long")
    git("mv", "crlf.md", "moved.md")
    assert run(path)[0] == 0


def test_a_committed_range_is_read(repo):
    path, git = repo
    (path / "crlf.md").write_bytes(LF)
    git("add", "-A")
    git("commit", "-q", "-m", "flip")
    assert run(path, "HEAD~1")[0] == 1


def test_pre_commit_runs_it():
    hooks = [h for r in yaml.safe_load((ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8"))["repos"]
             for h in r["hooks"]]
    assert any("check_line_endings.py" in h.get("entry", "") for h in hooks)
