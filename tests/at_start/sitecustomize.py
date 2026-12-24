"""Python runs this at start when the folder is on PYTHONPATH: tests/ci_by_hand.py puts it there for a script it starts,
and the script's own child processes inherit it. If it cannot arm, the process stops."""
import os
import sys

if os.environ.get("CINDERHAVEN_ANSWER_KEY_LOG"):
    try:
        import answer_key
        answer_key.arm()
    except BaseException:  # noqa: BLE001 - Python would carry on without the watch
        sys.stderr.write("the answer-key watch did not start\n")
        os._exit(97)
