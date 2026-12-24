"""Administration commands: `python -m gradeorsell.cli --help`."""

import argparse
import getpass
import json
import sys

from gradeorsell import models  # noqa: F401
from gradeorsell.core.db import session_scope
from gradeorsell.core.errors import AppError
from gradeorsell.main import create_app
from gradeorsell.modules.identity import service


def _read_password() -> str:
    """Ask for it, or read one line from a pipe. Never an argument: those are visible to others."""
    password = (
        getpass.getpass("Password: ") if sys.stdin.isatty() else sys.stdin.readline().rstrip("\n")
    )
    if not 12 <= len(password) <= 128:
        raise SystemExit("The password must have 12 to 128 characters.")
    return password


def main() -> None:
    parser = argparse.ArgumentParser(prog="gradeorsell")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("export-openapi", help="print the API description")
    create = commands.add_parser("create-user", help="create an account")
    create.add_argument("email")
    create.add_argument("--name", required=True)
    create.add_argument("--admin", action="store_true")
    reset = commands.add_parser("reset-password", help="set a new password and end all sessions")
    reset.add_argument("email")
    args = parser.parse_args()

    if args.command == "export-openapi":
        print(json.dumps(create_app().openapi(), indent=2, ensure_ascii=False))
        return
    password = _read_password()
    try:
        with session_scope() as session:
            if args.command == "create-user":
                service.create_user(
                    session,
                    email=args.email,
                    password=password,
                    display_name=args.name,
                    is_admin=args.admin,
                )
            else:
                service.reset_password(session, email=args.email, new=password)
    except AppError as error:
        raise SystemExit(error.message) from error
    print("Done.")


if __name__ == "__main__":
    main()
