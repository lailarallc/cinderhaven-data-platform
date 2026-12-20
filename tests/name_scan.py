"""The name-scan (spec:03 §Acceptance suites, spec:01's naming rule, R13; plan U7). PYTEST_DONT_REWRITE

Four arms:
- headline: no real retailer, distributor or marketplace name on a headline surface of a published page. The surfaces
  are SURFACES plus the chart-title and verdict selectors each route declares. The same name in a table cell or body
  text passes. One allowed class (owner, 2026-12-02, spec:DECISIONS.md#u19-start): a published-rule page, whose subject
  is a named retailer's own published requirement and which cites that retailer's source. Its route lists each allowed
  name with the source (`published_rule`): a URL, or where no public page exists {document, portal, read}. The name
  passes on that page only while the page carries the link, or shows all three in its text, and passes on another page
  only in a headline that links to that page. A headline that also says Cinderhaven never passes.
  A second allowed class, "unsourced, disclosed" (owner, 2026-12-02; corrected 2026-12-12): a page about a real retailer's
  own rules that can name no source of that retailer's own. Its route lists the names with `source: none`
  (`unsourced_disclosed`), and they pass only while the page shows the disclosure (DISCLOSED). The list is a ceiling (test_name_scan.py): a page leaves it by
  gaining a source, and none joins.
- r7: no such name in any cell of a row that blames a counterparty (R7's retailer-initiated rows; `r7_rows` selectors).
- competitor: no blocklisted brand, found by hashing word runs, in a page, a tracked file, a commit message or a table.
- people: every value in a person-shaped column is in the generator's declared form.

`elements` reads HTML that has already been rendered. A browser marks the route's selectors with `data-scan` first
(`render`), so the planted fixtures, which carry the mark themselves, test the same reader without a browser.

This suite reads no truth, and it prints no blocklisted name: a finding says where, never what.
"""
from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

import yaml

from build_competitor_blocklist import norm, plain, salted
from seed_config import DTC_SHOPS

ROOT = Path(__file__).resolve().parents[1]
BLOCKLIST = ROOT / "tests" / "acceptance" / "competitor_blocklist.json"
POPULATION = ROOT / "tests" / "fixtures" / "name_scan" / "published_pages.yml"
LABELS = ROOT / "reference" / "retailer_display_labels.json"

#: The headline surfaces, enumerated: a surface not here is unchecked, so this list is the contract.
TAGS = ("title", "h1", "h2", "h3", "figcaption")
META = ("og:title", "og:description", "og:image:alt", "og:site_name", "twitter:title", "twitter:description",
        "twitter:image:alt", "description")
MARKS = ("chart-title", "verdict")        # put on by `render`, from the route's own selectors
R7_MARK = "r7-row"
SURFACES = TAGS + tuple(f"meta {m}" for m in META) + MARKS
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
#: Not in the label map: marketplaces, whose banner type is `marketplace` (R13).
MARKETPLACES = ("Amazon",)
#: Commit messages are scanned after this commit: a name in an older message cannot leave without rewriting history.
BASE_COMMIT = "0601ce8c1f4a05c96fd1a388ace157e3e3db7668"
#: The registry's sourcing trail, where a company may be named as the source of a figure (comparables-keep-their-names).
SOURCING = ("vendor/realism/anchors.yml",)
#: The scan's own machinery: the builder and the suite, which carry the canary.
OWN = ("scripts/build_competitor_blocklist.py", "tests/name_scan.py", "tests/acceptance/test_name_scan.py")
#: Text columns of generated data where a brand or a company would sit, by schema.
DATA_SCHEMAS = ("raw", "costing", "copack")
#: A customer's address (01:44's hashed emails; ruled by the reviewer, 2026-12-19, for owner review): 12 hex characters of
#: a hash of the generator's customer number, at a reserved domain, or at a shop's on the generator's own list.
EMAIL = r"[0-9a-f]{12}@(%s)\.example" % "|".join(map(re.escape, ("mail", *DTC_SHOPS)))
#: Person-shaped columns, and the generator's declared form.
PERSON_COLUMNS = {("raw", "shopify_orders", "email"): EMAIL, ("raw", "shopify_subscriptions", "email"): EMAIL}
OWED = (
    "U10: N37's contacts and G4's subscribers, once they hold rows, join PERSON_COLUMNS",
    "U12: the r7_rows selectors of each marked route, once raw.error_events carries counterparty rows",
)


