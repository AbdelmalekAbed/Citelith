"""ASGI-only experiment: no route is mounted on the production application."""

import hmac
import logging
from collections import deque
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta
from time import monotonic
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import Depends, FastAPI, Form, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.security import OAuth2PasswordRequestForm
from fastapi_users.authentication import AuthenticationBackend, CookieTransport
from sqlalchemy import func, select
from starlette.middleware.trustedhost import TrustedHostMiddleware

from evidoc_auth_spike.models import Preauth, User
from evidoc_auth_spike.security import (
    Actor,
    HashedStrategy,
    Resources,
    digest,
    fresh_token,
    valid_token,
)

logger = logging.getLogger("evidoc.auth_spike")


@dataclass(frozen=True)
class Profile:
    origin: str = "https://spike.example"
    session_seconds: int = 3600

    def __post_init__(self) -> None:
        value = urlsplit(self.origin)
        if (
            value.scheme not in {"http", "https"}
            or not value.hostname
            or value.username
            or value.password
            or value.path
            or value.query
            or value.fragment
            or (value.scheme == "http" and value.hostname not in {"127.0.0.1", "localhost"})
        ):
            raise ValueError("Only explicit loopback HTTP or an HTTPS origin is allowed")

    @property
    def secure(self) -> bool:
        return urlsplit(self.origin).scheme == "https"

    @property
    def session_cookie(self) -> str:
        return "__Host-evidoc_spike" if self.secure else "evidoc_spike_local"

    @property
    def preauth_cookie(self) -> str:
        return "__Host-evidoc_preauth" if self.secure else "evidoc_preauth_local"


def source_allowed(request: Request, profile: Profile, *, required: bool = True) -> None:
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")
    if origin is not None:
        if origin != profile.origin:
            raise HTTPException(403)
    elif referer is not None:
        try:
            parsed = urlsplit(referer)
        except ValueError:
            raise HTTPException(403) from None
        if (
            parsed.username
            or parsed.password
            or f"{parsed.scheme}://{parsed.netloc}" != profile.origin
        ):
            raise HTTPException(403)
    elif required or request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403)


def csrf_matches(value: str | None, expected: str) -> bool:
    return valid_token(value) and value is not None and hmac.compare_digest(digest(value), expected)


