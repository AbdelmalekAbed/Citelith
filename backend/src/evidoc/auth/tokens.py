"""Opaque 256-bit credentials; only digests may cross the database boundary."""

import hashlib
import re
import secrets


def fresh_token() -> str:
    return secrets.token_urlsafe(32)


def digest(token: str) -> str:
    return hashlib.sha256(token.encode("ascii")).hexdigest()


def valid_token(token: str | None) -> bool:
    return (
        token is not None
        and len(token) == 43
        and re.fullmatch(r"[A-Za-z0-9_-]{43}", token) is not None
    )
