"""The name-scan suite (plan U7): `tests/name_scan.py`'s wrapper. PYTEST_DONT_REWRITE

The planted fixtures run in the fast tier. `pages` tests render the fleet's live pages with Playwright
(tests/requirements-acceptance.txt); CI's fast tier leaves them out. No fixture holds a real competitor: they use the
canary, which the blocklist marks `test`.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

import name_scan as ns
from build_competitor_blocklist import CANARY

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "name_scan"


@pytest.fixture(scope="module")
def block():
    return ns.Blocklist()


def html(name):
    return (FIX / name).read_text(encoding="utf-8")


# ---------------------------------------------------------------- headline arm
def test_a_retailer_name_in_an_h2_fails():
    assert ns.headline_hits(html("headline_violation.html")) == [("h2", "Walmart")]


def test_the_same_name_in_a_table_cell_passes():
    page = html("table_cell_allowed.html")
    assert "Walmart" in ns.elements(page)[1]
    assert ns.headline_hits(page) == []


@pytest.mark.parametrize("snippet,surface", [
    ("<title>Kroger</title>", "title"), ("<h1>Kroger</h1>", "h1"), ("<h3>Kroger</h3>", "h3"),
    ("<h2><span>Whole <b>Foods</b></span></h2>", "h2"), ("<figcaption>KGR</figcaption>", "figcaption"),
    ('<meta property="og:title" content="Costco">', "meta og:title"),
    ('<meta name="description" content="UNFI"/>', "meta description"),
    ('<svg><text data-scan="chart-title">Sprouts</text></svg>', "chart-title"),
    ('<div data-scan="verdict">Amazon</div>', "verdict"),
    ('<h2 data-scan="h2 verdict">Amazon</h2>', "verdict"),
    ("<h1>Kroger", "h1"),
])
def test_every_listed_surface_fires(snippet, surface):
    assert surface in [s for s, _ in ns.headline_hits(snippet)]


@pytest.mark.parametrize("snippet", [
    "<p>Walmart</p>", "<td>Walmart</td>", "<h4>Walmart</h4>", "<h2>national retailer</h2>", "<h2>Regional Group</h2>",
    "<h2>Brussels sprouts</h2>", "<h2>Target fill rate</h2>", "<script>var h1 = '<h1>Walmart</h1>'</script>",
])
def test_body_text_banner_types_and_ordinary_words_pass(snippet):
    assert ns.headline_hits(snippet) == []


def test_a_retailer_in_a_counterparty_error_row_fails_and_in_an_ordinary_row_passes():
    assert ns.headline_hits('<table><tr data-scan="r7-row"><td>Walmart</td></tr></table>') == [("r7-row", "Walmart")]
    assert ns.headline_hits("<table><tr><td>Walmart</td></tr></table>") == []


SRC = "https://walmart.example/rule"
RULE = {"Walmart": SRC}
DOC = {"Walmart": {"document": "Deduction Key", "portal": "Supplier Portal", "read": "December 2, 2026"}}
READ = "<p>Deduction Key, Supplier Portal, read December 2, 2026.</p>"
CITE = f'<p><a href="{SRC}">the rule</a></p>'


@pytest.mark.parametrize("page,rule,linked,hits", [
    ("<h1>Walmart's deadline</h1>" + CITE, RULE, None, []),                      # subject and citation: passes
    ('<meta name="description" content="Walmart">' + CITE, RULE, None, []),
    ("<h1>Walmart's deadline</h1>", RULE, None, ["Walmart"]),                    # the link is gone
    ("<h1>Walmart and Kroger</h1>" + CITE, RULE, None, ["Kroger"]),              # only the listed retailer
    ("<h1>Walmart took $9 from Cinderhaven</h1>" + CITE, RULE, None, ["Walmart"]),
    ("<h1>Walmart</h1>" + CITE, None, None, ["Walmart"]),                        # not in the class
    ("<h1>Walmart codes</h1>" + READ, DOC, None, []),                            # no public page: the three parts shown
    ("<h1>Walmart codes</h1>" + READ.replace("Deduction Key, ", ""), DOC, None, ["Walmart"]),
    ("<h1>Walmart codes</h1>" + READ.replace("Supplier Portal, ", ""), DOC, None, ["Walmart"]),
    ("<h1>Walmart codes</h1>" + READ.replace("December 2, 2026", "today"), DOC, None, ["Walmart"]),
    ("<h1>Walmart codes</h1>" + READ, {"Walmart": {"document": "Deduction Key", "portal": "", "read": ""}}, None, ["Walmart"]),
    ("<h1>Walmart took $9 from Cinderhaven</h1>" + READ, DOC, None, ["Walmart"]),
    ('<a href="/blog/w"><h3>Walmart rule</h3></a>', None, {"/blog/w": ("Walmart",)}, []),
    ('<h2><a href="/blog/w">Walmart rule</a></h2>', None, {"/blog/w": ("Walmart",)}, []),
    ('<a href="/blog/x"><h3>Walmart rule</h3></a>', None, {"/blog/w": ("Walmart",)}, ["Walmart"]),
    ('<a href="/blog/w">x</a><h3>Walmart rule</h3>', None, {"/blog/w": ("Walmart",)}, ["Walmart"]),
    ('<table><tr data-scan="r7-row"><td>Walmart</td></tr></table>' + CITE, RULE, None, ["Walmart"]),
])
def test_the_published_rule_class(page, rule, linked, hits):
    assert [n for _, n in ns.headline_hits(page, None, rule, linked)] == hits


def test_the_population_carries_the_builders_published_rules():
    from build_published_pages import PUBLISHED_RULE
    got = {(h, r["path"]): r["published_rule"] for _, h, r in ns.routes("ABCD") if r.get("published_rule")}
    assert got == PUBLISHED_RULE and got
    for source in (s for rule in got.values() for s in rule.values()):
        assert source.startswith("https://") if isinstance(source, str) else set(source) == {"document", "portal", "read"}


LINE = "<p>I have not supplied Walmart. Confirm in your supplier portal.</p>"
PART = ("<p>I have not supplied Walmart. This guide is compiled from published supplier guides, each linked where it is "
        "used. Walmart changes its rules, so confirm anything here in Retail Link before acting on it.</p>")
#: Retired 2026-12-12: it claimed experience the author does not have. It passes nothing now.
RETIRED = "<p>Compiled from supplier-side experience; confirm in your supplier portal.</p>"
NEUTRAL = "I have not supplied them. Confirm in your supplier portal."
NOSRC = {"source": "none", "names": ["Walmart"]}


@pytest.mark.parametrize("page,disclosed,hits", [
    ("<h1>Walmart codes</h1>" + LINE, NOSRC, []),
    ("<h1>Walmart codes</h1>" + PART, NOSRC, []),
    ("<h1>Walmart codes</h1>", NOSRC, ["Walmart"]),                                             # the line is gone
    ("<h1>Walmart codes</h1>" + LINE.replace(" Confirm in your supplier portal.", ""), NOSRC, ["Walmart"]),
    ("<h1>Walmart codes</h1>" + RETIRED, NOSRC, ["Walmart"]),                                   # the retired line
    ("<h1>Walmart codes</h1><p>Confirm in your supplier portal.</p>", NOSRC, ["Walmart"]),     # no "I have not supplied"
    ("<h1>Walmart codes</h1><script>" + LINE[3:-4] + "</script>", NOSRC, ["Walmart"]),          # not visible
    ('<meta name="description" content="' + NEUTRAL + '"><h1>Walmart</h1>', NOSRC, ["Walmart"]),  # not visible
    ("<h1>Walmart codes</h1>" + LINE, None, ["Walmart"]),                                       # not in the class
    ("<h1>Walmart and Kroger</h1>" + LINE, NOSRC, ["Kroger"]),
    ("<h1>Walmart took $9 from Cinderhaven</h1>" + LINE, NOSRC, ["Walmart"]),
    ('<table><tr data-scan="r7-row"><td>Walmart</td></tr></table>' + LINE, NOSRC, ["Walmart"]),
])
def test_the_unsourced_disclosed_class(page, disclosed, hits):
    assert [n for _, n in ns.headline_hits(page, None, None, None, disclosed)] == hits


#: The six pages the class opened with (owner, 2026-12-02). Never add one; a page leaves only by gaining a source.
CEILING = {
    "/blog/walmart-deduction-codes-explained": {"Walmart"},
    "/blog/kroger-deduction-codes-explained": {"Kroger"},
    "/blog/unfi-deduction-codes-explained": {"UNFI"},
    "/blog/kehe-deductions-explained": {"KeHE"},
    "/blog/unfi-vs-kehe-item-data-requirements-comparison": {"UNFI", "KeHE"},
    "/deductions/codes": {"Walmart", "Kroger", "UNFI", "KeHE"},
}


def ceiling_breaches(listed: dict, sourced: dict) -> list[str]:
    out = [f"{p}: joined" for p in listed if p not in CEILING]
    out += [f"{p}: a name joined" for p in listed if p in CEILING and not set(listed[p]) <= CEILING[p]]
    out += [f"{p}: in both classes" for p in listed if p in sourced]
    for p, names in CEILING.items():
        if names - set(listed.get(p, ())) - set(sourced.get(p, ())):
            out.append(f"{p}: a name left without a source")
    return out


def test_the_unsourced_disclosed_list_only_shrinks_to_a_source():
    routes = [r for _, _, r in ns.routes("ABCD")]
    listed = {r["path"]: r["unsourced_disclosed"]["names"] for r in routes if r.get("unsourced_disclosed")}
    sourced = {r["path"]: r["published_rule"] for r in routes if r.get("published_rule")}
    assert ceiling_breaches(listed, sourced) == []
    assert all(r["unsourced_disclosed"]["source"] == "none" for r in routes if r.get("unsourced_disclosed"))
    p = "/blog/unfi-deduction-codes-explained"
    less = {k: v for k, v in listed.items() if k != p}
    assert ceiling_breaches(less, {**sourced, p: {"UNFI": SRC}}) == []                   # it gained a source
    assert ceiling_breaches(less, sourced) == [f"{p}: a name left without a source"]
    assert ceiling_breaches({**listed, "/blog/new": ["Walmart"]}, sourced) == ["/blog/new: joined"]
    assert ceiling_breaches({**listed, p: ["UNFI", "Kroger"]}, sourced) == [f"{p}: a name joined"]
    assert ceiling_breaches(listed, {**sourced, p: {"UNFI": SRC}}) == [f"{p}: in both classes"]


def test_the_population_carries_the_builders_unsourced_pages():
    from build_published_pages import UNSOURCED
    got = {(h, r["path"]): r["unsourced_disclosed"]["names"] for _, h, r in ns.routes("ABCD") if r.get("unsourced_disclosed")}
    assert got == UNSOURCED


@pytest.mark.pages
def test_every_unsourced_page_still_carries_its_disclosure():
    """A rewrite that drops the disclosure fails here by page, not as a wall of headline findings (owner, 2026-12-12).
    lailara-website's src/lib/unsourced-disclosed.test.ts holds the same line before deploy."""
    from playwright.sync_api import sync_playwright
    lost = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        for repo, host, route in ns.routes("ABCD"):
            if route.get("unsourced_disclosed"):
                r = ns._read(ns.render(page, host, route, 1500))
                if not ns.DISCLOSED.search(" ".join(" ".join(r.words).split())):
                    lost.append(f"{repo} {host}{route['path']}")
        browser.close()
    assert lost == [], "lost the disclosure: " + "; ".join(lost)


