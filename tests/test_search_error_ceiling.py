"""A1.11's ceiling search (plan U13): its logic on a planted company; its first real run is U11's."""
from __future__ import annotations

import subprocess

import pytest

import search_error_ceiling as sec


def _dies_above(limit, tried=None):
    def trial(m):
        if tried is not None:
            tried.append(m)
        return (m <= limit, None if m <= limit else f"metric at {m}")
    return trial


def test_it_steps_down_to_the_largest_surviving_multiplier_and_names_what_binds_above_it():
    tried = []
    assert sec.search(_dies_above(1.3, tried), 1.5, 0.1, 1.0) == (1.3, "metric at 1.4")
    assert tried == [1.5, 1.4, 1.3]


def test_a_start_that_survives_reports_no_binding_metric():
    assert sec.search(_dies_above(9), 1.5, 0.1, 1.0) == (1.5, None)


def test_the_floor_itself_is_never_an_answer():
    with pytest.raises(RuntimeError, match="no multiplier above the floor"):
        sec.search(_dies_above(1.0), 1.3, 0.1, 1.0)


@pytest.mark.parametrize("start,step", [(1.0, 0.1), (1.5, 0.0)])
def test_a_search_that_could_not_move_is_refused(start, step):
    with pytest.raises(ValueError):
        sec.search(_dies_above(9), start, step, 1.0)


def test_a_trial_replaces_the_constant_the_seeders_import_in_that_process_only():
    cmd = sec.child_command(1.25)
    probe = cmd[-1].replace("runpy.run_path('generation/seed_all.py', run_name='__main__')",
                            f"from seed_config import {sec.CONSTANT} as m; print(m)")
    out = subprocess.run([*cmd[:-1], probe], cwd=sec.ROOT, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "1.25"


def test_the_command_refuses_while_no_seeder_reads_the_multiplier(tmp_path):
    (tmp_path / "seed_config.py").write_text(f"{sec.CONSTANT} = 1.0\n", encoding="utf-8")
    assert sec.reads_the_constant(tmp_path) == []
    (tmp_path / "seed_defects.py").write_text(f"from seed_config import {sec.CONSTANT}\n", encoding="utf-8")
    assert sec.reads_the_constant(tmp_path) == ["seed_defects.py"]
