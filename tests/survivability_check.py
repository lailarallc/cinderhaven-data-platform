"""The survivability check (spec:02 §The acceptance test; plan U7). PYTEST_DONT_REWRITE

Runs after every generation on the pre-corruption world (U11's split). It reads
what the data did; group 10 computes what the data should do, and is the
reference this check is validated against, never the check itself (R14).

- The metric set is the registry's `survivability_metric` flag (A10.01), read
  from the vendored bundle -- never a list.
- The lines are A10.02's, read from group 10's outputs through U15's loader
  (`A10.02's lines, ...`): target, tolerance, drop, the row's words for how
  long below the drop, and the consequence.
- A drop-line breach is a run of consecutive periods below the drop at least
  as long as the line's duration. Every breach must be followed by a
  consequence event for that account and metric, read from
  `truth.consequence_chains`, never from `reason_code` (U18 Q3). A breach
  whose consequence falls after the window passes on entering the consequence
  state (A10.12) and fails if it enters none (03:169).
- A flagged metric with no lines takes A10.10's rule (7(a)): it generates at
  its registered mean, flagged; with no registered mean it blocks.

This module reads truth (platform DECISIONS 2026-11-30), so it is one of the
truth-reading suites: its messages name accounts, metrics and periods, never a
truth row's content.

Returns pass or fail with the binding metric, which A1.11's ceiling search
records.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date

WINDOW_END = date(2025, 12, 31)

#: A10.02 prints each line's duration in words; this is how many periods of which kind each wording means. A
#: wording the table carries and this map does not fails the check, so a new line cannot be read silently.
DURATIONS = {
    "two consecutive quarters": (2, "quarter"),
    "two quarters": (2, "quarter"),
    "eight weeks": (8, "week"),
    "at the annual review": (1, "year"),
    "by week 10": (1, "rotation"),
    "days past terms": (1, "day"),
    "none in window": None,
}


@dataclass(frozen=True)
class Line:
    account: str
    metric: str
    unit: str
    target: object
    tolerance: float
    drop: float | None
    duration: str
    consequence: str

    @classmethod
    def from_printed(cls, row) -> "Line":
        return cls(*row)

    def below(self, value: float) -> bool:
        """Below the drop: a lower score for a percentage, more days for a day count."""
        return value > self.drop if self.unit == "days" else value < self.drop


@dataclass(frozen=True)
class Breach:
    account: str
    metric: str
    start: date
    end: date


def breaches(line: Line, series: list[tuple[date, date, float]]) -> list[Breach]:
    """Runs of consecutive periods below the drop at least as long as the line's duration.

    `series` is (period start, period end, measured value) in period order, for one account and metric."""
    if line.duration not in DURATIONS:
        raise ValueError(f"{line.account} {line.metric}: duration {line.duration!r} has no reading in DURATIONS")
    rule = DURATIONS[line.duration]
    if rule is None or line.drop is None:
        return []
    need = rule[0]
    out, run = [], []
    for start, end, value in list(series) + [(None, None, None)]:
        if value is not None and line.below(value):
            run.append((start, end))
            continue
        if len(run) >= need:
            out.append(Breach(line.account, line.metric, run[0][0], run[-1][1]))
        run = []
    return out


def unanswered(found: list[Breach], chains: list[tuple[str, str, date, date, date]]) -> list[str]:
    """Each breach with no consequence stage after it.

    `chains` is (account, metric, breach start, breach end, stage date) per chain stage. A stage after the window
    still answers the breach (A10.12: the account has entered the state); a breach with no stage at all fails."""
    bad = []
    for b in found:
        stages = [s for a, m, bs, be, s in chains
                  if a == b.account and m == b.metric and bs == b.start and be == b.end and s >= b.end]
        if not stages:
            bad.append(f"{b.account} {b.metric}: below the drop {b.start} to {b.end}, and no consequence follows")
    return bad


def evaluate(lines, measured, chains) -> tuple[bool, str | None, list[str]]:
    """(passed, binding metric, problems) over every line.

    `measured` maps (account, metric) to its series; a line with no series fails as unmeasured, never skips."""
    problems, binding = [], None
    for line in lines:
        key = (line.account, line.metric)
        if key not in measured:
            if line.drop is not None and DURATIONS.get(line.duration) is not None:
                problems.append(f"{line.account} {line.metric}: not yet measured -- no series for a line with a drop")
                binding = binding or f"{line.account} {line.metric}"
            continue
        bad = unanswered(breaches(line, measured[key]), chains)
        if bad:
            problems += bad
            binding = binding or f"{line.account} {line.metric}"
    return not problems, binding, problems
