"""Opens the application on your own phone, through a private network of Tailscale.

Tailscale passes an HTTPS address of the private network on to this computer. The application still
answers only this computer. `--off` takes the address away again.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import place
from place import PHONE_ADDRESS, PHONE_SETTING, WEB_PORT, ProblemError, run_as_script, say

TARGET = f"http://127.0.0.1:{WEB_PORT}"
HTTPS = "--https=443"


def tailscale() -> str:
    # A terminal that was open during the installation does not know the new PATH.
    usual = Path(os.environ.get("PROGRAMFILES", "")) / "Tailscale" / "tailscale.exe"
    found = shutil.which("tailscale") or (str(usual) if usual.is_file() else None)
    if found is None:
        raise ProblemError("Install Tailscale first: https://tailscale.com/download")
    return found


def ask(program: str, *question: str) -> dict[str, Any]:
    done = subprocess.run(
        [program, *question, "--json"], capture_output=True, encoding="utf-8", timeout=30
    )
    if done.returncode != 0:
        raise ProblemError(f"Tailscale does not answer: {done.stderr.strip()}")
    return json.loads(done.stdout.strip() or "null") or {}


def address_in(status: dict[str, Any]) -> str:
    if status.get("BackendState") != "Running":
        raise ProblemError("Open Tailscale on this computer and sign in first.")
    address = f"https://{status['Self'].get('DNSName', '').rstrip('.').lower()}"
    if not PHONE_ADDRESS.fullmatch(address):
        raise ProblemError("Turn on MagicDNS first: https://login.tailscale.com/admin/dns")
    return address


def must_be_free(served: dict[str, Any], address: str) -> None:
    """What another program passes on stays as it is, and nothing here may be public."""
    host = f"{address.removeprefix('https://')}:443"
    if served.get("AllowFunnel", {}).get(host):
        raise ProblemError("Tailscale Funnel makes this address public. Turn it off first.")
    handlers = served.get("Web", {}).get(host, {}).get("Handlers", {})
    if any(item.get("Proxy", "").rstrip("/") != TARGET for item in handlers.values()):
        raise ProblemError("Tailscale already uses this address for something else.")


def with_address(text: str, address: str) -> str:
    """The settings file with this address, or without one. All other lines stay."""
    kept = [line for line in text.splitlines() if line.partition("=")[0].strip() != PHONE_SETTING]
    if address:
        kept.append(f"{PHONE_SETTING}={address}")
    return "".join(f"{line}\n" for line in kept)


def save(address: str) -> None:
    file = place.ROOT / ".env"
    text = file.read_text(encoding="utf-8") if file.exists() else ""
    file.write_text(with_address(text, address), encoding="utf-8")


def serve(program: str, *how: str) -> None:
    # It shows its own questions, such as a link to allow HTTPS the first time.
    if subprocess.run([program, "serve", *how]).returncode != 0:
        raise ProblemError("Tailscale could not do that. The lines above say why.")


def main() -> None:
    program = tailscale()
    address = address_in(ask(program, "status"))
    must_be_free(ask(program, "serve", "status"), address)
    if "--off" in sys.argv:
        serve(program, HTTPS, "off")
        save("")
        say("The phone has no way in anymore. Start GradeOrSell again.")
        return
    serve(program, "--bg", HTTPS, TARGET)
    save(address)
    say(f"\n  On your phone, with Tailscale turned on: {address}\n  Start GradeOrSell again.\n")


if __name__ == "__main__":
    run_as_script(main)
