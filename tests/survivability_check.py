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
from pathlib import Path

import yaml

WINDOW_END = date(2025, 12, 31)
ANCHORS = Path(__file__).resolve().parents[1] / "vendor" / "realism" / "anchors.yml"

#: How each flagged row is checked (spec DECISIONS#u7-start, 7(a)). LINED rows define metrics A10.02's table holds
#: lines for. AT_MEAN rows have no lines and a registered mean, so they generate at it, flagged generated-at-mean
#: (A4.01 read per account at the portfolio point; A4.12 at the mean open-dispute age its row derives from the
#: days-to-resolve band, owner 2026-12-01). A flagged row in neither BLOCKS: A10.10 forbids defaulting a level, so a
#: newly flagged row fails here until it is classed. A classed row that is no longer flagged fails too.
LINED = frozenset({"A5.16", "A5.15", "A5.06", "A5.35", "A4.05", "A10.05", "A10.06", "A10.07", "A10.15"})
AT_MEAN = frozenset({"A5.19", "A4.01", "A4.12"})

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
        """Past the drop: a score under it for a percentage; for a day count the day itself, since A10.07 holds "at 45 days past due"."""
        return value >= self.drop if self.unit == "days" else value < self.drop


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


def flagged(anchors: Path = ANCHORS) -> set[str]:
    """A10.01's metric set: the registry rows carrying `survivability_metric: true`, read from the vendored bundle."""
    rows = yaml.safe_load(anchors.read_text(encoding="utf-8"))
    return {r["anchor_id"] for r in rows if r.get("survivability_metric")}


def lines(bundle) -> list[Line]:
    """A10.02's lines, as group 10 printed them (U15's loader)."""
    label = bundle.constant("group10_floors", "A1002_LINES_LABEL")
    return [Line.from_printed(r) for r in bundle.printed("group10_floors", "A10.02", label)]


def fallback_problems(flags: set[str], lined=LINED, at_mean=AT_MEAN) -> list[str]:
    """A10.10's rule over the flagged set: a flagged row neither lined nor at its mean blocks."""
    bad = [f"{a}: flagged, no A10.02 lines and no registered mean -- blocked (A10.10)"
           for a in sorted(flags - lined - at_mean)]
    bad += [f"{a}: classed for the check but not flagged survivability_metric" for a in sorted((lined | at_mean) - flags)]
    return bad


SUPPLIERS = "costing.dim_suppliers"


def account_ids(bundle) -> dict:
    """A10.02's worded accounts -> the platform id their chains key on (spec DECISIONS#u7-start, 2026-12-01), read
    once from the vendored bundle. The supplier line maps to the supplier table, read per supplier."""
    return bundle.constant("group10_floors", "A1002_ACCOUNT_IDS")


def id_problems(ids: dict, accounts) -> list[str]:
    """Each worded account resolves to exactly one platform account row. `accounts` is (id, name) over
    raw.retailers and raw.distributors; a row resolves a word when its id is the mapped id and its name begins with
    the word ("Regional" is the Regional Group row)."""
    bad = []
    for word, acct in sorted(ids.items()):
        if acct == SUPPLIERS:
            continue
        hits = [n for i, n in accounts if i == acct]
        try:
            [name] = hits
        except ValueError:
            bad.append(f"{word}: {acct} matches {len(hits)} account rows, not one")
            continue
        if not name.startswith(word):
            bad.append(f"{word}: {acct} is the {name} row")
    return bad


def keyed(found: list[Line], ids: dict, suppliers) -> tuple[list[Line], list[str]]:
    """The lines keyed by platform id, the supplier line once per supplier id. No supplier fails: the supplier
    line would otherwise pass on no series at all."""
    out, bad = [], []
    for ln in found:
        acct = ids.get(ln.account)
        if acct is None:
            bad.append(f"{ln.account}: no platform id in A1002_ACCOUNT_IDS")
        elif acct == SUPPLIERS:
            if not suppliers:
                bad.append(f"{ln.account} {ln.metric}: no supplier in {SUPPLIERS}")
            out += [Line(s, *astuple_rest(ln)) for s in sorted(suppliers)]
        else:
            out.append(Line(acct, *astuple_rest(ln)))
    return out, bad


def astuple_rest(ln: Line) -> tuple:
    return (ln.metric, ln.unit, ln.target, ln.tolerance, ln.drop, ln.duration, ln.consequence)


#: The chain stages the check reads: truth.consequence_chains keyed by platform id (spec DECISIONS#u7-start).
CHAINS_SQL = ("select account_id, metric, breach_period_start, breach_period_end, stage_date "
              "from truth.consequence_chains order by chain_id, stage_seq")
ACCOUNTS_SQL = ("select retailer_id, name from raw.retailers "
                "union all select distributor_id, name from raw.distributors")
SUPPLIERS_SQL = "select supplier_id from costing.dim_suppliers"


def read_world(conn) -> tuple[list, list, list]:
    """(chains, accounts, supplier ids) from the pre-corruption world."""
    try:
        with conn.cursor() as cur:
            cur.execute(CHAINS_SQL)
            chains = [tuple(r) for r in cur.fetchall()]
    except Exception as e:   # re-raised by name, from None: no driver message carries a chain into red output
        raise RuntimeError(f"truth.consequence_chains read failed ({type(e).__name__})") from None
    with conn.cursor() as cur:
        cur.execute(ACCOUNTS_SQL)
        accounts = [tuple(r) for r in cur.fetchall()]
        cur.execute(SUPPLIERS_SQL)
        suppliers = [r[0] for r in cur.fetchall()]
    return chains, accounts, suppliers


def run(bundle, measured, chains, accounts=(), suppliers=(), anchors: Path = ANCHORS):
    """The whole check: A10.10's rule over the flagged set, the account ids, then every A10.02 line, keyed by
    platform id, against the world's series. Returns (passed, binding, problems)."""
    blocked = fallback_problems(flagged(anchors))
    ids = account_ids(bundle)
    lns, unkeyed = keyed(lines(bundle), ids, suppliers)
    pre = blocked + id_problems(ids, accounts) + unkeyed
    ok, binding, problems = evaluate(lns, measured, chains)
    if pre:
        binding = pre[0].split(":")[0]
    return ok and not pre, binding, pre + problems
