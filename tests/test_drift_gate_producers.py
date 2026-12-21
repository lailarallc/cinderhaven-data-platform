"""The drift gate fails a producer repo whose export no longer gives the canon figure it is named for.

Added 2026-12-20: where-the-money-comes-from's DTC contribution per unit moved from 8.73 to 5.56 on 2026-12-05
and nothing failed, because the only export comparison (verify_canonical.py --exports) ran by hand. Fast tier:
a fixture repo in tmp_path; no database, no network.
"""
from __future__ import annotations

import json

import pytest

import check_canonical_drift as gate

KEY = "margin.dtc_contribution_per_unit.fy2024_2026"


def _repo(tmp_path, monkeypatch, documented="5.56", exported=5.56, repo="where-the-money-comes-from", **spec):
    (tmp_path / "reference").mkdir()
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "channels.json").write_text(json.dumps([{"contribution_per_unit": exported}]))
    entry = {"kind": "export", "repo": repo, "file": "src/channels.json", "json": "0.contribution_per_unit",
             **spec}
    if documented is not None:
        entry["documented"] = documented
    (tmp_path / "reference" / "canonical_values.json").write_text(json.dumps({"producers": {KEY: entry}}))
    monkeypatch.setattr(gate, "ROOT", tmp_path)
    monkeypatch.setattr(gate, "CANON_JSON", tmp_path / "reference" / "canonical_values.json")
    monkeypatch.setenv("GITHUB_REPOSITORY", "lailarallc/where-the-money-comes-from")


def test_a_matching_export_passes(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch)
    assert gate.produced_mismatches() == []


def test_the_dtc_case_fails(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch, documented="8.73", exported=5.56)
    (line,) = gate.produced_mismatches()
    assert "canon 8.73" in line and "gives 5.56" in line


def test_compared_at_the_canon_precision(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch, documented="41.00", exported=41.004)
    assert gate.produced_mismatches() == []
    _repo_again = tmp_path / "x"
    _repo_again.mkdir()
    _repo(_repo_again, monkeypatch, documented="41.00", exported=41.005)
    assert gate.produced_mismatches()  # 41.005 rounds half-up to 41.01


def test_another_repos_producer_is_not_checked_here(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch, documented="8.73", repo="some-other-repo")
    assert gate.produced_mismatches() == []


def test_a_producer_without_a_documented_value_fails(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch, documented=None)
    (line,) = gate.produced_mismatches()
    assert "refresh_canonical.py" in line


def test_an_unreadable_export_fails(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch, json="0.no_such_field")
    (line,) = gate.produced_mismatches()
    assert "unreadable" in line


def test_regex_and_divide_by(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch, documented="2.00", exported=6.0, divide_by=3)
    assert gate.produced_mismatches() == []
    spec_dir = tmp_path / "r"
    spec_dir.mkdir()
    _repo(spec_dir, monkeypatch, documented="5.56", regex=r'"contribution_per_unit": ([\d.]+)')
    canon = json.loads((spec_dir / "reference" / "canonical_values.json").read_text())
    del canon["producers"][KEY]["json"]
    (spec_dir / "reference" / "canonical_values.json").write_text(json.dumps(canon))
    assert gate.produced_mismatches() == []


def test_a_canon_without_producers_has_nothing_to_compare(tmp_path, monkeypatch):
    _repo(tmp_path, monkeypatch)
    (tmp_path / "reference" / "canonical_values.json").write_text(json.dumps({"margin": {}}))
    assert gate.produced_mismatches() == []


@pytest.mark.parametrize("env,expect", [("lailarallc/where-the-money-comes-from", "where-the-money-comes-from")])
def test_repo_name_comes_from_github_in_ci(monkeypatch, env, expect):
    monkeypatch.setenv("GITHUB_REPOSITORY", env)
    assert gate.this_repo() == expect


def test_the_emitted_canon_carries_each_producers_documented_literal():
    canon = json.loads((gate.Path(__file__).resolve().parent.parent / "reference" / "canonical_values.json")
                       .read_text(encoding="utf-8"))
    prods = canon["producers"]
    assert all("documented" in v for v in prods.values())
    assert prods[KEY]["documented"] == "5.56"
