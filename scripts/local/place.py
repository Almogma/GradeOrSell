"""Where everything of the local installation is, and how to run it."""

import os
import shutil
import socket
import sys
from collections.abc import Callable
from io import TextIOWrapper
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API, WEB = ROOT / "apps" / "api", ROOT / "apps" / "web"
HERE = Path(__file__).resolve().parent
# The database, the photos and the tools. Private, and not part of the repository.
DATA = Path(os.environ.get("GOS_LOCAL_FOLDER", ROOT / ".local"))
DATABASE = os.environ.get("GOS_LOCAL_DATABASE", "gradeorsell")
CLUSTER = DATA / "postgres"
PHOTOS = DATA / f"photos-{DATABASE}"

IS_WINDOWS = sys.platform == "win32"
# A console program must not open a window of its own, or get the Ctrl+C that is meant for us.
APART = 0x08000200 if IS_WINDOWS else 0

DATABASE_PORT, REDIS_PORT, API_PORT, WEB_PORT = (
    int(os.environ.get(f"GOS_LOCAL_{name}_PORT", usual))
    for name, usual in (("DATABASE", 5440), ("REDIS", 6390), ("API", 8000), ("WEB", 3000))
)
URL = f"http://localhost:{WEB_PORT}"
OWNER = "gradeorsell_owner"
# Not secrets. The database answers only this computer.
OWNER_PASSWORD, APP_PASSWORD = "owner", "app"


class ProblemError(Exception):
    """Something that the person at the computer can solve. The text says how."""


def in_environment(environment: Path, program: str) -> Path:
    """A program of a Python environment."""
    if IS_WINDOWS:
        return environment / "Scripts" / f"{program}.exe"
    return environment / "bin" / program


PYTHON = in_environment(API / ".venv", "python")
TOOLS = DATA / "tools"


def database_url(user: str, password: str) -> str:
    return f"postgresql+psycopg://{user}:{password}@127.0.0.1:{DATABASE_PORT}/{DATABASE}"


def settings() -> dict[str, str]:
    """The GOS_ settings of the .env file, then those of the terminal."""
    found = {"GOS_PRICE_PROVIDERS": "tcgcsv,cardmarket", "GOS_GRADED_SALES": "assetra,oneprice"}
    file = ROOT / ".env"
    if file.exists():
        for line in file.read_text(encoding="utf-8").splitlines():
            name, is_setting, value = line.strip().partition("=")
            if is_setting and name.startswith("GOS_"):
                found[name] = value.strip().strip("\"'")
    return found | {name: value for name, value in os.environ.items() if name.startswith("GOS_")}


def environment() -> dict[str, str]:
    return {
        **os.environ,
        "PYTHONUTF8": "1",
        "PYTHONUNBUFFERED": "1",
        "NEXT_TELEMETRY_DISABLED": "1",
        "GOS_LOG_JSON": "false",
        **settings(),
        "GOS_ENVIRONMENT": "development",
        "GOS_DATABASE_URL": database_url("gradeorsell_app", APP_PASSWORD),
        "GOS_REDIS_URL": f"redis://127.0.0.1:{REDIS_PORT}/0",
        "GOS_PHOTO_DIRECTORY": str(PHOTOS),
        "GOS_PUBLIC_ORIGIN": URL,
        "API_INTERNAL_URL": f"http://127.0.0.1:{API_PORT}",
    }


def is_open(port: int) -> bool:
    with socket.socket() as probe:
        probe.settimeout(0.5)
        return probe.connect_ex(("127.0.0.1", port)) == 0


def must_be_stopped() -> None:
    if is_open(API_PORT) or is_open(WEB_PORT):
        raise ProblemError("Stop GradeOrSell first: Ctrl+C or the stop button where it runs.")


def program(name: str) -> str:
    # Beside npm.cmd is a file "npm" for other systems. Python 3.12.0 finds that one first.
    names = (f"{name}.exe", f"{name}.cmd") if IS_WINDOWS else (name,)
    found = next(filter(None, map(shutil.which, names)), None)
    if found is None:
        raise ProblemError(f"'{name}' is not installed, or not on the PATH.")
    return found


def say(text: str) -> None:
    print(text, flush=True)


def run_as_script(main: Callable[[], None]) -> None:
    """Show a problem as one sentence instead of a page of code."""
    if isinstance(sys.stdout, TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        main()
    except ProblemError as problem:
        sys.exit(str(problem))
    except KeyboardInterrupt:
        sys.exit("Stopped.")
