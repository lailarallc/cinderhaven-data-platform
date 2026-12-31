"""Where a run stopped, without what it said: for a public log. Standard library only, so any job can call it.

    python tests/where_failed.py LOG"""
from __future__ import annotations

import re
import sys
from pathlib import Path

FRAME = re.compile(r'^\s*File "([^"]+)", line (\d+)')
RAISED = re.compile(r"^((?:\w+\.)*\w*(?:Error|Exception|Refused|Tripped|Failed|Mismatch|NotPublic|Interrupt|Exit))\b")
PYTEST_STOPPED = re.compile(r"\(pytest exit (-?\d+)\)")


def where_it_failed(log: str) -> list[str]:
    """A child's log reduced to its last traceback's files, lines and exception type. No message, no source line. Of a test run that stopped, pytest's
    exit code too: 2 is a test file that would not load, below 0 a process that was killed. Of a build step that stopped, what the step itself said last:
    the harness only knows that it stopped."""
    frames, kind, before = [], "no exception", []
    for line in log.splitlines():
        if line.startswith("Traceback "):
            before, frames = ([*frames[-8:], kind] if frames else before), []
        f, r = FRAME.match(line), RAISED.match(line)
        if f:
            frames.append(f"{Path(f.group(1).replace(chr(92), '/')).name}:{f.group(2)}")
        elif r:
            code = PYTEST_STOPPED.search(line)
            kind = r.group(1) + (f", pytest exit {code.group(1)}" if code else "")
    return [*(before if kind == "harness.HarnessError" else []), *frames[-8:], kind]


if __name__ == "__main__":
    print(" > ".join(where_it_failed(Path(sys.argv[1]).read_text(encoding="utf-8", errors="replace"))))
