"""A stand-in for the project folders on the owner's PC, for go-live steps 2 and 3 (tests/rehearse_u12.py, and
tests/test_create_consumer_logins.py). Made-up values in the shapes the real .env files have; no real one is read.

The shapes are the owner's run of 2026-12-24, which found nine projects no rehearsal had: a kept copy git does not ignore,
no DATABASE_URL, setting names of a project's own, and an administrator's login left in a file whose live app had moved on.
Every project in the login script's lists is here; tests/test_project_folders.py fails if one is missing.

Run as a program it is flyctl, for those projects' apps: asleep until started, and refusing a command while asleep.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

IGNORES = ".env\n.env.*\n!.env.example\n"
IGNORES_NOT_THE_COPY = ".env\n*.env\n!.env.example\n"
URL = "DATABASE_URL={on_admin}\n"
OWN = "DATABASE_URL={on_its_own}\n"
PAIR = "POSTGRES_DB={db}\nPOSTGRES_USER={admin}\nPOSTGRES_PASSWORD={pw}\n"
NO_ADDRESS = "PGPASSWORD={pw}\n"

#: project: the .env it has before step 2. A project not named here has URL (CONSUMERS) or OWN (DONE).
ENVS = {
    "otif-blind-spot": URL + "POSTGRES_PASSWORD={pw}\n",
    "edi-reconciliation-tool": URL + "POSTGRES_PASSWORD={pw}\n",
    "sku-rationalization-framework": "POSTGRES_PASSWORD={pw}\n",
    # its DATABASE_URL is another project's database, on another server
    "price-point-architecture": PAIR + "DATABASE_URL={on_another_server}\n",
    "slotmath-fair-share": PAIR + "POSTGRES_PROXY_PORT=15432\n",
    "product-data-health-audit": NO_ADDRESS,
    "trade-spend-data-diagnostic": NO_ADDRESS,
    "dimension-weight-integrity": "CINDERHAVEN_DB_USER={login}\nCINDERHAVEN_DB_PASSWORD={own}\n",
    "recall-blast-radius": "DATABASE_URL={on_its_own_database}\n",
    "production-demand-forecast": "DATABASE_URL={on_flypgadmin}\nFLASK_DEBUG=0\n",
    "spinrate-sales-penetration": URL,
    "the-question-engine": URL + "APP_ENV=dev\n",
    "voidfinder": URL,
}
COPY_NOT_IGNORED = ("price-point-architecture", "slotmath-fair-share")
#: The nine of 2026-12-24, by what was wrong.
NINE = {"the kept copy is not ignored": COPY_NOT_IGNORED,
        "no database address": ("product-data-health-audit", "trade-spend-data-diagnostic"),
        "setting names of its own": ("dimension-weight-integrity",),
        "an administrator's login": ("production-demand-forecast", "spinrate-sales-penetration", "the-question-engine", "voidfinder")}


def app_of(repo: str) -> str:
    return f"{repo}-app"  # not the repo's name: the script must read it from fly.toml


def build(root: Path, ccl, admin: str, pw: str, db: str, own: str) -> list[str]:
    """Every project's folder under root, where the login script looks for it. `own`: the password of every login that
    exists already. Returns the flyctl stand-in's command."""
    apps, here = {}, f"postgresql://localhost:15432/{db}"
    for repo, login, path in ([(c.repo, c.login, c.env_file.relative_to(ccl.PROJECTS)) for c in ccl.CONSUMERS]
                              + [(repo, login, Path("published", repo, ".env")) for repo, login in ccl.DONE.items()]):
        folder = (root / path).parent
        folder.mkdir(parents=True)
        subprocess.run(["git", "init", "-q"], cwd=folder, check=True)
        (folder / ".gitignore").write_text(IGNORES_NOT_THE_COPY if repo in COPY_NOT_IGNORED else IGNORES)
        text = ENVS.get(repo) or (OWN if repo in ccl.DONE else URL)
        (folder / ".env").write_text(text.format(
            admin=admin, pw=pw, db=db, login=login, own=own, on_admin=ccl.with_login(here, admin, pw),
            on_flypgadmin=ccl.with_login(here, "flypgadmin", pw), on_its_own=ccl.with_login(here, login, own),
            on_its_own_database=ccl.with_login("postgresql://localhost:15432/recall_blast_radius", login, own),
            on_another_server=ccl.with_login("postgresql://localhost:15433/csi", "competitive_shelf_intelligence", "x")))
        if repo in {m.repo for m in ccl.MOVES}:
            (folder / "fly.toml").write_text(f'app = "{app_of(repo)}"\n')
            apps[app_of(repo)] = {"state": "suspended", "DATABASE_URL": ccl.with_login(f"postgres://db.internal:5432/{db}?sslmode=disable", login, own)}
    (root / "fly.json").write_text(json.dumps(apps))
    return [sys.executable, str(Path(__file__).resolve()), str(root / "fly.json")]


def flyctl(state: Path, args: list[str]) -> int:
    apps = json.loads(state.read_text())
    app = args[args.index("-a") + 1] if "-a" in args else ""
    if args[:2] == ["apps", "list"]:
        print(json.dumps([{"Name": "edi-reconciliation-tool"}] + [{"Name": a} for a in apps]))
    elif args[:2] == ["secrets", "import"]:
        apps.setdefault(app, {})["imported"] = sys.stdin.read()
        state.write_text(json.dumps(apps))
    elif args[:2] == ["machine", "list"]:
        print(json.dumps([{"id": "m1", "state": apps[app]["state"]}]))
    elif args[:2] == ["machine", "start"]:
        apps[app]["state"] = "started"
        state.write_text(json.dumps(apps))
    elif args[:2] == ["ssh", "console"] and args[args.index("-C") + 1] == "printenv DATABASE_URL":
        if apps[app]["state"] != "started":
            print(f"Error: machine m1 in app {app} is suspended.", file=sys.stderr)  # flyctl's own words, 2026-12-24
            return 1
        print(apps[app]["DATABASE_URL"] + "\r")
    else:
        print(f"no such command here: {args[:2]}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(flyctl(Path(sys.argv[1]), sys.argv[2:]))
