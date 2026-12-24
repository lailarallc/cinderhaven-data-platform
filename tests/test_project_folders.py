"""The nine projects go-live step 3 failed on, 2026-12-24, each held by the script that missed it. No database: the
rehearsal (tests/rehearse_u12.py, in the dry run) runs both scripts whole. Every .env here is made up."""
import json
import subprocess
import sys
from pathlib import Path

import pytest
from dotenv import dotenv_values

import check_consumer_credentials as ccc
import create_consumer_logins as ccl
import project_folders as pf

ADMIN, PW, DB, OWN = "postgres", "admin-placeholder", "cinderhaven", "own-placeholder"


@pytest.fixture
def pc(tmp_path):
    fly = pf.build(tmp_path, ccl, ADMIN, PW, DB, OWN)
    env = {c.repo: ccl.replace(c, env_file=tmp_path / c.env_file.relative_to(ccl.PROJECTS)) for c in (*ccl.CONSUMERS, *ccl.MOVES)}
    return tmp_path, fly, env


def _apps(root: Path, **change):
    """Change every app in the flyctl stand-in's state."""
    path = root / "fly.json"
    path.write_text(json.dumps({a: {**v, **change} for a, v in json.loads(path.read_text()).items()}))


def test_every_project_in_the_lists_has_a_folder_and_the_nine_are_nine(pc):
    root, _, _ = pc
    listed = {c.repo for c in ccl.CONSUMERS} | set(ccl.DONE)
    assert {p.parent.name for p in root.glob("*/*/.env")} == listed
    assert set(pf.ENVS) <= listed
    assert len({r for group in pf.NINE.values() for r in group}) == 9 and {m.repo for m in ccl.MOVES} <= set(ccl.DONE)


def test_the_plan_leaves_no_project_out_of_the_folders_as_they_were(pc):
    _, _, env = pc
    for c in ccl.CONSUMERS:
        assert ccl.survey_repo(env[c.repo], PW, DB)[0] == [], c.repo
    assert not [r for r, s in ccl.survey_moves([env[m.repo] for m in ccl.MOVES], PW, DB).items() if s["not_ready"] or s["skip"]]


@pytest.mark.parametrize("repo", pf.COPY_NOT_IGNORED)
def test_a_copy_git_does_not_ignore_is_named_in_the_plan_then_ignored_in_that_checkout_only(pc, repo):
    _, _, env = pc
    c = env[repo]
    folder = c.env_file.parent
    tracked = (folder / ".gitignore").read_text()
    assert any(".git/info/exclude" in line for line in ccl.env_adds(c)) and not ccl.keeps_a_copy(c.env_file)  # the plan writes nothing
    ccl.ignore_the_copy(c.env_file)
    ccl.place(c, "new-placeholder", [], "20261224-000000")
    status = subprocess.run(["git", "status", "--porcelain", "-uall"], cwd=folder, capture_output=True, text=True).stdout
    assert ".env" not in status and (folder / ".gitignore").read_text() == tracked
    ccl.ignore_the_copy(c.env_file)
    assert (folder / ".git" / "info" / "exclude").read_text().count(ccl.KEPT) == 1


def test_an_env_file_git_does_not_ignore_is_still_left_out(pc):
    _, _, env = pc
    c = env["voidfinder"]
    (c.env_file.parent / ".gitignore").write_text("")
    assert ccl.survey_repo(c, PW, DB)[0] == [".env is not gitignored"]


@pytest.mark.parametrize("repo", pf.NINE["no database address"])
def test_a_missing_database_address_is_named_in_the_plan_then_added(pc, repo):
    root, _, env = pc
    c = env[repo]
    assert any("DATABASE_URL is missing" in line for line in ccl.env_adds(c))
    ccl.place(c, "new-placeholder", ccl.survey_repo(c, PW, DB)[1], "t", DB)
    assert dotenv_values(c.env_file) == {"DATABASE_URL": ccl.with_login(f"postgresql://localhost:5432/{DB}", c.login, "new-placeholder")}
    assert ccc.credential(repo, root, no_fly=True)[:2] == (c.login, DB)