def test_the_disclosure_is_read_from_visible_text_only():
    page = "<h1>Walmart codes</h1><script>" + LINE[3:-4] + "</script>"
    r = ns._read(page)
    assert not ns.DISCLOSED.search(" ".join(" ".join(r.words).split()))


# ---------------------------------------------------------------- competitor arm
def test_the_canary_fails_in_a_page_a_row_and_a_message(block):
    assert block.hit(f"<h1>{CANARY}</h1>") and block.hit(f"Sauce by {CANARY.upper()}, 12 oz")
    assert not block.hit(f"Sauce by {CANARY}", canary=False)


def test_an_anonymized_competitor_and_a_longer_word_pass(block):
    assert not block.hit("Competitor C, national retailer") and not block.hit("zzcanaryx testbrand")


def test_the_canary_in_a_commit_message_is_found(block, tmp_path):
    def git(*a):
        return subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", *a],
                              capture_output=True, text=True, check=True).stdout.strip()
    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", f"old {CANARY}")
    base = git("rev-parse", "HEAD")
    git("commit", "-q", "--allow-empty", "-m", "clean")
    assert ns.message_hits(block, tmp_path, base, canary=True) == []
    git("commit", "-q", "--allow-empty", "-m", f"names {CANARY}")
    assert ns.message_hits(block, tmp_path, base, canary=True) == [git("rev-parse", "HEAD")[:12]]


