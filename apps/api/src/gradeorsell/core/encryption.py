"""Encryption of the few secrets that must be readable again, unlike passwords."""

import base64
import hashlib

from cryptography.fernet import Fernet
from pydantic import SecretStr


def _cipher(key: SecretStr) -> Fernet:
    # The key is long and random, so a fast hash is enough to give it the right shape.
    digest = hashlib.sha256(key.get_secret_value().encode()).digest()
    return Fernet(base64.urlsafe_b64encode(digest))


def encrypt(key: SecretStr, text: str) -> str:
    return _cipher(key).encrypt(text.encode()).decode()


def encrypt_again(old: SecretStr, new: SecretStr, encrypted: str) -> str:
    """The same text for another key. Raises InvalidToken like `decrypt`."""
    return encrypt(new, decrypt(old, encrypted))


def decrypt(key: SecretStr, encrypted: str) -> str:
    """Raises cryptography.fernet.InvalidToken when the key is not the one that encrypted it."""
    return _cipher(key).decrypt(encrypted).decode()
