"""PROTOTYPE ONLY: password hashing with scrypt (Python standard library).

Supabase Auth takes over passwords later, and this file is then deleted.
"""

import hashlib
import hmac
import os

_N, _R, _P = 2**14, 8, 1


def _derive(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode("utf-8"), salt=salt, n=_N, r=_R, p=_P)


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    return f"{salt.hex()}${_derive(password, salt).hex()}"


def verify_password(password: str, stored: str) -> bool:
    salt_hex, expected_hex = stored.split("$")
    return hmac.compare_digest(_derive(password, bytes.fromhex(salt_hex)).hex(), expected_hex)


# Used when the email is unknown, so that login takes the same time either way.
DUMMY_HASH = hash_password("not-a-real-password")
