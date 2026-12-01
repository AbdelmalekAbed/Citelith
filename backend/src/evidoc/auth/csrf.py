"""Explicit pre-login/session CSRF; source trust never comes from forwarding headers."""

import hmac
from urllib.parse import urlsplit

from fastapi import Request

from evidoc.auth.config import AuthPolicy
from evidoc.auth.errors import AuthFailure
from evidoc.auth.tokens import digest, valid_token


def source_allowed(request: Request, policy: AuthPolicy, *, required: bool = True) -> None:
    origin, referer = request.headers.get("origin"), request.headers.get("referer")
    if origin is not None:
        if origin != policy.origin:
            raise AuthFailure(403)
    elif referer is not None:
        try:
            value = urlsplit(referer)
        except ValueError:
            raise AuthFailure(403) from None
        if "@" in value.netloc or f"{value.scheme}://{value.netloc}" != policy.origin:
            raise AuthFailure(403)
    elif required or request.headers.get("sec-fetch-site") == "cross-site":
        raise AuthFailure(403)


def csrf_matches(raw: str | None, stored: str) -> bool:
    return raw is not None and valid_token(raw) and hmac.compare_digest(digest(raw), stored)
