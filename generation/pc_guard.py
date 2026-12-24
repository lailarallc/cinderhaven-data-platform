"""World builds, database tests, fixtures, sizings and calibrations run on GitHub, not on the owner's PC (owner, 2026-12-24).

Every script that does such work calls require() before anything else. On a GitHub runner it does nothing. Anywhere else it
refuses, unless the command carries the flag with a written reason:

    python tests/local_db.py start --on-this-pc "the reason it can't run on GitHub"

The reason is logged to LOG before the work starts: outside the checkout, so one file serves every worktree and outlives them.
What must run on the PC is listed in CLAUDE.md, "What stays on this PC". Stdlib only.
"""
from __future__ import annotations

import os
import sys
from datetime import datetime
from pathlib import Path

FLAG = "--on-this-pc"
LOG = Path.home() / ".cinderhaven" / "on-this-pc.log"
#: The logged line, handed to the processes a run starts. A line the log does not hold is refused: no reason goes unlogged.
CHILD = "CINDERHAVEN_ON_THIS_PC"


class RunsOnGitHub(SystemExit):
    """The refusal: its text on stderr, exit 1."""


def refusal(what: str) -> str:
    return (f"refusing: {what} runs on GitHub, not on this PC (owner, 2026-12-24). Nothing started.\n"
            "  a world build:            gh workflow run seed-runs.yml --ref <branch> -f tier=seed0|mid|close\n"
            "  database tests, a script: gh workflow run by-hand.yml --ref <branch> -f jobs=\"database; tests/NAME.py ARGS\"\n"
            f"Only if it can't run there (CLAUDE.md, \"What stays on this PC\"): add {FLAG} \"the reason\". It is logged to {LOG}")


def _taken(argv: list[str]) -> str | None:
    """The flag's reason, removed from argv so the script's own arguments read as before."""
    for i, arg in enumerate(argv):
        if arg == FLAG:
            found = argv[i + 1:][:1]
            del argv[i:i + 1 + len(found)]
            return found[0] if found else ""
        if arg.startswith(FLAG + "="):
            del argv[i]
            return arg.partition("=")[2]
    return None


def require(what: str, reason: str | None = None) -> None:
    """Returns on GitHub, or with a reason given and logged. Otherwise stops the process. `reason`: pytest's own option."""
    if os.environ.get("GITHUB_ACTIONS") == "true":
        return
    given = reason if reason is not None else _taken(sys.argv)
    if given is None:
        line = os.environ.get(CHILD)
        if line and LOG.exists() and line in LOG.read_text(encoding="utf-8").splitlines():
            return
        raise RunsOnGitHub(refusal(what))
    given = " ".join(given.split())
    if " " not in given or given.startswith("-"):
        raise RunsOnGitHub(f"refusing: {FLAG} needs a written reason, in words.\n{refusal(what)}")
    line = f"{datetime.now().isoformat(timespec='seconds')} | {what} | {Path.cwd().name} | {given}"
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")
    os.environ[CHILD] = line
    print(f"on this PC, logged to {LOG}: {given}", file=sys.stderr)
