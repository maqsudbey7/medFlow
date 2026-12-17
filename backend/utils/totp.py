"""RFC 6238 time-based one-time passwords (SHA-1, 6 digits, 30 s), as authenticator apps expect."""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode()


def code_at(secret: str, moment: float) -> str:
    digest = hmac.new(base64.b32decode(secret), struct.pack(">Q", int(moment // 30)),
                      hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    number = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f"{number % 1_000_000:06d}"


def verify(secret: str, code: str, moment: float | None = None) -> bool:
    now = time.time() if moment is None else moment
    return any(hmac.compare_digest(code_at(secret, now + step * 30), code)
               for step in (-1, 0, 1))


def uri(secret: str, account: str) -> str:
    return f"otpauth://totp/MedFlow:{quote(account)}?secret={secret}&issuer=MedFlow"
