"""Only immutable Actor values are exposed to synchronous route handlers."""

from typing import cast
from urllib.parse import urlsplit

from fastapi import Request

from evidoc.auth.context import Actor
from evidoc.auth.errors import AuthFailure
from evidoc.auth.service import AuthResources


def resources(request: Request) -> AuthResources:
    return cast(AuthResources, request.app.state.auth)


def auth_request_guard(request: Request) -> None:
    policy = resources(request).policy
    if request.url.hostname != urlsplit(policy.origin).hostname or request.url.query:
        raise AuthFailure(400)
    if request.method == "POST":
        try:
            size = int(request.headers.get("content-length", "0"))
        except ValueError:
            raise AuthFailure(400) from None
        if not 0 <= size <= 4096:
            raise AuthFailure(413)


async def current_actor(request: Request) -> Actor:
    auth = resources(request)
    return await auth.actor(request.cookies.get(auth.policy.session_cookie))
