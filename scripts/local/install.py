"""Sets GradeOrSell up on this computer without Docker. Safe to run again.

Needs Python 3.12 or newer, Node.js, Git and PostgreSQL. Everything else goes into .local.
"""

import json
import os
import subprocess
import venv
from pathlib import Path
from typing import Any
from xml.sax.saxutils import quoteattr

import database
from place import (
    API,
    APP_PASSWORD,
    CLUSTER,
    DATA,
    DATABASE,
    DATABASE_PORT,
    IS_WINDOWS,
    OWNER,
    OWNER_PASSWORD,
    PYTHON,
    ROOT,
    TOOLS,
    WEB,
    in_environment,
    must_be_stopped,
    program,
    run_as_script,
    say,
)

TASKS = {
    "GradeOrSell": "start.py",
    "GradeOrSell: back up now": "backup.py",
    "GradeOrSell: restore a backup": "restore.py",
    "GradeOrSell: update": "update.py",
    "GradeOrSell: open on the phone": "phone.py",
    "GradeOrSell: move to a server": "move.py",
}


def run(*command: object, cwd: Path = ROOT, **variables: str) -> None:
    subprocess.run([str(part) for part in command], cwd=cwd, check=True, env=os.environ | variables)


def install_packages() -> None:
    if not in_environment(TOOLS, "python").exists():
        venv.create(TOOLS, with_pip=True)
    tools = in_environment(TOOLS, "python")
    run(tools, "-m", "pip", "install", "--quiet", "uv==0.11.32", "fakeredis[lua]==2.42.0")
    run(
        in_environment(TOOLS, "uv"), "sync", "--locked", "--compile-bytecode", cwd=API,
        UV_CACHE_DIR=str(DATA / "uv-cache"), UV_PYTHON_INSTALL_DIR=str(DATA / "python"),
    )  # fmt: skip
    wanted = json.loads((WEB / "package.json").read_text(encoding="utf-8"))["packageManager"]
    run(program("npm"), "install", "--silent", "--no-audit", "--prefix", DATA / "pnpm", wanted)
    pnpm = DATA / "pnpm" / "node_modules" / "pnpm" / "bin" / "pnpm.cjs"
    run(program("node"), pnpm, "install", "--frozen-lockfile", cwd=WEB, CI="true")


def create_database() -> None:
    if not CLUSTER.exists():
        # Not in a temporary folder: initdb gives up an administrator's rights, and Windows
        # then does not let it in there.
        password = DATA / "password"
        password.write_text(OWNER_PASSWORD)
        try:
            database.postgres(
                "initdb", "-D", CLUSTER, "-U", OWNER, f"--pwfile={password}",
                "--auth=scram-sha-256", "--encoding=UTF8", "--locale=C",
            )  # fmt: skip
        finally:
            password.unlink()
        with (CLUSTER / "postgresql.conf").open("a", encoding="utf-8") as settings:
            settings.write(f"\nport = {DATABASE_PORT}\nlisten_addresses = '127.0.0.1'\n")
            if not IS_WINDOWS:
                settings.write("unix_socket_directories = ''\n")
    with database.running():
        name = "SELECT count(*) FROM pg_database WHERE datname = :'name'"
        if database.query(name, database="postgres", name=DATABASE) == "0":
            database.postgres("createdb", DATABASE, database="postgres")
            roles = ROOT / "infrastructure" / "docker" / "postgres" / "roles.sql"
            database.query(roles.read_text(encoding="utf-8"), app_password=APP_PASSWORD)


def add_to_editors() -> None:
    """Buttons in VS Code and PyCharm. Other entries in the same file stay."""
    file = ROOT / ".vscode" / "launch.json"
    try:
        launch: dict[str, Any] = json.loads(file.read_text(encoding="utf-8"))
    except FileNotFoundError:
        launch = {"version": "0.2.0", "configurations": []}
    except ValueError:
        say(f"{file} has comments, so it was left alone.")
        return
    others = [item for item in launch.get("configurations", []) if item.get("name") not in TASKS]
    python = PYTHON.relative_to(ROOT).as_posix()
    launch["configurations"] = [
        *(
            {
                "name": name,
                "type": "debugpy",
                "request": "launch",
                "program": f"${{workspaceFolder}}/scripts/local/{script}",
                "python": f"${{workspaceFolder}}/{python}",
                "cwd": "${workspaceFolder}",
                "console": "integratedTerminal",
                "subProcess": False,
            }
            for name, script in TASKS.items()
        ),
        *others,
    ]
    file.parent.mkdir(exist_ok=True)
    file.write_text(json.dumps(launch, indent=2) + "\n", encoding="utf-8")
    folder = ROOT / ".idea" / "runConfigurations"
    folder.mkdir(parents=True, exist_ok=True)
    for name, script in TASKS.items():
        options = {
            "SDK_HOME": f"$PROJECT_DIR$/{python}",
            "WORKING_DIRECTORY": "$PROJECT_DIR$",
            "IS_MODULE_SDK": "false",
            "SCRIPT_NAME": f"$PROJECT_DIR$/scripts/local/{script}",
            "EMULATE_TERMINAL": "true",
        }
        lines = [f'    <option name="{key}" value="{value}" />' for key, value in options.items()]
        file_name = "GradeOrSell" if script == "start.py" else f"GradeOrSell_{Path(script).stem}"
        (folder / f"{file_name}.xml").write_text(
            '<component name="ProjectRunConfigurationManager">\n'
            f'  <configuration default="false" name={quoteattr(name)} '
            'type="PythonConfigurationType" factoryName="Python">\n'
            + "\n".join(lines)
            + '\n    <method v="2" />\n  </configuration>\n</component>\n',
            encoding="utf-8",
        )


def main() -> None:
    must_be_stopped()
    DATA.mkdir(parents=True, exist_ok=True)
    say("Installing packages. The first time takes a few minutes.")
    install_packages()
    create_database()
    add_to_editors()
    say("Ready. Start it with F5 in VS Code, the green button in PyCharm, or:")
    say(f"  {PYTHON} scripts/local/start.py")


if __name__ == "__main__":
    run_as_script(main)
