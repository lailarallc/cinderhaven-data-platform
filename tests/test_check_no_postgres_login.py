"""scripts/check_no_postgres_login.py on a fixture fleet: every arm fails what it should and passes what it should.

No real .env, Fly app or workflow is read: the fleet, the targets file, the read map and flyctl are all fakes in a
temp folder. The fake superuser password is a constant made up here.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

SUPER = "fixture-superuser-pw-0001"
FAKE_FLY = """import json, sys
from pathlib import Path
args = sys.argv[1:]
# state, and whether the app sleeps by itself; "started" is remembered in a file beside this one
NAPS, OFF = {"services": [{"autostop": "suspend"}]}, {"services": [{"autostop": False}]}
APPS = {"on-postgres": ("started", OFF), "own-login": ("started", OFF), "asleep": ("suspended", NAPS),
        "asleep-on-postgres": ("stopped", NAPS), "switched-off": ("stopped", OFF),
        "nightly-job": ("stopped", {**NAPS, "schedule": "daily"}), "no-machine": None}
WOKEN = Path(__file__).with_name("woken.json")
woken = json.loads(WOKEN.read_text()) if WOKEN.exists() else []
if args[:2] == ["apps", "list"]:
    print(json.dumps([{"Name": n} for n in ("cinderhaven-db", "static", *APPS)]))
elif args[:2] == ["secrets", "list"]:
    app = args[3]
    names = {"cinderhaven-db": ["OPERATOR_PASSWORD"], "static": ["SENTRY_DSN"]}.get(app, ["DATABASE_URL"])
    print(json.dumps([{"Name": n} for n in names]))
elif args[:2] == ["machine", "list"]:
    a = APPS[args[3]]
    print(json.dumps([] if a is None else [{"id": "m-" + args[3], "state": a[0], "config": a[1]}]))
elif args[:2] == ["machine", "start"]:
    WOKEN.write_text(json.dumps(woken + [args[2]]))
elif args[:2] == ["ssh", "console"]:
    app, machine = args[3], args[5]
    if machine != "m-" + app or (APPS[app][0] != "started" and machine not in woken):
        sys.exit("Error: machine is suspended")  # as flyctl refused on 2026-12-24
    user = "postgres" if app.endswith("on-postgres") else "own_reader"
    print("postgresql://" + user + ":" + "pw" + "@cinderhaven-db.flycast:5432/cinderhaven")
"""
SCRATCH_OK = """
jobs:
  build:
    runs-on: ubuntu-latest
    services:
      scratch:
        image: postgres:16
        ports: ["55432:5432"]
    steps:
      - name: scratch only
        env:
          SCRATCH: host=localhost port=55432 user=postgres dbname=postgres
        run: psql "$SCRATCH" -c 'select 1'
"""
JOB_ENV_PROD = """
jobs:
  rebuild:
    runs-on: ubuntu-latest
    env:
      PGHOST: localhost
      PGPORT: "5432"
      PGUSER: postgres
    steps:
      - run: flyctl proxy 5432:5432 -a cinderhaven-db &
"""
OPERATOR = """
jobs:
  refresh:
    runs-on: ubuntu-latest
    steps:
      - run: |
          PW=$(flyctl ssh console -a cinderhaven-db -C "printenv OPERATOR_PASSWORD")
"""
READER_OK = """
jobs:
  read:
    runs-on: ubuntu-latest
    env:
      PGUSER: cinderhaven_ci_reader
    steps:
      - run: psql -c 'select 1'
