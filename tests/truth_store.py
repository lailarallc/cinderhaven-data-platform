"""The truth-side store (owner, 2026-12-01; platform DECISIONS 2026-12-01).

A gate whose per-seed statistic is truth-derived (17(a)'s cross-seed truth means and band tests) writes that
statistic here, on the harness host, never to the public progress file or run record. The directory sits under
output/ (gitignored). Nothing here prints a value. Every read and every write goes through a connection whose
current_user is the validator role: the suites that may see truth are the ones running as it.

The cross-seed mean and its band test are computed from this store; only the gate's pass or fail leaves -- no value,
no count.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
TRUTH_DIR = ROOT / "output" / "truth_side"
VALIDATOR = "cinderhaven_validator"


class NotValidator(PermissionError):
    """A read or write of the truth-side store from a connection not running as the validator role."""


def require_validator(conn) -> None:
    with conn.cursor() as cur:
        cur.execute("select current_user")
        who = cur.fetchone()[0]
    if who != VALIDATOR:
        raise NotValidator(f"the truth-side store is read and written as {VALIDATOR} only")


@dataclass
class TruthStore:
    """One run's truth-side statistics: a JSON line per (gate, seed), appended as each seed finishes, so a resumed
    run judges from the same per-seed values the progress file's booleans came from."""
    path: Path
    connect: Callable[[], object]   # returns a connection running as the validator role

    def _as_validator(self) -> None:
        conn = self.connect()
        try:
            require_validator(conn)
        finally:
            conn.close()

    def write(self, gate: str, seed: int, statistic: float) -> None:
        self._as_validator()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"gate": gate, "seed": seed, "statistic": statistic}) + "\n")
            f.flush()
            os.fsync(f.fileno())

    def read(self, gate: str) -> dict[int, float]:
        """{seed: statistic} for one gate. A torn last line (power cut mid-write) is dropped; that seed has no
        statistic and the gate fails until it reruns."""
        self._as_validator()
        # A run on several databases keeps one file per lane (two processes never append to one file).
        out: dict[int, float] = {}
        for path in [self.path, *sorted(self.path.parent.glob(f"{self.path.stem}.lane*.jsonl"))]:
            if path.exists():
                out.update(self._read_file(path, gate))
        return out

    @staticmethod
    def _read_file(path: Path, gate: str) -> dict[int, float]:
        out: dict[int, float] = {}
        lines = path.read_text(encoding="utf-8").splitlines()
        for i, line in enumerate(lines, start=1):
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                if i == len(lines):
                    break
                raise
            if e["gate"] == gate:
                out[e["seed"]] = e["statistic"]
        return out
