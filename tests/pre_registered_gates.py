"""The pre-registered gates (spec:03 §Acceptance suites, first row; plan U7). PYTEST_DONT_REWRITE

Every threshold is read from the vendored bundle: a generator constant, a printed output, or the registry row's own
words through `floor_in`, which fails when the row stops saying it. No gate value is typed here.

Test A runs price-point-architecture's readiness_gate.py unchanged, from a checkout at the pinned commit
(tests/external_ref.py), against the harness instance with credentials passed by variable. Its verdict on one world is
a draw (03:168; owner, 2026-11-05): run seed 0 replays trial 0, which passes.

The card networks follow group 8's network_test: each network on its own disputes, ratio AND count, never a blended
ratio; VAMP on disputes alone, its fraud-report input being registered nowhere.

This suite reads no truth.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import yaml

import external_ref

ROOT = Path(__file__).resolve().parents[1]
ANCHORS = ROOT / "vendor" / "realism" / "anchors.yml"
WINDOW = (date(2023, 1, 1), date(2025, 12, 31))
HISTORY_BY = date(WINDOW[0].year - 1, 10, 1)   # A7.09's shortest history: one quarter before the window

#: A detached checkout kept at the pin, so another session's commit to that repo cannot move what runs here.
#: git -C <price-point-architecture> worktree add --detach <this path> <PPA_COMMIT>
PPA_CHECKOUT = Path(os.environ.get("PPA_CHECKOUT", r"C:\Users\mssha\projects\active\price-point-architecture-gate"))
#: The Test A fix (lailarallc/price-point-architecture#1), then its ladders on the declared net content (owner,
#: 2026-12-11). A re-pin is an edit to this line.
PPA_COMMIT = "c6b0d67a3bad9865ccf5a14a1419a5ed684d4160"
PPA_SHA256 = "e73c60fd6412e0b5c4adc47a7b1988bb39293d2d9ae17df516f85cb59fcefde7"  # with LF line ends
READINESS = external_ref.ExternalRef(PPA_CHECKOUT, PPA_COMMIT, "analysis/readiness_gate.py", PPA_SHA256)

#: What the gates read that later units write, each a named red line in the world run.
OWED = (
    "U11: A5.07's floors on Cinderhaven's cancels and 05:154's revision presence, both short of A5.10's data_defect rows "
    "until U11 writes them (the retailers' floors and late cancels are read across seeds: tests/cancel_terms.py)",
)


# ---------------------------------------------------------------- thresholds, read
def row(anchor: str) -> str:
    for r in yaml.safe_load(ANCHORS.read_text(encoding="utf-8")):
        if r["anchor_id"] == anchor:
            return str(r["value"])
    raise KeyError(anchor)


def floor_in(anchor: str, pattern: str) -> float:
    m = re.search(pattern, row(anchor))
    if m is None:
        raise ValueError(f"{anchor} no longer says what this gate reads ({pattern})")
    return float(m.group(1))


def launch_floor() -> float:
    return floor_in("A1.10", r"at least (\d+) launches in the window")


def spread_gate() -> float:
    return floor_in("A2.10", r"Gate at >=(\d+(?:\.\d+)?)x")


def quartile_target() -> float:
    """A2.11's target share, as a fraction."""
    return floor_in("A2.11", r"TARGET <(\d+(?:\.\d+)?)%") / 100.0


def exit_floor(bundle) -> float:
    [v] = bundle.printed("group11_compliance", "A11.21", "03's gate: catalogue exits at R4's pass mark, the gates row")
    return v


# ---------------------------------------------------------------- the checks, pure
def launches(first_seen: dict, start=WINDOW[0], end=WINDOW[1]) -> list:
    """Sizes whose first accepted listing falls inside the window. `first_seen` is {sku: that listing's day}."""
    return sorted(s for s, d in first_seen.items() if start <= d <= end)


def exits(last_open: dict, start=WINDOW[0], end=WINDOW[1]) -> list:
    """Sizes that left the catalogue inside the window. `last_open` is {sku: its first day out, None while on sale}."""
    return sorted(s for s, d in last_open.items() if d is not None and start <= d <= end)


def no_history(y1_skus, first_seen: dict, by=HISTORY_BY) -> list:
    """A7.09's clause: each size on sale as the window opens whose product history does not reach back a whole quarter before
    it. `first_seen`: {size: its first product-history snapshot}. No size to judge is an error, not a pass."""
    if not y1_skus:
        raise ValueError("no size is on sale at the window's start")
    return sorted(s for s in y1_skus if first_seen.get(s) is None or first_seen[s] > by)


def spread(velocity: dict) -> float:
    """Top SKU's velocity over the bottom's. A SKU that never sold makes it infinite, which passes nothing: it fails."""
    if not velocity or min(velocity.values()) <= 0:
        raise ValueError("a SKU with no velocity: the spread is undefined")
    return max(velocity.values()) / min(velocity.values())


