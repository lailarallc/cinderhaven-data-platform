"""The confirmation run of A8.20's state check (tests/home_states.py): what may start it, and what turns it red."""
from __future__ import annotations

import pytest

import home_states as hs

CI, SHA, NAMED = {"GITHUB_ACTIONS": "true"}, "a" * 40, f"seeds 3030 to 3059 at commit {'a' * 40}"
FINE = {"customers": 64_000, "problems": [], "off": {"KY": 0.1, "TX": 0.0, "FL": -0.1}}


def _reads(bad=None, built=None, fl=-0.1):
    calls = []

    def read(seeds):
        calls.append(seeds)
        known = hs.BUILT if built is None else built
        return {s: {**FINE, "off": {**FINE["off"], "FL": fl}, "problems": known[s] if s in known else (bad or {}).get(s, [])} for s in seeds}
    return read, calls


@pytest.mark.parametrize("env, commit, text", [({}, SHA, NAMED), (CI, "b" * 40, NAMED), (CI, SHA, f"commit {SHA}"), (CI, SHA, "")],
                         ids=["on this PC", "another commit", "no seeds named", "not registered"])
def test_an_unregistered_run_is_refused(env, commit, text):
    with pytest.raises(hs.Refused):
        hs.refuse_start(env, commit, text)
    hs.refuse_start(CI, SHA, NAMED)


def test_no_fresh_seed_is_drawn_until_the_built_worlds_read_the_same():
    read, calls = _reads(built={0: [], 25: []})
    with pytest.raises(hs.Refused):
        hs.confirm(read)
    assert calls == [[0, 25]]


@pytest.mark.parametrize("bad, code", [({}, 0), ({3041: ["KY: high"]}, 1), ({3059: ["WY: low"]}, 1)], ids=["clean", "Kentucky", "any state"])
def test_a_red_in_any_state_at_any_fresh_seed_is_a_finding(bad, code, capsys):
    read, calls = _reads(bad)
    assert hs.confirm(read) == code and calls == [[0, 25], list(range(3030, 3060))]
    assert ("RED" if code else "GREEN") in capsys.readouterr().out.splitlines()[-1]


@pytest.mark.parametrize("fl, asks", [(0.41, True), (0.40, False), (-0.52, False)])
@pytest.mark.parametrize("bad", [{}, {3041: ["KY: high"]}], ids=["no red", "a red"])
def test_florida_above_its_line_is_a_question_red_or_not(fl, asks, bad, capsys):
    code = hs.confirm(_reads(bad, fl=fl)[0])
    out = capsys.readouterr().out
    assert code == bool(bad) and f"FL averages {fl:+.2f} standard errors (+0.52 in the first run)" in out
    assert ("a question to the reviewer before the merge" in out) == asks
