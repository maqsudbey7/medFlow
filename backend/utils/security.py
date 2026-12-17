import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import Argon2Error, InvalidHashError

_hasher = PasswordHasher()  # Argon2id, library defaults (RFC 9106 low-memory profile)
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    # Verify against a dummy hash for unknown users so timing does not reveal accounts.
    try:
        _hasher.verify(password_hash or _DUMMY_HASH, password)
    except (Argon2Error, InvalidHashError):
        return False
    return password_hash is not None


_COMMON = {"1234567890", "0123456789", "password123", "qwertyuiop", "1q2w3e4r5t",
           "password1234", "admin12345", "qwerty12345", "parol12345", "stomatolog"}


def is_weak_password(password: str) -> bool:
    return password.lower() in _COMMON or len(set(password)) < 4


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()
