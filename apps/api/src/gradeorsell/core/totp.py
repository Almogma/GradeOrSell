"""Time-based one-time codes (RFC 6238), as authenticator apps on phones make them."""

import base64
import hashlib
import hmac
import secrets
from datetime import datetime
from urllib.parse import quote, urlencode

DIGITS = 6
STEP_SECONDS = 30
_SECRET_BYTES = 20
_ALLOWED_DRIFT = 1
"""Steps before and after now, for clocks that differ and codes typed slowly."""


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(_SECRET_BYTES)).decode()


def step_at(moment: datetime) -> int:
    return int(moment.timestamp()) // STEP_SECONDS


def code_for(secret: str, step: int) -> str:
    digest = hmac.digest(base64.b32decode(secret), step.to_bytes(8), hashlib.sha1)
    offset = digest[-1] & 0x0F
    number = int.from_bytes(digest[offset : offset + 4]) & 0x7FFF_FFFF
    return str(number % 10**DIGITS).zfill(DIGITS)


def matching_step(secret: str, code: str, now: datetime) -> int | None:
    """The step this code belongs to, so that the caller can refuse to accept it twice."""
    current = step_at(now)
    for step in range(current - _ALLOWED_DRIFT, current + _ALLOWED_DRIFT + 1):
        if hmac.compare_digest(code_for(secret, step).encode(), code.encode()):
            return step
    return None


def setup_uri(secret: str, *, issuer: str, account: str) -> str:
    """What authenticator apps read from a QR code or open as a link."""
    label = quote(f"{issuer}:{account}", safe="")
    parameters = {"secret": secret, "issuer": issuer, "digits": DIGITS, "period": STEP_SECONDS}
    return f"otpauth://totp/{label}?{urlencode(parameters)}"