# ---------------------------------------------------------------- names on headline surfaces
def retailer_pattern() -> re.Pattern:
    """Real partner names in the forms pages print. Case-sensitive: 'sprouts' the vegetable is not the retailer."""
    data = json.loads(LABELS.read_text(encoding="utf-8"))
    names = list(MARKETPLACES)
    for grp in ("retailers", "distributors", "other_partners"):
        for k, v in data.get(grp, {}).items():
            if not k.startswith("_") and v["name"] != v["label"]:
                names += [v["name"], v["name"].upper()] + list(v.get("aliases", []))
    names = sorted(set(names), key=len, reverse=True)
    # "Target" alone is an ordinary heading word ("Target fill rate"), so it counts only beside a retail word.
    alt = [re.escape(n) for n in names if n not in ("Target", "TARGET")]
    return re.compile(r"\b(?:%s)\b|\bTarget(?:'s|’s| stores?| Corp\w*)(?!\w)" % "|".join(alt))


@dataclass
class Element:
    surface: str
    text: str
    links: tuple = ()      # hrefs around or inside the element


class _Reader(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.out, self.words, self.svg = [], [], [], 0
        self.hrefs = set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            key = a.get("property") or a.get("name")
            if key in META:
                self.out.append(Element(f"meta {key}", a.get("content") or ""))
            return
        if tag in VOID:
            return
        surface = a.get("data-scan")
        if surface is None and tag in TAGS:
            surface = tag
        around = {h for t, _, _, hs in self.stack if t == "a" for h in hs}
        own = {a["href"]} if tag == "a" and a.get("href") else set()
        self.hrefs |= own
        for _, s, _, hs in self.stack:
            if s:
                hs |= own
        self.stack.append((tag, surface, [], own | (around if surface else set())))

    def handle_startendtag(self, tag, attrs):
        if tag == "meta":
            self.handle_starttag(tag, attrs)

    def handle_endtag(self, tag):
        if tag not in [t for t, _, _, _ in self.stack]:
            return
        while self.stack:
            t, surface, text, links = self.stack.pop()
            if surface:
                for s in surface.split():
                    self.out.append(Element(s, " ".join("".join(text).split()), tuple(sorted(links))))
            if t == tag:
                return

    def handle_data(self, data):
        if any(t in ("script", "style") for t, _, _, _ in self.stack):
            return
        self.words.append(data)
        for _, surface, text, _ in self.stack:
            if surface:
                text.append(data + " ")


def elements(html: str) -> tuple[list[Element], str]:
    """Every headline-surface and R7-row element of rendered HTML, and the page's whole visible text."""
    r = _read(html)
    return r.out, " ".join(" ".join(r.words).split())


def _read(html: str) -> _Reader:
    r = _Reader()
    r.feed(html)
    r.close()
    for _, surface, text, links in r.stack:          # tags left open at the end
        if surface:
            r.out += [Element(s, " ".join("".join(text).split()), tuple(sorted(links))) for s in surface.split()]
    return r


def cites(source, hrefs, text: str) -> bool:
    """The page carries the source: its link, or a document's name, portal and date read, all visible and none blank."""
    if isinstance(source, str):
        return source in hrefs
    return all(str(source.get(k) or "").strip() and str(source[k]) in text for k in ("document", "portal", "read"))


#: The disclosure (owner, 2026-12-12): "I have not supplied X ... confirm in your supplier portal". The portal may be named:
#: "in KeHE's supplier portal", or Walmart's, "in Retail Link". The 2026-12-02 line, "compiled from supplier-side
#: experience", is retired and passes nothing: it claimed experience the author does not have, and the 2026-12-05
#: rewrites were right to drop it.
DISCLOSED = re.compile(r"I have not supplied [^.]{1,80}\..{0,600}?\bconfirm\b[^.]{0,30}?\bin (?:your supplier portal|"
                       r"[\w&]+['’]s supplier portal|Retail Link)", re.I | re.S)


def headline_hits(html: str, pattern: re.Pattern | None = None, rule: dict | None = None,
                  linked: dict | None = None, disclosed: dict | None = None) -> list[tuple[str, str]]:
    """(surface, name) for each real name on a headline surface, or in a counterparty-error row.

    `rule`: this page's published_rule, {name: source}. `linked`: {path: names} of every page in an allowed class.
    `disclosed`: this page's unsourced_disclosed, {source: none, names: [...]}.
    """
    pattern = pattern or retailer_pattern()
    found = []
    r = _read(html)
    text = " ".join(" ".join(r.words).split())
    cited = {n for n, source in (rule or {}).items() if cites(source, r.hrefs, text)}
    if disclosed and DISCLOSED.search(text):
        cited |= set(disclosed["names"])
    for e in r.out:
        if e.surface in SURFACES or e.surface == R7_MARK:
            ok = set()
            if e.surface != R7_MARK and "cinderhaven" not in e.text.lower():
                ok = set(cited)
                for h in e.links:
                    ok |= set((linked or {}).get(h.removeprefix("https://lailarallc.com").rstrip("/"), ()))
            found += [(e.surface, m.group(0)) for m in pattern.finditer(e.text) if m.group(0) not in ok]
    return found


def published_rules(pages=None) -> dict[str, tuple]:
    """{path: allowed names} of every page in an allowed class, for headlines that link to one."""
    return {r["path"]: tuple(r.get("published_rule") or r["unsourced_disclosed"]["names"])
            for _, _, r in routes("ABCD", pages) if r.get("published_rule") or r.get("unsourced_disclosed")}


# ---------------------------------------------------------------- the competitor blocklist
class Blocklist:
    def __init__(self, path: Path = BLOCKLIST):
        d = json.loads(path.read_text(encoding="utf-8"))
        self.salt = d["salt"]
        self.real = frozenset(e["hash"] for e in d["entries"] if not e.get("test"))
        self.test = frozenset(e["hash"] for e in d["entries"] if e.get("test"))
        self._seen: dict[str, str] = {}

    def _hash(self, run: str) -> str:
        if run not in self._seen:
            self._seen[run] = salted(plain(run), self.salt)
        return self._seen[run]

    def hit(self, text: str, canary: bool = True) -> bool:
        """Whether a one-, two- or three-word run of the text is on the list. `canary` False skips the test token."""
        deny = self.real | self.test if canary else self.real
        w = norm(text)
        return any(self._hash(" ".join(w[i:i + n])) in deny for n in (1, 2, 3) for i in range(len(w) - n + 1))


def tree_hits(block: Blocklist, root: Path = ROOT) -> list[str]:
    """Each tracked line that names a blocklisted brand, outside the sourcing trail."""
    files = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True).stdout.decode().split("\0")
    bad = []
    for rel in sorted(f for f in files if f):
        p = root / rel
        if rel in SOURCING or rel in OWN or not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        bad += [f"{rel}:{i}" for i, line in enumerate(text.splitlines(), 1) if block.hit(line, canary=False)]
    return bad