"""


def _url(user: str) -> str:
    """A fixture connection URL; the password is a placeholder, assembled so no scanner reads a literal one."""
    return "postgresql://" + user + ":" + "x" + "@localhost:15432/cinderhaven"


def _git(repo: Path, files: dict[str, str]) -> None:
    repo.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)


def _fleet(tmp: Path) -> Path:
    fleet = tmp / "fleet"
    pub = fleet / "published"
    _git(fleet / "active" / "platform", {".gitignore": ".env\n"})
    (fleet / "active" / "platform" / ".env").write_text(f"POSTGRES_PASSWORD={SUPER}\n")  # the source: exempt
    _git(pub / "good-reader", {"app.py": "user = os.environ['PGUSER']\n"})
    (pub / "good-reader" / ".env").write_text("DATABASE_URL=" + _url("good_reader") + "\n")
    _git(pub / "url-postgres", {})
    (pub / "url-postgres" / ".env").write_text("DATABASE_URL=" + _url("postgres") + "\n")
    _git(pub / "bare-password", {})
    (pub / "bare-password" / ".env").write_text(f"DATABASE_URL=postgresql://r@h:1/cinderhaven\nPGPASSWORD={SUPER}\n")
    (pub / "bare-password" / ".env.bak-20261220").write_text("POSTGRES_USER=postgres\n")
    (pub / "bare-password" / ".env.example").write_text("POSTGRES_USER=postgres\n")  # a template: never read
    _git(pub / "hardcoded", {"src/db.py": 'psycopg2.connect(host="localhost", user="postgres", password=pw)\n',
                             "tests/test_db.py": 'user="postgres"\n'})
    _git(pub / "fallback", {"load.py": 'user = os.getenv("POSTGRES_USER", "postgres")\n'})
    _git(pub / "workflows", {".github/workflows/scratch.yml": SCRATCH_OK, ".github/workflows/prod.yml": JOB_ENV_PROD,
                             ".github/workflows/operator.yml": OPERATOR, ".github/workflows/reader.yml": READER_OK})
    (fleet / "targets.json").write_text(json.dumps({
        "db_app": "cinderhaven-db", "source_env": "active/platform/.env", "source_key": "POSTGRES_PASSWORD",
        "scan_roots": ["published", "active"]}))
    (fleet / "map.md").write_text("### A\n\n**`good-reader`** — A.\n\n**`hardcoded`** — A.\n\n### B\n\n"
                                  "**`fallback`** — B.\n\n**`recall-blast-radius`** — B.\n\n### C\n", encoding="utf-8")
    (tmp / "fake_fly.py").write_text(FAKE_FLY)
    return fleet


def _run(tmp: Path, *extra: str) -> subprocess.CompletedProcess:
    fleet = _fleet(tmp)
    return subprocess.run([sys.executable, str(ROOT / "scripts" / "check_no_postgres_login.py"),
                           "--fleet-root", str(fleet), "--targets", str(fleet / "targets.json"),
                           "--read-map", str(fleet / "map.md"), "--flyctl", f"{sys.executable}|{tmp / 'fake_fly.py'}",
                           *extra], capture_output=True, text=True, cwd=ROOT)


@pytest.fixture(scope="module")
def whole_run(tmp_path_factory):
    """One run over the fixture fleet, read by every test that adds no option: (its folder, the result)."""
    tmp = tmp_path_factory.mktemp("run")
    return tmp, _run(tmp)


def _line(out: str, name: str) -> str:
    hits = [ln for ln in out.splitlines() if name in ln]
    return hits[0] if hits else ""


def test_env_arm_fails_a_postgres_url_and_a_bare_superuser_password_and_passes_an_own_login(whole_run):
    out = whole_run[1].stdout
    assert "FAIL" in _line(out, "url-postgres") and "connects as postgres" in _line(out, "url-postgres")
    bare = [ln for ln in out.splitlines() if "bare-password" in ln and ".env:" in ln.replace("\\", "/") + ":"]
    assert any("PGPASSWORD holds the superuser's password" in ln for ln in bare), out
    assert "good-reader" not in out.replace("code:good-reader", ""), out
    assert "active/platform" not in out.replace("\\", "/"), "the administrator's source .env is exempt by name"


def test_env_arm_fails_a_kept_copy_and_never_reads_the_example(whole_run):
    out = whole_run[1].stdout
    assert "a kept copy" in out
    assert ".env.example" not in out


def test_workflow_arm_passes_a_scratch_service_and_a_reader_and_fails_prod_postgres_and_operator(whole_run):
    out = whole_run[1].stdout
    assert "scratch.yml" not in out and "reader.yml" not in out, out
    assert "PGUSER connects as postgres" in _line(out, "prod.yml")
    assert "OPERATOR_PASSWORD" in _line(out, "operator.yml")


def test_code_arm_fails_hardcoded_and_fallback_users_but_not_tests(whole_run):
    out = whole_run[1].stdout
    assert "src/db.py:1" in _line(out, "code:hardcoded") and "test_db" not in _line(out, "code:hardcoded")
    assert "load.py:1" in _line(out, "code:fallback")
    assert "no working copy" in _line(out, "code:recall-blast-radius")


def _code_findings(repo: Path) -> list[str]:
    sys.path.insert(0, str(ROOT / "scripts"))
    from check_no_postgres_login import code_findings
    return code_findings(repo)


@pytest.mark.parametrize("name, text, line", [
    # the four found in the fleet on 2026-12-24, in their own shapes
    ("generate_json.py", 'if not dsn:\n    dsn = "postgresql://postgres@localhost:5432/cinderhaven"\n', 2),
    ("export_from_postgres.py", 'URL = os.environ.get(\n    "DATABASE_URL",\n    f"postgresql://postgres@127.0.0.1:{PORT}/c",\n)\n', 3),
    ("snapshot.py", 'dsn = args.dsn or os.environ.get(\n    "DATABASE_URL",\n    "' + _url("postgres") + '",\n)\n', 3),
    ("alchemy.py", 'create_engine("postgresql+psycopg2://postgres@h/c")\n', 1),
    # the same fallback on the user's name, in the fleet's other languages
    ("split.py", 'user = os.environ.get(\n    "POSTGRES_USER",\n    "postgres",\n)\n', 1),
    ("either.py", 'user = os.environ.get("PGUSER") or "postgres"\n', 1),
    ("db.mjs", 'const user = process.env.PGUSER || "postgres";\n', 1),
    ("db.ts", 'const user = process.env.POSTGRES_USER ?? "postgres";\n', 1),
    ("run.sh", 'psql -U "${PGUSER:-postgres}"\n', 1),
    ("load.R", 'user <- Sys.getenv("PGUSER", unset = "postgres")\n', 1),
    ("profiles.yml", "user: \"{{ env_var('POSTGRES_USER', 'postgres') }}\"\n", 1),
])
def test_code_arm_sees_a_fallback_however_it_is_written(tmp_path, name, text, line):
    _git(tmp_path / "repo", {name: text})
    assert _code_findings(tmp_path / "repo") == [f"{name}:{line}"]


@pytest.mark.parametrize("name, text", [
    ("refresh.py", 'cmd = ["flyctl", "postgres", "connect", "-a", APP]\n'),
    ("refresh.sh", "fly pg connect -a cinderhaven-db < q.sql\n"),
    # naming the administrator is no better than naming nobody
    ("named.sh", "flyctl postgres connect -a cinderhaven-db -u postgres\n"),
    ("named_eq.sh", "flyctl postgres connect --user=postgres -a cinderhaven-db\n"),
    ("named.py", 'cmd = ["flyctl", "postgres", "connect", "-a", APP, "-u", "postgres"]\n'),
    ("named_long.py", 'cmd = ["flyctl", "postgres", "connect", "--user", "postgres", "-a", APP]\n'),
])
def test_code_arm_sees_flyctl_postgres_connect(tmp_path, name, text):
    _git(tmp_path / "repo", {name: text})
    assert _code_findings(tmp_path / "repo") == [f"{name}:1"]


@pytest.mark.parametrize("name, text", [
    ("reader.sh", "flyctl postgres connect -a cinderhaven-db -u a_reader\n"),
    ("reader_eq.sh", "flyctl postgres connect --user=postgres_reader -a cinderhaven-db\n"),
    ("reader.py", 'cmd = ["flyctl", "postgres", "connect", "-a", APP, "-u", "a_reader"]\n'),
])
def test_code_arm_passes_flyctl_postgres_connect_as_a_login_of_its_own(tmp_path, name, text):
    _git(tmp_path / "repo", {name: text})
    assert _code_findings(tmp_path / "repo") == []


def test_workflow_arm_sees_flyctl_postgres_connect_unless_it_names_a_user(tmp_path):
    sys.path.insert(0, str(ROOT / "scripts"))
    from check_no_postgres_login import workflow_verdict
    wf = tmp_path / "w.yml"
    wf.write_text("jobs:\n  j:\n    steps:\n      - run: flyctl postgres connect -a cinderhaven-db\n")
    assert len(workflow_verdict(wf)) == 1
    wf.write_text("jobs:\n  j:\n    steps:\n      - run: flyctl postgres connect -a cinderhaven-db -u a_reader\n")
    assert workflow_verdict(wf) == []


def test_code_arm_passes_a_login_that_is_not_the_administrator(tmp_path):
    _git(tmp_path / "repo", {
        "ok.py": 'url = os.environ["DATABASE_URL"]\nu = "postgresql://postgres_reader@h/c"\n'
                 'v = f"postgresql://127.0.0.1:{PORT}/c"\nimage = "postgres:16"\nuser = env.get("PGUSER") or "a_reader"\n',
        ".github/workflows/ci.yml": "env:\n  U: postgresql://postgres@localhost:55432/scratch\n",  # arm 3 judges it
        "tests/test_db.py": 'U = "postgresql://postgres@localhost/x"\n'})
    assert _code_findings(tmp_path / "repo") == []


def test_fly_arm_skips_the_database_app_and_fails_postgres_and_unreadable_apps(whole_run):
    out = whole_run[1].stdout
    assert "fly:cinderhaven-db" not in out
    assert "FAIL" in _line(out, "fly:on-postgres") and "connects as postgres" in _line(out, "fly:on-postgres")
    assert "PASS" in _line(out, "fly:own-login")
    assert "PASS" in _line(out, "fly:static")


def test_fly_arm_wakes_a_sleeping_app_and_reads_it(whole_run):
    out = whole_run[1].stdout
    assert "PASS  fly:asleep: DATABASE_URL: own login" in out, out
    assert "FAIL  fly:asleep-on-postgres: DATABASE_URL connects as postgres" in out, out


def test_fly_arm_never_starts_an_app_switched_off_by_hand_or_a_scheduled_job(whole_run):
    out = whole_run[1].stdout
    for app in ("switched-off", "nightly-job"):
        assert "FAIL" in _line(out, f"fly:{app}") and "so it was not started" in _line(out, f"fly:{app}"), out
    assert "it has no machine" in _line(out, "fly:no-machine")
    assert json.loads((whole_run[0] / "woken.json").read_text()) == ["m-asleep", "m-asleep-on-postgres"]


def test_exit_code_is_failure_and_no_password_is_printed(whole_run):
    r = whole_run[1]
    assert r.returncode == 1
    assert SUPER not in r.stdout + r.stderr


def test_no_fly_is_itself_a_failure_not_a_pass(tmp_path):
    out = _run(tmp_path, "--no-fly").stdout
    assert "FAIL  fly apps: not checked" in out


def test_a_clean_fleet_passes(tmp_path):
    fleet = tmp_path / "fleet"
    _git(fleet / "active" / "platform", {})
    (fleet / "active" / "platform" / ".env").write_text(f"POSTGRES_PASSWORD={SUPER}\n")
    _git(fleet / "published" / "good-reader", {".github/workflows/r.yml": READER_OK})
    (fleet / "published" / "good-reader" / ".env").write_text("DATABASE_URL=" + _url("r") + "\n")
    _git(fleet / "published" / "recall-blast-radius", {"api.py": "user = os.environ['PGUSER']\n"})
    (fleet / "targets.json").write_text(json.dumps({
        "db_app": "cinderhaven-db", "source_env": "active/platform/.env", "source_key": "POSTGRES_PASSWORD",
        "scan_roots": ["published", "active"]}))
    (fleet / "map.md").write_text("### A\n\n**`good-reader`** — A.\n\n### B\n\n### C\n", encoding="utf-8")
    (tmp_path / "fly.py").write_text("import json, sys\nprint(json.dumps([]))\n")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "check_no_postgres_login.py"),
                        "--fleet-root", str(fleet), "--targets", str(fleet / "targets.json"),
                        "--read-map", str(fleet / "map.md"), "--flyctl", f"{sys.executable}|{tmp_path / 'fly.py'}"],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0 and "nothing logs in as postgres" in r.stdout, r.stdout


def test_step_3_wakes_the_app_it_reads_too(tmp_path, monkeypatch):
    sys.path.insert(0, str(ROOT / "scripts"))
    import check_consumer_credentials as ccc
    import check_no_postgres_login as cnp
    (tmp_path / "fake_fly.py").write_text(FAKE_FLY)
    real = cnp.fly
    monkeypatch.setattr(cnp, "fly", lambda flyctl, *a, **kw: real([sys.executable, str(tmp_path / "fake_fly.py")], *a, **kw))
    (tmp_path / "fly.toml").write_text('app = "asleep"\n')
    assert ccc.credential_from_fly(tmp_path) == ("own_reader", "cinderhaven", "Fly secret of asleep")
    (tmp_path / "fly.toml").write_text('app = "switched-off"\n')
    assert "so it was not started" in ccc.credential_from_fly(tmp_path)[2]