def test_the_blocklist_holds_real_entries_and_one_canary(block):
    assert block.real and block._hash(CANARY) in block.test


def test_no_tracked_file_names_a_competitor(block):
    bad = ns.tree_hits(block)
    assert bad == [], f"a blocklisted brand at: {bad}"


def test_no_commit_message_names_a_competitor(block):
    bad = ns.message_hits(block)
    assert bad == [], f"a blocklisted brand in: {bad}"


# ---------------------------------------------------------------- the population
def test_every_route_declares_its_selectors():
    seen = list(ns.routes("ABCD"))
    assert seen, "no published route"
    bad = [f"{h}{r['path']}" for _, h, r in seen if not {"path", "chart_titles", "verdicts"} <= set(r)]
    assert bad == []


def test_a_repo_has_pages_or_says_why_not():
    bad = [e["repo"] for e in ns.population()
           if not (e.get("no_page") or (e.get("hosts") and all(h["routes"] for h in e["hosts"])))]
    assert bad == []


def test_a_missing_population_says_not_yet_generated(tmp_path):
    with pytest.raises(FileNotFoundError, match="not yet generated"):
        ns.population(tmp_path / "published_pages.yml")


# ---------------------------------------------------------------- people
def test_a_person_value_outside_the_declared_form_is_counted():
    form = ns.PERSON_COLUMNS[("raw", "shopify_orders", "email")]
    good = ["0123456789ab@mail.example", f"0123456789ab@{ns.DTC_SHOPS[0]}.example"]
    assert ns.person_hits(good, form) == 0
    for bad in ("ana.lee7@gmail.com", "ana.lee@mail.example", "0123456789ab@gmail.com", "0123456789ab@some-shop.example", "", None):
        assert ns.person_hits([*good, bad], form) == 1, bad


