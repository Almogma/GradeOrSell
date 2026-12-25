"""Notifications to a browser: the encryption of RFC 8291 and the signature of RFC 8292."""

import base64
import json
import os
from dataclasses import dataclass
from datetime import datetime, timedelta
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pydantic import SecretStr

_CURVE = ec.SECP256R1()
_ORDER = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
_RECORD_SIZE = 4096
_LAST_RECORD = b"\x02"
_KEEP_SECONDS = 24 * 3600
_SIGNATURE_LIFE = timedelta(hours=12)

_SERVICES = (
    "fcm.googleapis.com",
    ".push.services.mozilla.com",
    ".push.apple.com",
    ".notify.windows.com",
)
"""The browser says where to send. Only the browser makers' own services are accepted, so a
made-up subscription cannot make our server call an address of somebody's choice."""


@dataclass(frozen=True)
class Subscription:
    endpoint: str
    p256dh: str
    auth: str


def encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def decode(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def is_known_service(endpoint: str) -> bool:
    try:
        parts = urlsplit(endpoint)
        has_port = parts.port is not None
    except ValueError:
        return False
    host = parts.hostname or ""
    return (
        parts.scheme == "https"
        and not has_port
        and "@" not in parts.netloc
        and any(host == name or (name[0] == "." and host.endswith(name)) for name in _SERVICES)
    )


def is_usable(subscription: Subscription) -> bool:
    try:
        ec.EllipticCurvePublicKey.from_encoded_point(_CURVE, decode(subscription.p256dh))
        return is_known_service(subscription.endpoint) and len(decode(subscription.auth)) == 16
    except ValueError:
        return False


def server_key(secret: SecretStr) -> ec.EllipticCurvePrivateKey:
    """Made from the server's secret, so there is no other key to keep. Subscriptions stop
    working when the secret changes, and the browser has to subscribe again."""
    seed = _derive(b"", secret.get_secret_value().encode(), b"web push server key", 48)
    return ec.derive_private_key(int.from_bytes(seed) % (_ORDER - 1) + 1, _CURVE)


def encode_public_key(key: ec.EllipticCurvePrivateKey) -> str:
    return encode(_point(key.public_key()))


def encrypt(
    subscription: Subscription,
    content: bytes,
    *,
    key: ec.EllipticCurvePrivateKey | None = None,
    salt: bytes | None = None,
) -> bytes:
    """Only the browser that subscribed can read the result. The key and the salt are new for
    every message, and are arguments only so that the example of the RFC can be checked."""
    key = key or ec.generate_private_key(_CURVE)
    salt = salt or os.urandom(16)
    theirs = decode(subscription.p256dh)
    ours = _point(key.public_key())
    shared = key.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(_CURVE, theirs))
    secret = _derive(decode(subscription.auth), shared, b"WebPush: info\x00" + theirs + ours, 32)
    content_key = _derive(salt, secret, b"Content-Encoding: aes128gcm\x00", 16)
    nonce = _derive(salt, secret, b"Content-Encoding: nonce\x00", 12)
    header = salt + _RECORD_SIZE.to_bytes(4) + len(ours).to_bytes(1) + ours
    return header + AESGCM(content_key).encrypt(nonce, content + _LAST_RECORD, None)


def headers(
    key: ec.EllipticCurvePrivateKey, subscription: Subscription, contact: str, now: datetime
) -> dict[str, str]:
    parts = urlsplit(subscription.endpoint)
    claims = {
        "aud": f"{parts.scheme}://{parts.netloc}",
        "exp": int((now + _SIGNATURE_LIFE).timestamp()),
        "sub": contact,
    }
    unsigned = ".".join(
        encode(json.dumps(part, separators=(",", ":")).encode())
        for part in ({"typ": "JWT", "alg": "ES256"}, claims)
    )
    r, s = decode_dss_signature(key.sign(unsigned.encode(), ec.ECDSA(hashes.SHA256())))
    signature = encode(r.to_bytes(32) + s.to_bytes(32))
    return {
        "Authorization": f"vapid t={unsigned}.{signature}, k={encode_public_key(key)}",
        "Content-Encoding": "aes128gcm",
        "Content-Type": "application/octet-stream",
        "TTL": str(_KEEP_SECONDS),
    }


def _point(key: ec.EllipticCurvePublicKey) -> bytes:
    return key.public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )


def _derive(salt: bytes, secret: bytes, info: bytes, length: int) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=length, salt=salt, info=info).derive(secret)