def create_app(resources: Resources, profile: Profile | None = None) -> FastAPI:
    profile = profile or Profile()
    transport = CookieTransport(
        cookie_name=profile.session_cookie,
        cookie_max_age=profile.session_seconds,
        cookie_path="/",
        cookie_domain=None,
        cookie_secure=profile.secure,
        cookie_httponly=True,
        cookie_samesite="lax",
    )

    async def strategy_factory() -> AsyncIterator[HashedStrategy]:
        async with resources.sessions() as db:
            yield HashedStrategy(db, profile.session_seconds)

    backend = AuthenticationBackend[User, UUID]("spike", transport, strategy_factory)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            await resources.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, openapi_url=None, redoc_url=None)
    hostname = urlsplit(profile.origin).hostname
    assert hostname is not None
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[hostname])
    limits: dict[str, deque[float]] = {"bootstrap": deque(), "login": deque()}

    def admit(key: str, maximum: int) -> None:
        window = limits[key]
        now = monotonic()
        while window and window[0] < now - 60:
            window.popleft()
        if len(window) >= maximum:
            raise HTTPException(429)
        window.append(now)

    @app.middleware("http")
    async def safe_boundary(request: Request, call_next: object) -> Response:
        from collections.abc import Awaitable, Callable
        from typing import cast

        proceed = cast(Callable[[Request], Awaitable[Response]], call_next)
        try:
            if request.url.query:
                response: Response = JSONResponse({"detail": "request rejected"}, status_code=400)
            elif (
                request.method == "POST" and int(request.headers.get("content-length", "0")) > 4096
            ):
                response = JSONResponse({"detail": "request rejected"}, status_code=413)
            else:
                response = await proceed(request)
        except Exception:
            response = JSONResponse({"detail": "request rejected"}, status_code=500)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        logger.info("auth_request", extra={"status": response.status_code})
        return response

    @app.exception_handler(HTTPException)
    async def rejected(_request: Request, error: HTTPException) -> JSONResponse:
        return JSONResponse({"detail": "request rejected"}, status_code=error.status_code)

    @app.exception_handler(RequestValidationError)
    async def invalid(_request: Request, _error: RequestValidationError) -> JSONResponse:
        return JSONResponse({"detail": "request rejected"}, status_code=422)

    async def get_actor(request: Request) -> Actor:
        try:
            return await resources.actor(request.cookies.get(profile.session_cookie))
        except PermissionError:
            raise HTTPException(401) from None

    async def mutation_actor(request: Request) -> Actor:
        source_allowed(request, profile)
        actor = await get_actor(request)
        async with resources.sessions() as db:
            row = await HashedStrategy(db).lookup(request.cookies.get(profile.session_cookie))
            if row is None or not csrf_matches(request.headers.get("x-csrf-token"), row.csrf_hash):
                raise HTTPException(403)
        return actor

    @app.get("/spike/auth/csrf")
    async def csrf(request: Request) -> Response:
        source_allowed(request, profile, required=False)
        admit("bootstrap", 30)
        raw_csrf = fresh_token()
        async with resources.sessions() as db, db.begin():
            session_token = request.cookies.get(profile.session_cookie)
            if session_token is not None:
                strategy = HashedStrategy(db)
                user = await strategy.read_token(session_token, resources.manager(db))
                row = await strategy.lookup(session_token)
                if user is None or row is None:
                    raise HTTPException(401)
                row.csrf_hash = digest(raw_csrf)
                return JSONResponse({"csrf_token": raw_csrf})
            handle = request.cookies.get(profile.preauth_cookie)
            preauth = None
            if valid_token(handle):
                assert handle is not None
                preauth = await db.scalar(
                    select(Preauth).where(
                        Preauth.handle_hash == digest(handle),
                        Preauth.expires_at > func.statement_timestamp(),
                        Preauth.consumed.is_(False),
                    )
                )
            if preauth is None:
                handle = fresh_token()
                preauth = Preauth(
                    handle_hash=digest(handle),
                    csrf_hash=digest(raw_csrf),
                    expires_at=func.statement_timestamp() + timedelta(minutes=10),
                    consumed=False,
                )
                db.add(preauth)
            else:
                preauth.csrf_hash = digest(raw_csrf)
            response = JSONResponse({"csrf_token": raw_csrf})
            assert handle is not None
            response.set_cookie(
                profile.preauth_cookie,
                handle,
                max_age=600,
                path="/",
                secure=profile.secure,
                httponly=True,
                samesite="lax",
            )
            return response

    async def preauth_state(request: Request) -> str:
        source_allowed(request, profile)
        handle = request.cookies.get(profile.preauth_cookie)
        if not valid_token(handle):
            raise HTTPException(403)
        assert handle is not None
        async with resources.sessions() as db:
            row = await db.get(Preauth, digest(handle))
            if (
                row is None
                or row.consumed
                or not csrf_matches(request.headers.get("x-csrf-token"), row.csrf_hash)
            ):
                raise HTTPException(403)
            fresh: object = await db.scalar(
                select(Preauth.handle_hash).where(
                    Preauth.handle_hash == row.handle_hash,
                    Preauth.expires_at > func.statement_timestamp(),
                )
            )
            if fresh is None:
                raise HTTPException(403)
        return handle

    @app.post("/spike/auth/login")
    async def login(
        request: Request,
        username: Annotated[str, Form(max_length=254)],
        password: Annotated[str, Form(min_length=1, max_length=1024)],
    ) -> Response:
        handle = await preauth_state(request)
        admit("login", 20)
        async with resources.sessions() as db:
            user = await resources.manager(db).authenticate(
                OAuth2PasswordRequestForm(username=username, password=password)
            )
            if user is None:
                raise HTTPException(401)
            user_id = user.id
            verified_hash = user.hashed_password
        # Official user adapter may have committed a password upgrade. It cannot
        # commit the separate transaction below or accidentally consume preauth.
        async with resources.sessions() as db, db.begin():
            state = await db.scalar(
                select(Preauth)
                .where(
                    Preauth.handle_hash == digest(handle),
                    Preauth.expires_at > func.statement_timestamp(),
                    Preauth.consumed.is_(False),
                )
                .with_for_update()
            )
            if state is None or not csrf_matches(
                request.headers.get("x-csrf-token"), state.csrf_hash
            ):
                raise HTTPException(403)
            user = (
                await db.execute(
                    select(User).where(User.__table__.c.id == user_id).with_for_update()
                )
            ).scalar_one_or_none()
            if (
                user is None
                or not user.is_active
                or not hmac.compare_digest(user.hashed_password, verified_hash)
            ):
                raise HTTPException(401)
            state.consumed = True
            response = await backend.login(HashedStrategy(db, profile.session_seconds), user)
            response.delete_cookie(
                profile.preauth_cookie,
                path="/",
                secure=profile.secure,
                httponly=True,
                samesite="lax",
            )
        return response

    @app.get("/spike/auth/me")
    def me(actor: Annotated[Actor, Depends(get_actor)]) -> dict[str, str]:
        # Revalidate inside a real sync transaction before returning immutable IDs.
        try:
            resources.protected(actor)
        except PermissionError:
            raise HTTPException(401) from None
        return {"user_id": str(actor.user_id), "session_id": str(actor.session_id)}

    @app.post("/spike/mutation")
    def mutate(actor: Annotated[Actor, Depends(mutation_actor)]) -> dict[str, int]:
        try:
            return {"counter": resources.protected(actor, mutation=True)}
        except PermissionError:
            raise HTTPException(401) from None

    @app.post("/spike/auth/logout")
    async def logout(
        request: Request, actor: Annotated[Actor, Depends(mutation_actor)]
    ) -> Response:
        async with resources.sessions() as db, db.begin():
            user = await db.get(User, actor.user_id)
            raw = request.cookies.get(profile.session_cookie)
            if user is None or raw is None:
                raise HTTPException(401)
            await HashedStrategy(db).destroy_token(raw, user)
        return await transport.get_logout_response()

    return app
