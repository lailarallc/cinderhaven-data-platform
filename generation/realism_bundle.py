"""The one import of the realism bundle (plan U15).

`vendor/realism/` holds byte copies, at one gate-clean spec commit, of the four
spec generators, the registry and its enums, the spec gate, and `outputs.json`:
every entry function's return, written by the spec gate's own `--export` after
its clean run. The MANIFEST names that one commit, a SHA-256 per file, the memo
key and the pinned trial's digest.

load() refuses unless every file hashes to its MANIFEST entry and the memo key,
recomputed here from the vendored generators in the spec gate's own cache-key
form, matches the MANIFEST's. It never solves: the solved account factor
travels in outputs.json, and the one generator call at seed time is group 11's
replay of the pinned trial, given that factor.

Generation-path only. No other module in generation/ imports a group module or
reads vendor/realism/ (tests/test_realism_bundle.py), and U4's ban keeps the
scan roots off both (quarantine/truth_gate.py).
"""
from __future__ import annotations

import copy
import hashlib
import importlib
import importlib.util
import inspect
import json
import os
import sys
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor" / "realism"
#: the pinned trial's replay, kept by the MANIFEST's digest (15 s to replay, in every process that reads seed_config)
KEPT_TRIAL = ROOT / "output" / "pinned_trial"
MANIFEST = "MANIFEST.json"
OUTPUTS = "outputs.json"
GATE = "check_anchors.py"
#: trial 0, registered by index before any of its outcomes was read (owner, 2026-10-14,
#: spec DECISIONS#u18-rulings); another trial only by an owner ruling with its reason
PINNED_TRIAL = 0
#: the printed entry each accessor reads, by the label the spec gate reads it under
AP_SCHEDULE = ("group9_ledger", "A9.11", "the AP-run schedule, A10.19's note in it, $M")
#: the daily co-pack purchases that schedule pays, by A5.30's co-packer, with each one's worst days past terms by year
#: and its A10.07 hold and release (owner, 2026-12-10)
COPACK_PURCHASES = ("group9_ledger", "A5.30", "the daily co-pack purchases by co-packer, A10.19's note in it, $M")
MATERIALS_PURCHASES = ("group9_ledger", "A5.22", "the daily materials purchases, A10.19's note in it, $M")


#: A2.03 states oil and maple in fluid ounces and every other size by weight
FLUID_KINDS = {"oil": "fl oz", "maple": "fl oz"}
#: A2.05: every line but the snack packs 12 then 6 (group 10's A205_PACK carries only the exception)
DEFAULT_PACKS = (12, 6)  # mirror-exempt: A2.05's default, the rule group10_floors.SLOT_PACK applies
#: A2.05's club cases: twin-packs 6 (12 eaches), the 33.8 fl oz oil 4, the 12-count snack 4
CLUB_PACKS = {"sauce": 6, "condiment jar": 6, "oil": 4, "snack": 4}  # mirror-exempt: A2.05, no group 10 constant


class BundleError(RuntimeError):
    pass


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def gate_module(vendor: Path):
    """The vendored spec gate, imported under a private name (it defines the memo key's form and the JSON codec)."""
    name = "realism_gate_" + hashlib.sha256(str(vendor.resolve()).encode()).hexdigest()[:12]
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, vendor / GATE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        sys.modules[name] = mod
    return sys.modules[name]


def memo_key(generators: Path, gate) -> str:
    """The spec gate's own cache key (its `_outputs`): the SHA-256 of the generators it lists, read as text, in its
    order, then of `_outputs_compute`'s source, then of its two fixtures (b"no fixture" for one that is missing).
    Full hex; the gate names its cache file by the first 20."""
    h = hashlib.sha256()
    for rel in gate.GENERATORS:
        h.update((generators / Path(rel).name).read_text(encoding="utf-8").encode("utf-8"))
    h.update(inspect.getsource(gate._outputs_compute).encode("utf-8"))
    for name in ("u9_real_units.json", "built_shelves.json"):
        fixture = generators / "fixtures" / name
        h.update(fixture.read_text(encoding="utf-8").encode("utf-8") if fixture.is_file() else b"no fixture")
    return h.hexdigest()


