"""U9 R1 step 3d: no two random streams on the generation path share a seed, derived offsets included (plan U9).

Every stream is built by `seed_config.init_rng(<expression>)`. This test finds every call under generation/ by
parsing the source and evaluates its argument in the module's own namespace; a bare parameter resolves to its
function's default, and no argument is init_rng's default. A call it cannot resolve fails the test, so a new stream
cannot slip past it.
"""
from __future__ import annotations

import ast
import collections
import importlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "generation"
sys.path.insert(0, str(GEN))


def _enclosing_defaults(tree: ast.Module) -> dict[ast.Call, dict[str, ast.expr]]:
    """Each init_rng call, with the parameter defaults of the function it sits in. In a comprehension over
    `X.items()`, the value's name maps to the marker ("items", X): the call opens one stream per value of X."""
    out = {}

    def visit(node, defaults):
        if isinstance(node, (ast.DictComp, ast.ListComp, ast.SetComp, ast.GeneratorExp)):
            for gen in node.generators:
                it, tgt = gen.iter, gen.target
                if (isinstance(it, ast.Call) and getattr(it.func, "attr", None) == "items"
                        and isinstance(tgt, ast.Tuple) and isinstance(tgt.elts[1], ast.Name)):
                    defaults = {**defaults, tgt.elts[1].id: ("items", it.func.value)}
        if isinstance(node, ast.FunctionDef):
            a = node.args
            pos = a.posonlyargs + a.args
            d = dict(zip([x.arg for x in pos[len(pos) - len(a.defaults):]], a.defaults))
            d.update({x.arg: v for x, v in zip(a.kwonlyargs, a.kw_defaults) if v is not None})
            defaults = {**defaults, **d}
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "init_rng":
            out[node] = defaults
        for child in ast.iter_child_nodes(node):
            visit(child, defaults)
    visit(tree, {})
    return out


def streams() -> list[tuple[str, int]]:
    """(file:line, seed) for every init_rng call under generation/, init_rng's own definition aside."""
    import seed_config
    out = []
    for path in sorted(GEN.glob("*.py")):
        src = path.read_text(encoding="utf-8")
        if "init_rng(" not in src:
            continue
        env0 = vars(importlib.import_module(path.stem))
        for call, defaults in _enclosing_defaults(ast.parse(src)).items():
            args = call.args or [kw.value for kw in call.keywords]
            if not args:
                out.append((f"{path.name}:{call.lineno}", seed_config.SEED))
                continue
            env = dict(env0)
            many = None
            for name, d in defaults.items():
                if isinstance(d, tuple):
                    many = (name, eval(compile(ast.Expression(d[1]), str(path), "eval"), env))
                else:
                    env[name] = eval(compile(ast.Expression(d), str(path), "eval"), env)
            if many:
                name, table = many
                for key, value in table.items():
                    seed = eval(compile(ast.Expression(args[0]), str(path), "eval"), {**env, name: value})
                    out.append((f"{path.name}:{call.lineno}[{key}]", int(seed)))
            else:
                seed = eval(compile(ast.Expression(args[0]), str(path), "eval"), env)
                out.append((f"{path.name}:{call.lineno}", int(seed)))
    return out


#: The size multipliers: shelf_plan.velocity makes seed_scan_data's own first draws again, to get the same numbers.
SAME_DRAW = {"seed_scan_data.py", "shelf_plan.py"}


def test_every_stream_on_the_generation_path_has_a_seed_of_its_own():
    found = streams()
    assert len(found) > 20, f"found only {len(found)} streams; the scan is not reading generation/"
    by_seed = collections.defaultdict(list)
    for where, seed in found:
        by_seed[seed].append(where)
    shared = {s: w for s, w in by_seed.items() if len(w) > 1 and {x.split(":")[0] for x in w} != SAME_DRAW}
    assert not shared, f"streams sharing a seed: {shared}"


def seed_constants() -> dict[str, int]:
    """{module.NAME: value} of every module-level seed constant under generation/. The run's own seed is no stream's."""
    out = {}
    for path in sorted(GEN.glob("*.py")):
        names = [t.id for node in ast.parse(path.read_text(encoding="utf-8")).body if isinstance(node, (ast.Assign, ast.AnnAssign))
                 for t in (node.targets if isinstance(node, ast.Assign) else [node.target])
                 if isinstance(t, ast.Name) and t.id.split("_")[-1] == "SEED" and t.id != "RUN_SEED"]
        if names:
            module = importlib.import_module(path.stem)
            out.update({f"{path.stem}.{n}": getattr(module, n) for n in names})
    return out


def shared_numbers(constants: dict[str, int]) -> dict[int, list[str]]:
    by_number = collections.defaultdict(list)
    for name, seed in constants.items():
        by_number[seed].append(name)
    return {s: names for s, names in by_number.items() if len(names) > 1}


def test_no_two_seed_constants_share_a_number():
    """The test above reads init_rng's calls. A stream keyed by record (seed_config.keyed_rng) is held here, by its constant."""
    found = seed_constants()
    assert {"seed_over_ship.OVER_SHIP_SEED", "seed_config.SETUP_CHARGE_SEED", "seed_config.CORRUPTION_SEED"} <= set(found)
    assert not shared_numbers(found), f"seed constants sharing a number: {shared_numbers(found)}"
    assert shared_numbers({**found, "planted": found["seed_config.SETUP_CHARGE_SEED"]}), "a shared number passes"