def test_step_3_reads_each_projects_own_setting_names(pc):
    root, _, env = pc
    assert ccc.credential("dimension-weight-integrity", root, no_fly=True)[0] == "dimension_weight_integrity"
    c = env["price-point-architecture"]  # its DATABASE_URL names another project's login
    assert ccc.credential(c.repo, root, no_fly=True)[0] == ADMIN
    ccl.place(c, "new-placeholder", [], "t", DB)
    assert ccc.credential(c.repo, root, no_fly=True)[0] == c.login


def test_step_3_still_fails_a_project_whose_own_setting_is_missing(pc):
    root, _, _ = pc
    env = root / "published" / "dimension-weight-integrity" / ".env"
    env.write_text("DATABASE_URL=postgresql://voidfinder_reader@h/cinderhaven\n")
    assert ccc.credential("dimension-weight-integrity", root, no_fly=True) == (None, None, ".env has no CINDERHAVEN_DB_USER")


@pytest.mark.parametrize("repo", pf.NINE["an administrator's login"])
def test_a_file_on_an_administrators_login_moves_onto_the_live_apps(pc, repo):
    root, fly, env = pc
    m = env[repo]
    others = {k: v for k, v in dotenv_values(m.env_file).items() if k != "DATABASE_URL"}
    assert ccc.credential(repo, root, no_fly=True)[0] in ccc.PLATFORM_SUPERUSERS
    assert ccl.app_credential(fly, m, DB) == (OWN, "")  # the app was asleep
    ccl.place(m, OWN, [], "t", DB)
    assert ccc.credential(repo, root, no_fly=True)[0] == m.login and others.items() <= dotenv_values(m.env_file).items()
    assert ccl.survey_moves([m], PW, DB)[repo]["skip"]


def test_an_app_that_cannot_give_its_own_login_moves_nothing(pc):
    root, fly, env = pc
    m = env["voidfinder"]
    for url, said in ((ccl.with_login(f"postgres://h/{DB}", "postgres", PW), "connects as postgres, not voidfinder_reader"),
                      (ccl.with_login("postgres://h/other", "voidfinder_reader", OWN), "uses database 'other'"), ("", "no DATABASE_URL read")):
        _apps(root, DATABASE_URL=url)
        password, why = ccl.app_credential(fly, m, DB)
        assert password is None and said in why and PW not in why and OWN not in why
    m.env_file.with_name("fly.toml").unlink()
    assert ccl.app_credential(fly, m, DB) == (None, "fly.toml names no app")


def test_a_file_on_a_login_nobody_listed_is_left_alone(pc):
    _, _, env = pc
    m = env["voidfinder"]
    m.env_file.write_text(f"DATABASE_URL=postgresql://someone@localhost:15432/{DB}\n")
    assert "connects as someone" in ccl.survey_moves([m], PW, DB)["voidfinder"]["not_ready"][0]


def test_the_flyctl_stand_in_refuses_a_command_while_the_app_sleeps(pc):
    root, _, _ = pc
    r = subprocess.run([sys.executable, pf.__file__, str(root / "fly.json"), "ssh", "console", "-C", "printenv DATABASE_URL",
                        "-a", pf.app_of("voidfinder")], capture_output=True, text=True)
    assert r.returncode == 1 and "suspended" in r.stderr and not r.stdout


def test_a_project_whose_fly_secret_needs_the_address_is_left_out_without_one(pc):
    _, _, env = pc
    c = env["edi-reconciliation-tool"]
    assert c.fly and ccl.survey_repo(c, PW, DB)[0] == []
    c.env_file.write_text("OTHER=kept\n")
    assert "its Fly secret takes the host from it" in ccl.survey_repo(c, PW, DB)[0][0]
