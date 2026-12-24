"""What tests/dry_run.py `logins after` calls a loss. No database: the dry run is where the logins are real."""
import copy

import rehearse_u12 as r

BEFORE = {"a_reader": {"in": True, "reads": ["copack.co_packers", "costing.lots", "raw.orders"], "refused": ["copack.theirs"],
                       "owns": [], "over": []},
          "edi": {"in": True, "reads": ["costing.lots", "edi_raw.x", "raw.orders"], "refused": [], "owns": ["edi_raw"], "over": []}}


def after(**edi):
    out = copy.deepcopy(BEFORE)
    for a in out.values():
        a["reads"].append("public_marts.fct")
    out["edi"].update(edi)
    return out


def test_nothing_is_lost_when_each_reads_what_it_read_and_what_the_rebuild_made():
    assert r.access_lost(BEFORE, after()) == []


def test_each_kind_of_loss_is_named():
    for change, said in (({"in": False}, "cannot log in"), ({"refused": ["raw.orders"]}, "refused raw.orders"),
                         ({"refused": ["public_marts.new"]}, "refused public_marts.new"),  # new, and still theirs to read
                         ({"owns": []}, "no longer writes edi_raw"), ({"over": ["truth"]}, "has truth"),
                         ({"reads": ["raw.orders", "costing.lots", "edi_raw.x"]}, "finds nothing in public_"),
                         ({"reads": ["costing.lots", "raw.orders", "public_marts.fct"]}, "finds edi_raw.x gone")):
        lost = r.access_lost(BEFORE, after(**change))
        assert len(lost) == 1 and lost[0].startswith("edi ") and said in lost[0], (change, lost)


def test_every_project_login_in_the_script_is_rehearsed_and_dropped_after():
    assert len(r.PROJECTS) == len(set(r.PROJECTS)) == len(r.ccl.CONSUMERS) + len(r.ccl.MOVES)
    assert set(r.PROJECTS) <= set(r.ROLES)
