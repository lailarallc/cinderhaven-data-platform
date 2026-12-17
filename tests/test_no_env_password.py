"""No file under generation/ or scripts/ reads the postgres password from the environment (owner, 2026-12-17).

A password set in the environment reaches every process and every environment dump (FAILURES 2026-12-17). Seed
code takes the DSN the harness passes; scripts take the password at a prompt for each command.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIRS = ("generation", "scripts")
NAMES = {"POSTGRES_PASSWORD"}
SHELL = re.compile(r"\$env:POSTGRES_PASSWORD|\$\{?POSTGRES_PASSWORD\b|GetEnvironmentVariable\(\s*['\"]POSTGRES_PASSWORD",
                   re.IGNORECASE)


def _is_environ(node) -> bool:
    """os.environ, or a bare environ imported from os."""
    return (isinstance(node, ast.Attribute) and node.attr == "environ") or (isinstance(node, ast.Name)
                                                                          and node.id == "environ")


def _names(node) -> bool:
    return isinstance(node, ast.Constant) and node.value in NAMES


def env_reads(src: str) -> list[int]:
    """Lines where Python reads a named variable from the environment: os.environ[...], os.environ.get(...),
    os.getenv(...), os.environ.pop(...)."""
    out = []
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Subscript) and _is_environ(n.value) and _names(n.slice):
            out.append(n.lineno)
        elif isinstance(n, ast.Call) and n.args and _names(n.args[0]):
            f = n.func
            if (isinstance(f, ast.Attribute) and f.attr in ("get", "pop", "setdefault") and _is_environ(f.value)) or \
                    (isinstance(f, ast.Attribute) and f.attr == "getenv") or (isinstance(f, ast.Name)
                                                                              and f.id == "getenv"):
                out.append(n.lineno)
    return out


def offenders() -> list[str]:
    bad = []
    for d in DIRS:
        for p in sorted((ROOT / d).rglob("*")):
            if not p.is_file() or p.suffix not in (".py", ".ps1", ".sh", ".psm1", ".bat", ".cmd"):
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            rel = p.relative_to(ROOT).as_posix()
            if p.suffix == ".py":
                bad += [f"{rel}:{ln}" for ln in env_reads(text)]
            else:
                bad += [f"{rel}:{text.count(chr(10), 0, m.start()) + 1}" for m in SHELL.finditer(text)]
    return bad


def test_no_file_reads_the_postgres_password_from_the_environment():
    assert offenders() == []


def test_every_way_of_reading_it_is_caught():
    for src in ('import os\nx = os.environ.get("POSTGRES_PASSWORD", "")',
                'import os\nx = os.environ["POSTGRES_PASSWORD"]',
                'import os\nx = os.getenv("POSTGRES_PASSWORD")',
                'from os import environ\nx = environ.get("POSTGRES_PASSWORD")',
                'import os\nx = f"password={os.environ.get(\'POSTGRES_PASSWORD\', \'\')}"'):
        assert env_reads(src) == [2], src
    for src in ('$p = $env:POSTGRES_PASSWORD', 'psql "password=${POSTGRES_PASSWORD}"',
                "[Environment]::GetEnvironmentVariable('POSTGRES_PASSWORD','User')"):
        assert SHELL.search(src), src


def test_a_message_naming_it_or_a_dotenv_value_is_not_a_read():
    assert env_reads('msg = "Place it in the POSTGRES_PASSWORD Actions secret"\nv = vals.get("POSTGRES_PASSWORD")') == []