def message_hits(block: Blocklist, root: Path = ROOT, base: str = BASE_COMMIT, canary: bool = False) -> list[str]:
    r = subprocess.run(["git", "-C", str(root), "log", "--format=%H%x00%B%x01", f"{base}..HEAD"], capture_output=True)
    if r.returncode:
        raise RuntimeError(f"cannot read commit messages since {base[:12]}: a shallow checkout hides them")
    out = []
    for entry in r.stdout.decode("utf-8", "replace").split("\x01"):
        if "\0" in entry:
            sha, body = entry.strip().split("\0", 1)
            if block.hit(body, canary=canary):
                out.append(sha[:12])
    return out


# ---------------------------------------------------------------- the page population
def population(path: Path = POPULATION) -> list[dict]:
    if not path.exists():
        raise FileNotFoundError(f"{path.name} not yet generated: run scripts/build_published_pages.py")
    return yaml.safe_load(path.read_text(encoding="utf-8"))["pages"]


def routes(classes: str, pages=None):
    """(repo, host, route) for every published route of the classes."""
    for e in population() if pages is None else pages:
        if e["class"] in classes:
            for h in e.get("hosts", []):
                for r in h["routes"]:
                    yield e["repo"], h["host"], r


MARK_JS = """([selectors, mark]) => { for (const s of selectors) for (const el of document.querySelectorAll(s)) {
  const had = el.getAttribute('data-scan'); const tag = el.tagName.toLowerCase();
  const own = ['title','h1','h2','h3','figcaption'].includes(tag) ? tag : '';
  el.setAttribute('data-scan', [had || own, mark].filter(Boolean).join(' ')); } }"""