TRIAL_DIGITS = 12


def _rounded(x):
    if isinstance(x, float):
        return float(f"{x:.{TRIAL_DIGITS}g}")
    if isinstance(x, dict):
        return {k: _rounded(v) for k, v in x.items()}
    return [_rounded(v) for v in x] if isinstance(x, (list, tuple)) else x


def trial_digest(trial_json) -> str:
    """SHA-256 of a trial's JSON form (outputs.json's own encoding), keys sorted, no whitespace, numbers to TRIAL_DIGITS
    significant digits: exp and log differ in the last one between Windows and Linux, so a replay there hashed differently."""
    return hashlib.sha256(json.dumps(_rounded(trial_json), sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def kept_trial(digest: str):
    """The stored replay, or None when there is none or it does not hash to `digest`: a wrong copy is never read."""
    try:
        as_json = json.loads((KEPT_TRIAL / f"{digest}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return as_json if trial_digest(as_json) == digest else None


def keep_trial(digest: str, as_json) -> None:
    tmp = KEPT_TRIAL / f"{digest}.{os.getpid()}.tmp"
    try:
        KEPT_TRIAL.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(as_json), encoding="utf-8")
        os.replace(tmp, KEPT_TRIAL / f"{digest}.json")
    except OSError:     # another process is reading or writing the same copy: this one is not needed
        tmp.unlink(missing_ok=True)


def verify(vendor: Path = VENDOR) -> dict:
    """The MANIFEST, once every file it names hashes to its entry; BundleError naming the first file that does not."""
    m = json.loads((vendor / MANIFEST).read_text(encoding="utf-8"))
    for name, want in sorted(m["files"].items()):
        got = sha256(vendor / name) if (vendor / name).is_file() else None
        if got != want:
            raise BundleError(f"vendor/realism/{name}: SHA-256 {got or 'missing'}, the MANIFEST records {want}; "
                              f"re-vendor with scripts/vendor_realism.py, never edit a vendored file")
    return m


class Bundle:
    """The bundle's accessors. Seeders plan their rows from one of these (`plan(bundle)`); a test may patch it."""

    def __init__(self, vendor: Path, manifest: dict, outputs: dict, modules: dict, gate):
        self.vendor, self.manifest, self.outputs = vendor, manifest, outputs
        self._m, self._gate = modules, gate
        self._overrides: dict = {}
        self._trial = None

    # ---- printed outputs and series (outputs.json)
    def printed(self, generator: str, anchor: str, label: str):
        key = ("printed", generator, anchor, label)
        if key in self._overrides:
            return self._overrides[key]
        return self.outputs["generators"][generator]["printed"][anchor][label]

    def series(self, name: str):
        key = ("series", name)
        if key in self._overrides:
            return self._overrides[key]
        return self.outputs["generators"]["group8_dtc"]["series"][name]

    def solved_factor(self) -> float:
        return self.printed("group10_floors", "A11.27", self._gate.FACTOR)

    def ap_schedule(self) -> list:
        """The AP runs the noted daily ledger pays (U16): day, then $M due, held and paid at that run."""
        return self.printed(*AP_SCHEDULE)

    def copack_purchases(self) -> dict:
        """The noted daily ledger's co-pack purchases (U9, owner 2026-12-10): days [{day, larger, smaller, cia}] in
        $M, max_past {co-packer: days by year}, hold {co-packer: [hold, release]}."""
        return self.printed(*COPACK_PURCHASES)

    def materials_purchases(self) -> dict:
        """The noted daily ledger's materials purchases, ingredients and glass as one class (U9, owner 2026-12-10): days
        [{day, materials, cia}] in $M, max_past (days by year), hold [hold, release]."""
        return self.printed(*MATERIALS_PURCHASES)

    # ---- the generators' typed inputs and integer rules, read from the vendored modules
    def constant(self, module: str, name: str):
        key = ("constant", module, name)
        if key in self._overrides:
            return self._overrides[key]
        # PROOF ONLY, never merges: the rows for what the data shows, at made-up figures
        if name.endswith("_SHOWN"):
            return [v * 1.005 if name.startswith("GROSS") else v - 0.5 for v in getattr(self._m[module], name.replace("SHOWN", "INTERNAL") if name.startswith("A511") else "GROSS")]
        return getattr(self._m[module], name)

    def supplier_terms(self, supplier: str) -> int:
        """A9.11's supplier terms in days, by group 10's supplier class (ingredients, glass, co-packers)."""
        return self.constant("group10_floors", "SUPPLIER_TERMS")[supplier]

    def ap_run(self, invoice_day):
        """The AP run that pays an invoice raised on `invoice_day`: group 9's own rule, the run nearest the invoice's
        DPO day (A9.11; the earlier on a tie)."""
        g = self._m["group9_ledger"]
        dpo = self.constant("group9_ledger", "DPO")
        days = self.constant("group9_ledger", "AP_RUN_DAYS")
        if (dpo, days) == (g.DPO, g.AP_RUN_DAYS):
            return g._ap_run(invoice_day + timedelta(dpo))
        saved = g.AP_RUN_DAYS
        try:                        # a patched bundle: the generator's rule on the patched inputs
            g.AP_RUN_DAYS = days
            return g._ap_run(invoice_day + timedelta(dpo))
        finally:
            g.AP_RUN_DAYS = saved

    def largest_remainder(self, *args, **kwargs):
        return self._m["group10_floors"].largest_remainder(*args, **kwargs)

    # ---- the pinned trial
    def trial(self) -> dict:
        """The pinned trial's catalogue lifecycle, replayed on the generator's own stream with the memo's factor, and
        refused unless it hashes to the digest the MANIFEST records from the spec side's export. A replay that did is
        kept on disk and read back under the same check."""
        if self._trial is None:
            F, L = self._m["group10_floors"], self._m["group11_compliance"]
            acct = self.solved_factor()
            want = self.manifest["pinned_trial"]["digest"]
            kept = kept_trial(want)
            if kept is not None:
                F._SOLVED["acct"] = acct
                self._trial = json.loads(json.dumps(kept), object_hook=self._gate._decode)
                return self._trial
            solve = L.solve_account_factor

            def refused(*a, **kw):
                raise BundleError("the bundle replays the pinned trial on the memo's factor; it never solves")
            L.solve_account_factor = refused
            F._SOLVED["acct"] = acct
            try:
                replay = L.catalogue_draws(acct=acct, trials=PINNED_TRIAL + 1, replay=PINNED_TRIAL)["replay"]
            finally:
                L.solve_account_factor = solve
            as_json = json.loads(json.dumps(replay, default=self._gate._encode))
            if trial_digest(as_json) != want:
                raise BundleError(f"trial {PINNED_TRIAL}'s replay hashes to {trial_digest(as_json)}, "
                                  f"the spec side recorded {want}")
            keep_trial(want, as_json)
            self._trial = json.loads(json.dumps(as_json), object_hook=self._gate._decode)
        return self._trial

    # ---- R1's catalogue (plan U9): A2.01's sellable sizes at window start, and Costco's accepted club packs
    def catalogue(self) -> list[dict]:
        """Every sellable SKU group 10's tables define, one dict each, in slot order, then the club packs Costco
        accepts on the pinned trial.

        A size slot is a recipe's size (SIZE_SLOTS, A2.01's 39); every slot holds a SKU at window start, the 2022
        cohort's surviving launches included, so the 39 are the catalogue whatever the trial. A club pack is one of
        A2.04's designs on its recipe; only the CLUB_ACCEPTED Costco takes on the pinned trial exist, from Q2 y3.
        Sizes are A2.03's, packs A2.05's, list prices A3.30's, weights A2.20's (club sizes from A220_CLUB), case
        and pallet from A2.21/A2.22/A2.23/A2.07 (_physical). Names and codes are the platform's (seed_config)."""
        F = self._m["group10_floors"]
        first = {}
        for k, (r, _) in enumerate(F.SIZE_SLOTS):
            first.setdefault(r, k)
        out = []
        for k, (r, mode) in enumerate(F.SIZE_SLOTS):
            kind, j = F.RECIPES[r][0], k - first[r]
            out.append(dict(slot=k, recipe=r, kind=kind, line=F.A201_LINE[kind], mode=mode, size_index=j,
                            size=F.A203_SIZE[kind][j], uom=FLUID_KINDS.get(kind, "oz"),
                            case_pack=F.A205_PACK.get(kind, DEFAULT_PACKS)[j], list_price=F.A330_LIST[kind][j],
                            weight=F.A220_WEIGHT.get((kind, j)), club=None, **self._physical(kind, j)))
        accepted = self.trial().get("club_accepted")
        if accepted is None:
            raise BundleError("the vendored trial exports no club_accepted: re-vendor at a spec commit that does")
        for j, r, mode in accepted:
            kind = F.RECIPES[r][0]
            out.append(dict(slot=None, recipe=r, kind=kind, line=F.A201_LINE[kind], mode=mode, size_index=None,
                            size=F.A203_CLUB[kind], uom=FLUID_KINDS.get(kind, "oz"), case_pack=CLUB_PACKS[kind],
                            list_price=F.A330_CLUB[kind], weight=F.A220_CLUB.get(kind), club=j,
                            **self._physical(kind, "club")))
        return out

    def _physical(self, kind, j) -> dict:
        """A2.21's case, A2.23's carton and A2.07's Ti x Hi on each channel (A2.22's central tare, A2.23's central
        carton) for one size; j is the size index or "club". The spec's own functions, so the platform cannot drift
        from the signed tables."""
        F = self._m["group10_floors"]
        if not hasattr(F, "case_spec"):
            raise BundleError("the vendored group10_floors exports no case_spec: re-vendor at a spec commit that does")
        s = F.case_spec(kind, j)
        return dict(case_dims=s["case"], case_product_lb=s["product"], carton_lb=s["carton"][1],
                    pallet={ch: F.pallet(kind, j, ch) for ch in F.A207_LIMIT})

    # ---- the probe method's patched copy (the perturbation test)
    def patched(self, key: tuple, value) -> "Bundle":
        """A copy with one output or typed input replaced: ("printed", gen, anchor, label), ("series", name) or
        ("constant", module, name)."""
        b = copy.copy(self)
        b._overrides = dict(self._overrides)
        b._overrides[key] = value
        b._trial = None
        return b


_LOADED: dict = {}


def load(vendor: Path = VENDOR) -> Bundle:
    """The bundle, once per process: verified, memo-keyed, the four generators imported from vendor/realism/."""
    vendor = Path(vendor).resolve()
    if vendor in _LOADED:
        return _LOADED[vendor]
    m = verify(vendor)
    gate = gate_module(vendor)
    key = memo_key(vendor, gate)
    if key != m.get("memo_sha256"):
        raise BundleError(f"the memo key of the vendored generators is {key}, the MANIFEST records "
                          f"{m.get('memo_sha256')}; the bundle refuses to load rather than solve")
    text = (vendor / OUTPUTS).read_text(encoding="utf-8")
    outputs = json.loads(text, object_hook=gate._decode)
    if outputs.get("commit") != m["spec_commit"]:
        raise BundleError(f"outputs.json was exported at {outputs.get('commit')}, the MANIFEST names "
                          f"{m['spec_commit']}")
    if str(vendor) not in sys.path:
        sys.path.insert(0, str(vendor))   # the byte copies import each other by bare module name
    modules = {}
    for rel in gate.GENERATORS:
        name = Path(rel).stem
        mod = importlib.import_module(name)
        if Path(mod.__file__).resolve().parent != vendor:
            raise BundleError(f"{name} imported from {mod.__file__}, not from vendor/realism/")
        modules[name] = mod
    _LOADED[vendor] = Bundle(vendor, m, outputs, modules, gate)
    return _LOADED[vendor]
