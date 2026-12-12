"""Build the name-scan's page population from the fleet's deployed routes (plan U7/U19; owner, 2026-12-02).

Renders every host below in headless Chromium, follows same-host links, and writes
tests/fixtures/name_scan/published_pages.yml: one entry per repo the read map lists, with its class, its hosts, whether
it renders retailer-attributed deductions (read off the map's table and U19's start ruling 2), and each served route with
the chart-title and verdict selectors that matched on it. tests/acceptance/test_name_scan.py reads the file;
scripts/check_read_map.py holds its repos and classes equal to the read map's.

It reads pages only. It clicks nothing and submits nothing. A host that does not answer is a finding, never dropped.

    python scripts/build_published_pages.py [--only REPO ...] [--out PATH]
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse

import yaml

from check_export_allowlist import READ_MAP
from check_read_map import parse_list, parse_table

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "fixtures" / "name_scan" / "published_pages.yml"
MAIN = "lailarallc.com"

#: Where each read-map repo is served. An empty tuple is a repo with no page of its own, and the reason is required.
HOSTS = {
    "spinrate-sales-penetration": ("spinrate.lailarallc.com",),
    "the-question-engine": ("ask.lailarallc.com",),
    "voidfinder": ("voidfinder.lailarallc.com",),
    "production-demand-forecast": ("forecast.lailarallc.com",),
    "price-point-architecture": (),
    "channel-profitability-analysis": ("channels.lailarallc.com",),
    "chargeback-prediction-model": ("chargeback.lailarallc.com",),
    "contract-to-cash": ("cash.lailarallc.com",),
    "dimension-weight-integrity": ("dimensions.lailarallc.com",),
    "edi-reconciliation-tool": ("reconcile.lailarallc.com",),
    "otif-blind-spot": ("otif.lailarallc.com",),
    "product-data-health-audit": ("audit.lailarallc.com", "calculator.lailarallc.com"),
    "retail-velocity-decision-tool": ("velocity.lailarallc.com",),
    "retailer-deduction-recovery": ("deductions.lailarallc.com",),
    "retailer-scorecard-renegotiation-simulator": ("retailer-scorecard.lailarallc.com",),
    "short-ship-cost": ("shortships.lailarallc.com",),
    "sku-rationalization-framework": ("sku.lailarallc.com",),
    "trade-spend-data-diagnostic": (),
    "trade-spend-leakage": ("trade-spend.lailarallc.com",),
    "where-the-money-comes-from": ("capital.lailarallc.com",),
    "slotmath-fair-share": ("slotmath.lailarallc.com",),
    "competitive-shelf-intelligence": ("competitive.lailarallc.com",),
    "cost-of-saying-yes": ("launch-cost.lailarallc.com",),
    "decompose-sales-penetration": ("decompose.lailarallc.com",),
    "doormath-sales-penetration": ("doormath.lailarallc.com",),
    "edi-preflight": ("edi.lailarallc.com",),
    "gtin-validator": ("gtin.lailarallc.com",),
    "item-setup-form-preflight": ("preflight.lailarallc.com",),
    "monday-morning-report": (),
    "product-master-data-model": ("master.lailarallc.com",),
    "recall-blast-radius": ("recall.lailarallc.com",),
    "remittance-stub-parsing": ("remittance.lailarallc.com",),
    "retail-readiness-scorecard": ("readiness.lailarallc.com",),
    "the-ten-decisions": (),
    "trial-vs-repeat": ("leakybucket.lailarallc.com",),
    "MsShawnP": (),
    "cinderhaven-promo-response": (),
    "lailara-website": (MAIN,),
    "data-differences-tool": ("diff.lailarallc.com",),
    "internal-data-anonymizer": (),
}
NO_PAGE = {
    "price-point-architecture": "paused; nothing is built or deployed",
    "trade-spend-data-diagnostic": "a report repo; no deployed page (its README is on GitHub)",
    "monday-morning-report": "served by lailara-website at /work/monday-morning-report, in that entry",
    "the-ten-decisions": "served by lailara-website at /the-ten-decisions, in that entry",
    "MsShawnP": "the GitHub profile README; no fleet-built page",
    "cinderhaven-promo-response": "a Python package, private; its estimates publish through Lift Math",
    "internal-data-anonymizer": "a command-line package; no deployed page",
}
#: U19's start ruling 2 (owner, 2026-11-14): the repos that label a counterparty's error.
LABELS_ERROR = {"retailer-deduction-recovery", "chargeback-prediction-model", "otif-blind-spot", "short-ship-cost",
                "the-question-engine"}
R7_READS = re.compile(r"deduction|chargeback|dispute|discrepanc|remittance")
#: Candidates with no shared tag; a route's entry lists the ones that matched it.
CHART = (".gtitle", ".js-plotly-plot .annotation-text", "svg text.title", "svg .title text", "[class*='chart-title']",
         "[class*='chartTitle']", "[class*='ChartTitle']", ".highcharts-title", ".recharts-label", ".vega-embed .role-title-text")
VERDICT = ("[class*='verdict']", "[class*='Verdict']", "[class*='banner']", "[class*='Banner']", "[class*='callout']",
           "[class*='hero']", "[class*='headline']")
#: Published-rule pages (owner, 2026-12-02, spec:DECISIONS.md#u19-start): the page's subject is the retailer's own published
#: requirement and the page cites the retailer's own source: its URL, or {document, portal, read} where no public page
#: exists. A third party's account of the rule does not qualify. `--rules-only` writes this without a crawl.
_WFM = "https://www.wholefoodsmarket.com/quality-standards/food-ingredient-standards"
PUBLISHED_RULE = {
    (MAIN, "/blog/fsma-204-traceability-requirements"): {
        "Walmart": "https://enablement.walmart.com/content/food-safety/en_us/food-safety-requirements/food-traceability.html"},
    (MAIN, "/blog/walmart-item-360-item-setup"): {
        "Walmart": "https://marketplacelearn.walmart.com/guides/Policies%20&%20standards/Product%20listings/Choose-a-product-identifier"},
    (MAIN, "/blog/spins-data-vs-retail-link-comparison"): {"Walmart": "https://retaillink.login.wal-mart.com/"},
    (MAIN, "/blog/syndigo-vs-1worldsync"): {
        "Kroger": "https://www.thekrogerco.com/wp-content/uploads/2026/02/FAQ-Letter_2.26.26.pdf"},
    # Costco's own document. Costco's share link is a file store, so the copy is a certification body's.
    (MAIN, "/blog/costco-supplier-food-safety-requirements"): {
        "Costco": "https://azzule.com/wp-content/uploads/2025/08/Food-Safety-Quality-Audit-Expectations-V3.pdf"},
    (MAIN, "/blog/sprouts-farmers-market-supplier-requirements"): {"Sprouts": "https://about.sprouts.com/vendor-policies-2/"},
    (MAIN, "/blog/how-to-scale-into-whole-foods-data-requirements"): {"Whole Foods": _WFM, "WFM": _WFM},
    # Left the unsourced class by gaining a source (2026-12-12): the 2026-12-05 rewrites cite the retailer's own document.
    (MAIN, "/blog/kehe-deductions-explained"): {
        "KeHE": "https://us-east-1.graphassets.com/AaZQD68KNQ46abk6wQUdWz/cmox8mhkjb3ha07k5xeill5pr"},  # KeHE's Supplier Expectations Manual
    (MAIN, "/blog/kroger-deduction-codes-explained"): {
        "Kroger": "https://www.thekrogerco.com/wp-content/uploads/2022/07/Supplier-How-To-Creating-and-Viewing-Claims-in-Lavante.pdf"},
    (MAIN, "/blog/amazon-vendor-central-vs-seller-central"): {"Amazon": "https://sell.amazon.com/pricing"},
}
#: Unsourced, disclosed (owner, 2026-12-02; corrected 2026-12-12): a page about real retailers' own rules that can name no
#: source of the retailer's own and carries the disclosure (name_scan.DISCLOSED). A ceiling: a page moves to
#: PUBLISHED_RULE when it gains a source, and none is added.
UNSOURCED = {
    (MAIN, "/blog/walmart-deduction-codes-explained"): ["Walmart"],
    (MAIN, "/blog/unfi-deduction-codes-explained"): ["UNFI"],
    (MAIN, "/blog/unfi-vs-kehe-item-data-requirements-comparison"): ["UNFI", "KeHE"],
    (MAIN, "/deductions/codes"): ["Walmart", "Kroger", "UNFI", "KeHE"],
}
SKIP = re.compile(r"\.(png|jpe?g|svg|pdf|csv|zip|xlsx|ico|json|xml|txt|md|docx|webp|woff2?)$", re.I)
MAX_ROUTES = 60


def sitemap(host: str) -> list[str]:
    """The host's sitemap. A host without one answers 404 or a page; any other refusal raises, so it cannot pass as none."""
    req = urllib.request.Request(f"https://{host}/sitemap.xml", headers={"User-Agent": "Mozilla/5.0 (page-list)"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            if "xml" not in r.headers.get("content-type", ""):
                return []
            return re.findall(r"<loc>\s*([^<\s]+)", r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return []
        raise


def path_of(url: str) -> str:
    p = urlparse(url).path or "/"
    return p if p == "/" else p.rstrip("/")


def crawl(browser, host: str) -> tuple[list[dict], list[str]]:
    page = browser.new_page()
    base = f"https://{host}/"
    queue = [path_of(u) for u in sitemap(host) if urlparse(u).netloc == host]
    capped = not queue
    queue = list(dict.fromkeys(["/"] + queue))
    seen, routes, bad = set(), [], []
    while queue:
        path = queue.pop(0)
        if path in seen or (capped and len(seen) >= MAX_ROUTES):
            if path not in seen:
                bad.append(f"{host}: more than {MAX_ROUTES} routes; the crawl stopped")
                break
            continue
        seen.add(path)
        try:
            resp = page.goto(urljoin(base, path), wait_until="domcontentloaded", timeout=90000)
            page.wait_for_timeout(1500 if not capped else 6000)
        except Exception as e:  # noqa: BLE001 -- any navigation failure is this route's finding
            if "Download is starting" in str(e):
                continue  # a file, not a page
            bad.append(f"{host}{path}: {type(e).__name__}")
            continue
        if resp is None or resp.status >= 400:
            if path == "/" or not capped:
                bad.append(f"{host}{path}: HTTP {resp.status if resp else 'none'}")
            continue
        if urlparse(page.url).netloc != host:
            bad.append(f"{host}{path}: redirects to {urlparse(page.url).netloc}")
            continue
        landed = path_of(page.url)
        if landed != path and landed in seen:
            continue
        seen.add(landed)
        has = lambda sel: page.evaluate("s => document.querySelectorAll(s).length", sel) > 0  # noqa: E731
        routes.append({"path": landed, "chart_titles": [s for s in CHART if has(s)],
                       "verdicts": [s for s in VERDICT if has(s)]})
        if capped:
            for href in page.evaluate("() => [...document.querySelectorAll('a[href]')].map(a => a.href)"):
                u = urldefrag(href)[0]
                if urlparse(u).netloc == host and not SKIP.search(urlparse(u).path) and path_of(u) not in seen:
                    queue.append(path_of(u))
    page.close()
    return sorted(routes, key=lambda r: r["path"]), bad


HEAD = ("# The name-scan's page population. Built from the deployed routes by scripts/build_published_pages.py;\n"
        "# do not hand-edit. `r7`: renders retailer-attributed deductions, chargebacks or discrepancies.\n"
        "# `published_rule`: the page's subject is that retailer's own published requirement; name -> its source.\n"
        "# `unsourced_disclosed`: no source to name; passes only while the page shows the disclosure. A ceiling.\n")


def apply_rules(entries: list[dict]) -> list[str]:
    """Write PUBLISHED_RULE and UNSOURCED onto the routes. Returns the rules that match no route."""
    left, unsourced = dict(PUBLISHED_RULE), dict(UNSOURCED)
    for e in entries:
        for h in e.get("hosts", []):
            for r in h["routes"]:
                r.pop("published_rule", None)
                rule = left.pop((h["host"], r["path"]), None)
                if rule:
                    r["published_rule"] = dict(rule)
                r.pop("unsourced_disclosed", None)
                names = unsourced.pop((h["host"], r["path"]), None)
                if names:
                    r["unsourced_disclosed"] = {"source": "none", "names": list(names)}
    return ([f"{h}{p}: a published-rule page that no route serves" for h, p in left]
            + [f"{h}{p}: an unsourced, disclosed page that no route serves" for h, p in unsourced])


def write(entries: list[dict], out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(HEAD + yaml.safe_dump({"pages": entries}, sort_keys=False, width=110), encoding="utf-8", newline="\n")


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--only", nargs="*")
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--read-map", type=Path, default=READ_MAP)
    p.add_argument("--rules-only", action="store_true", help="rewrite published_rule on the existing file; no crawl")
    args = p.parse_args(argv)
    if args.rules_only:
        entries = yaml.safe_load(args.out.read_text(encoding="utf-8"))["pages"]
        bad = apply_rules(entries)
        write(entries, args.out)
        print("\n".join([f"{len(bad)} finding(s)"] + bad))
        return 1 if bad else 0
    from playwright.sync_api import sync_playwright

    text = args.read_map.read_text(encoding="utf-8")
    listed = parse_list(text)
    rows, _ = parse_table(text)
    if set(listed) != set(HOSTS):
        print(f"HOSTS and the read map differ: {sorted(set(listed) ^ set(HOSTS))}", file=sys.stderr)
        return 2
    reads = {}
    for r in rows:
        reads.setdefault(r["repo"], set()).add(r["read"])
    entries, bad = [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for repo in sorted(listed):
            if args.only and repo not in args.only:
                continue
            e = {"repo": repo, "class": listed[repo],
                 "r7": repo in LABELS_ERROR or any(R7_READS.search(x) for x in reads.get(repo, ()))}
            if not HOSTS[repo]:
                e["no_page"] = NO_PAGE[repo]
            else:
                e["hosts"] = []
                for host in HOSTS[repo]:
                    routes, b = crawl(browser, host)
                    bad += b
                    if not routes:
                        bad.append(f"{host}: no route answered")
                    e["hosts"].append({"host": host, "routes": routes})
                    print(f"{repo}: {host}: {len(routes)} route(s)", flush=True)
            entries.append(e)
        browser.close()
    if not args.only:
        bad += apply_rules(entries)
    write(entries, args.out)
    print(f"{len(bad)} finding(s)")
    for b in bad:
        print(f"  {b}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
