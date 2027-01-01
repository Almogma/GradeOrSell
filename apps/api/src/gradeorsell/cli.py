"""Administration commands: `python -m gradeorsell.cli --help`."""

import argparse
import getpass
import json
import sys
from pathlib import Path

from cryptography.fernet import InvalidToken
from pydantic import SecretStr

from gradeorsell import models  # noqa: F401
from gradeorsell.core.config import DEVELOPMENT_KEY, get_settings
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.core.errors import AppError
from gradeorsell.core.log_files import read as read_logs
from gradeorsell.core.storage import BucketStorage, FileStorage, copy_missing
from gradeorsell.main import create_app
from gradeorsell.modules.buying import collect as buying
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.graded_sales import collect as graded_sales
from gradeorsell.modules.graded_sales.registry import SALES
from gradeorsell.modules.identity import service, two_factor
from gradeorsell.modules.market_sales import service as market_sales
from gradeorsell.modules.market_sales.registry import TRANSACTIONS
from gradeorsell.modules.marketplaces.registry import PROVIDERS, enabled_providers
from gradeorsell.modules.messaging import service as messaging
from gradeorsell.modules.pricing import comparing
from gradeorsell.modules.pricing import service as pricing
from gradeorsell.modules.pricing.history import fill
from gradeorsell.modules.pricing.sync import match_all_workspaces, sync
from gradeorsell.self_check import broken_pages


def _read_password() -> str:
    """Ask for it, or read one line from a pipe. Never an argument: those are visible to others."""
    password = (
        getpass.getpass("Password: ") if sys.stdin.isatty() else sys.stdin.readline().rstrip("\n")
    )
    if not 12 <= len(password) <= 128:
        raise SystemExit("The password must have 12 to 128 characters.")
    return password


def _settle_in() -> None:
    """Make a database that came from a local installation belong to this server."""
    old, new = SecretStr(DEVELOPMENT_KEY), get_settings().secrets_key
    try:
        with session_scope() as session:
            two_factor.change_key(session, old, new)
            for workspace_id in service.workspace_ids(session):
                messaging.change_key(session, workspace_id, old, new)
            service.end_all_sessions(session)
    except InvalidToken as error:
        raise SystemExit("Its secrets were encrypted with another key.") from error


def _compare(key: str, *, is_stored: bool) -> None:
    """Numbers only, because the cards are private. Nobody sees the source before it is on."""
    provider = PROVIDERS[key]()
    if not is_stored:
        for part in provider.parts():
            print(f"{provider.name}, part {part}: {sync(provider, part)}", flush=True)
    found: list[comparing.Pair] = []
    with session_scope() as session:
        workspaces, rates = service.workspace_ids(session), currencies.latest(session)
    for workspace_id in workspaces:
        with session_scope() as session:
            bind_workspace(session, workspace_id)
            found += comparing.pairs(session, workspace_id, provider, rates)
    print(comparing.describe(comparing.summarize(found)))


def _show_logs(*, last: int, text: str, only_problems: bool) -> None:
    directory = Path(get_settings().log_directory)
    if not get_settings().log_directory or not directory.is_dir():
        raise SystemExit("There are no log files. GOS_LOG_DIRECTORY says where to keep them.")
    for line in read_logs(directory, last=last, text=text, only_problems=only_problems):
        print(line)


def _check_pages() -> None:
    opened, broken = broken_pages()
    if broken:
        raise SystemExit("These do not open:\n" + "\n".join(broken))
    print(f"{opened} pages of data opened.")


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
    unlock = commands.add_parser(
        "turn-off-two-factor", help="for a user who lost the phone and the recovery codes"
    )
    unlock.add_argument("email")
    prices = commands.add_parser("sync-prices", help="fetch prices from the enabled sources now")
    prices.add_argument("--part", action="append", help="only this part of the source")
    prices.add_argument(
        "--trust",
        action="store_true",
        help="also prices that look wrong. Only after a look at the source itself",
    )
    history = commands.add_parser("fill-price-history", help="fetch past prices now")
    history.add_argument("--days", type=int, default=100, help="at most this many files")
    purge = commands.add_parser("purge-prices", help="delete everything from one price source")
    purge.add_argument("provider", choices=sorted(PROVIDERS))
    compare = commands.add_parser(
        "compare-prices",
        help="fetch a source that may be off, and compare it with the prices in use",
    )
    compare.add_argument("provider", choices=sorted(PROVIDERS))
    compare.add_argument("--stored", action="store_true", help="without fetching it again")
    commands.add_parser(
        "purge-graded-sales", help="delete all sales that were collected from a source"
    )
    raw_sales = commands.add_parser(
        "purge-market-sales", help="delete all single raw sales from a source"
    )
    raw_sales.add_argument("provider", choices=sorted(TRANSACTIONS))
    commands.add_parser(
        "copy-photos", help="copy the photos of this server into the bucket, which stays in use"
    )
    commands.add_parser(
        "settle-in", help="after a local installation moved here: see scripts/receive.sh"
    )
    commands.add_parser(
        "check-pages", help="open every list with the data of this server, and name what fails"
    )
    logs = commands.add_parser("logs", help="show what the log files of the last weeks say")
    logs.add_argument("--problems", action="store_true", help="only warnings and errors")
    logs.add_argument("--find", default="", help="only lines with this text, such as a request ID")
    logs.add_argument("--last", type=int, default=100, help="at most this many lines")
    args = parser.parse_args()

    if args.command == "export-openapi":
        print(json.dumps(create_app().openapi(), indent=2, ensure_ascii=False))
        return
    if args.command == "logs":
        _show_logs(last=args.last, text=args.find, only_problems=args.problems)
        return
    if args.command == "check-pages":
        _check_pages()
        return
    if args.command == "settle-in":
        _settle_in()
        return
    if args.command == "sync-prices":
        for provider in enabled_providers(get_settings()):
            for part in args.part or provider.parts():
                print(
                    f"{provider.name}, part {part}: {sync(provider, part, is_trusted=args.trust)}",
                    flush=True,
                )
        print(f"Matched the cards of {match_all_workspaces()} users.")
        return
    if args.command == "compare-prices":
        _compare(args.provider, is_stored=args.stored)
        return
    if args.command == "fill-price-history":
        for provider in enabled_providers(get_settings()):
            print(f"{provider.name}: {fill(provider, limit=args.days)} days added.")
        return
    if args.command == "copy-photos":
        settings = get_settings()
        if not settings.photo_bucket:
            raise SystemExit("Set GOS_PHOTO_BUCKET first.")
        copied = copy_missing(FileStorage(settings.photo_directory), BucketStorage(settings))
        print(f"Copied {copied} photos.")
        return
    if args.command == "purge-prices":
        with session_scope() as session:
            print(f"Deleted {pricing.purge(session, args.provider)} products.")
        return
    if args.command == "purge-graded-sales":
        buying.purge()
        print(f"Deleted {graded_sales.purge()} sales.")
        with session_scope() as session:
            for key in SALES:
                print(f"{key}: {market_sales.purge(session, key)} of the market.")
        return
    if args.command == "purge-market-sales":
        with session_scope() as session:
            print(f"Deleted {market_sales.purge(session, args.provider)} sales.")
        return
    try:
        if args.command == "turn-off-two-factor":
            with session_scope() as session:
                two_factor.remove(session, service.user_with_email(session, args.email))
            print("Done.")
            return
        password = _read_password()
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