def test_the_shop_names_are_invented_and_off_the_blocklist(block):
    assert len(set(ns.DTC_SHOPS)) == len(ns.DTC_SHOPS) and not any(block.hit(s.replace("-", " ")) for s in ns.DTC_SHOPS)


# ---------------------------------------------------------------- the live pages
@pytest.mark.pages
@pytest.mark.parametrize("classes", ["AB", "CD"])
def test_no_live_page_names_a_retailer_in_a_headline_or_a_competitor_anywhere(block, classes):
    """Class A and B go green on U19's static fixes and U12's rendering; C in U22 (plan U7's table)."""
    bad, failed = ns.scan_pages(classes, block)
    assert failed == [], "not read: " + "; ".join(failed)
    assert bad == [], f"{len(bad)} finding(s):\n" + "\n".join(bad)


@pytest.mark.pages
def test_a_headline_drawn_at_runtime_is_read():
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        page.set_content(html("drawn_at_runtime.html"))
        page.evaluate(ns.MARK_JS, [[".gtitle"], "chart-title"])
        got = ns.headline_hits(page.content())
        browser.close()
    assert sorted(got) == [("chart-title", "Costco"), ("h2", "Kroger")]


# ---------------------------------------------------------------- the generated data (the final world)
@pytest.mark.db
@pytest.mark.world("final")
def test_no_generated_table_names_a_competitor(db, block):
    bad = ns.data_hits(db, block)
    assert bad == [], f"a blocklisted brand in: {bad}"


@pytest.mark.db
@pytest.mark.world("final")
@pytest.mark.parametrize("column", sorted(ns.PERSON_COLUMNS), ids=".".join)
def test_every_person_shaped_value_is_generator_made(db, column):
    s, t, c = column
    with db.cursor() as cur:
        cur.execute(f"select {c} from {s}.{t}")
        values = [v for (v,) in cur.fetchall()]
    assert values, f"{s}.{t} is not yet generated"
    assert ns.person_hits(values, ns.PERSON_COLUMNS[column]) == 0


@pytest.mark.db
@pytest.mark.world("final")
def test_what_the_name_scan_reads_is_named_until_it_lands(db):
    """Red by design (platform DECISIONS 2026-12-01)."""
    assert ns.OWED == (), "awaiting: " + "; ".join(ns.OWED)