def bottom_quartile_share(velocity: dict, revenue: dict) -> float:
    """The slowest quartile's share of revenue. The quartile is the SKUs at or below the 25th percentile by rank."""
    ranked = sorted(velocity, key=lambda s: (velocity[s], s))
    slow = ranked[: len(ranked) // 4]
    total = sum(revenue.values())
    if not slow or not total:
        raise ValueError("no quartile or no revenue to share")
    return sum(revenue.get(s, 0.0) for s in slow) / total


def prior(ym):
    y, m = ym
    return (y - 1, 12) if m == 1 else (y, m - 1)


def networks(orders: dict, disputes: dict, mix: dict, vdmp: dict, vdmp_last: str, ecm: dict, vamp_count: float) -> list:
    """The months a program fires, as (program, month). `orders` and `disputes` are {(year, month): count}."""
    last = tuple(int(x) for x in vdmp_last.split("-")[:2])
    fired = []
    for ym, n in sorted(disputes.items()):
        visa, mc = n * mix["visa"], n * mix["mastercard"]
        if ym <= last:
            if orders.get(ym) and visa / (orders[ym] * mix["visa"]) >= vdmp["ratio"] and visa >= vdmp["count"]:
                fired.append(("VDMP", ym))
        elif visa >= vamp_count:
            fired.append(("VAMP", ym))
        before = orders.get(prior(ym))
        if before and mc / (before * mix["mastercard"]) >= ecm["ratio"] and mc >= ecm["count"]:
            fired.append(("ECM", ym))
    return fired


def verdict(output: str) -> bool:
    """Test A's line of readiness_gate.py's output. No line, or NOT RUN, is an error, never a fail."""
    m = re.search(r"^\[(PASS|FAIL)\] Test A\b", output, re.M)
    if m is None:
        raise ValueError("readiness_gate.py printed no Test A verdict")
    return m.group(1) == "PASS"


# ---------------------------------------------------------------- the world
def run_test_a(vals: dict, ref=READINESS) -> tuple[bool, str]:
    """(passed, output) of the pinned gate on the harness instance. The credentials go by variable and are not printed."""
    path = external_ref.resolve(ref)
    if vals["HARNESS_PG_HOST"] not in ("127.0.0.1", "localhost"):
        raise ValueError("the gate connects to 127.0.0.1 only")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("POSTGRES_", "PG", "PPA_PG_", "ALLOW_PROD"))}
    env.update(PPA_PG_PORT=vals["HARNESS_PG_PORT"], PPA_PG_DB=vals["HARNESS_PG_DB"], PPA_PG_USER=vals["HARNESS_PG_USER"],
               PPA_PG_PASSWORD=vals["HARNESS_PG_PASSWORD"], PYTHONUTF8="1")
    r = subprocess.run([sys.executable, str(path), "--test", "A"], cwd=path.parent, env=env, capture_output=True,
                       text=True, encoding="utf-8", timeout=120)
    if r.returncode != 0:
        raise RuntimeError(f"readiness_gate.py exited {r.returncode}: {(r.stderr or r.stdout).strip().splitlines()[-1:]}")
    return verdict(r.stdout), r.stdout


def _rows(conn, sql, args=()):
    with conn.cursor() as cur:
        cur.execute(sql, args)
        return cur.fetchall()


def read_first_listed(conn) -> dict:
    """N21: a size's first listing on an accepted submission line, for the sizes the catalogue first sells inside the window.
    A size sold before it is no launch, whatever chain took it later."""
    return dict(_rows(conn, "select s.sku, min(l.listed_date) from raw.item_submissions s join raw.item_submission_lines l "
                            "using (submission_id) join raw.product_master p on p.sku = s.sku where l.outcome = 'accepted' "
                            "and p.available_from >= %s group by 1", (WINDOW[0],)))


def read_catalogue_exits(conn) -> dict:
    return dict(_rows(conn, "select sku, discontinued_date from raw.product_master where pack_format = 'each'"))


def read_without_a_run(conn) -> list:
    """The window's launches and exits that costing never made."""
    return [s for s, in _rows(conn, "select sku from raw.product_master p where (available_from >= %s or discontinued_date "
                                    "between %s and %s) and not exists (select 1 from costing.fct_production_runs r "
                                    "where r.sku = p.sku) order by 1", (WINDOW[0], *WINDOW))]


def read_y1_sizes(conn) -> list:
    """The sizes in the catalogue before the window opens and on its first day: a launch listing that day is not one."""
    return [s for s, in _rows(conn, "select sku from raw.product_master where pack_format = 'each' and available_from < %s "
                                    "and coalesce(discontinued_date > %s, true)", (WINDOW[0], WINDOW[0]))]


def read_first_snapshot(conn) -> dict:
    """Product history, not scans: the window's sales start on its first day (ruling 20261220-0110)."""
    return dict(_rows(conn, "select sku, min(snapshot_date) from raw.product_master_history group by 1"))


def read_velocity(conn) -> dict:
    """Units a store-week by SKU, over the window."""
    return {s: float(v) for s, v in _rows(conn, "select sku, avg(units_sold) from raw.scan_data "
                                                "where week_ending between %s and %s group by 1", WINDOW)}


def read_revenue(conn) -> dict:
    """Gross invoiced by SKU over the window, wholesale channels."""
    out: Counter = Counter()
    for t in ("retailer", "distributor"):
        for s, v in _rows(conn, f"select l.sku, sum(l.line_total) from raw.{t}_order_lines l join raw.{t}_orders o "
                                f"on o.order_id = l.order_id where o.po_date between %s and %s group by 1", WINDOW):
            out[s] += float(v)
    return dict(out)


def read_months(conn, table: str, day: str) -> dict:
    return {(int(y), int(m)): n for y, m, n in _rows(
        conn, f"select extract(year from {day}), extract(month from {day}), count(*) from {table} group by 1, 2")}