def render(page, host: str, route: dict, wait_ms: int = 4000) -> str:
    """The route's DOM after it has drawn, with its declared selectors marked."""
    resp = page.goto(f"https://{host}{route['path']}", wait_until="domcontentloaded", timeout=90000)
    if resp is None or resp.status >= 400:
        raise RuntimeError(f"{host}{route['path']}: HTTP {resp.status if resp else 'none'}")
    page.wait_for_timeout(wait_ms)
    for key, mark in (("chart_titles", "chart-title"), ("verdicts", "verdict"), ("r7_rows", R7_MARK)):
        page.evaluate(MARK_JS, [route.get(key, []), mark])
    return page.content()


def scan_pages(classes: str, block: Blocklist) -> tuple[list[str], list[str]]:
    """(findings, failures to render) over the live pages of the read-map classes."""
    from playwright.sync_api import sync_playwright

    pattern, linked = retailer_pattern(), published_rules()
    bad, failed = [], []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        for repo, host, route in routes(classes):
            where = f"{repo} {host}{route['path']}"
            try:
                html = render(page, host, route, 1500 if repo == "lailara-website" else 4000)
            except Exception as e:  # noqa: BLE001 -- a page that cannot be read is a failure, never a pass
                failed.append(f"{where}: {type(e).__name__}")
                continue
            for surface, name in sorted(set(headline_hits(html, pattern, route.get("published_rule"), linked,
                                                         route.get("unsourced_disclosed")))):
                bad.append(f"{where}: {name} in {surface}")
            found, text = elements(html)
            if any(block.hit(t) for t in [text] + [e.text for e in found]):
                bad.append(f"{where}: a blocklisted brand")
        browser.close()
    return bad, failed


# ---------------------------------------------------------------- generated data
def data_hits(conn, block: Blocklist) -> list[str]:
    """Each text column of the generated schemas holding a blocklisted brand. Distinct values, so one finding a column."""
    out = []
    with conn.cursor() as cur:
        cur.execute("select table_schema, table_name, column_name from information_schema.columns "
                    "where table_schema = any(%s) and data_type in ('text', 'character varying') order by 1, 2, 3",
                    (list(DATA_SCHEMAS),))
        cols = cur.fetchall()
        for s, t, c in cols:
            if c.endswith(("_id", "_number")) or (s, t, c) in PERSON_COLUMNS:
                continue
            cur.execute(f'select distinct "{c}" from "{s}"."{t}" where "{c}" is not null')
            if any(block.hit(v) for (v,) in cur.fetchall()):
                out.append(f"{s}.{t}.{c}")
    if not cols:
        raise RuntimeError("no text column found: the data arm would pass on nothing")
    return out


def person_hits(values, form: str) -> int:
    """How many values are outside the generator's declared form."""
    return sum(1 for v in values if not re.fullmatch(form, v or ""))
