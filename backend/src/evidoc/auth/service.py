"""Request-scoped identity sessions and atomic authentication lifecycle."""

import hmac
from collections import deque
from collections.abc import AsyncIterator
from datetime import timedelta
from pathlib import Path
from time import monotonic
from typing import cast
from uuid import UUID

import anyio
from fastapi.responses import Response
from fastapi.security import OAuth2PasswordRequestForm
from fastapi_users.authentication import AuthenticationBackend, CookieTransport
from sqlalchemy import URL, Engine, delete, func, or_, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import QueuePool

from evidoc.auth.config import AuthPolicy
from evidoc.auth.context import Actor
from evidoc.auth.credentials import PASSWORD_HELPER, UserManager
from evidoc.auth.csrf import csrf_matches
from evidoc.auth.errors import AuthFailure
from evidoc.auth.models import Preauth, Session, User
from evidoc.auth.strategy import HashedSessionStrategy
from evidoc.auth.tokens import digest, fresh_token, valid_token
from evidoc.core.config import Settings


class AuthResources:
    def __init__(self, settings: Settings, business: Engine) -> None:
        self.policy = AuthPolicy.from_settings(settings)
        password = Path(".secrets/identity_password").read_text().strip()
        if len(password) < 32 or "REPLACE" in password:
            raise RuntimeError("Initialize the private identity credential")
        url = URL.create(
            "postgresql+asyncpg",
            username="evidoc_identity",
            password=password,
            host=settings.db_host,
            port=settings.db_port,
            database=settings.db_name,
        )
        self.identity = create_async_engine(
            url,
            pool_size=2,
            max_overflow=0,
            pool_timeout=5,
            hide_parameters=True,
            connect_args={
                "timeout": 3,
                "command_timeout": 5,
                "server_settings": {"statement_timeout": "5000"},
            },
        )
        self.sessions = async_sessionmaker(self.identity, expire_on_commit=False)
        self.business = business
        self.limiter = anyio.CapacityLimiter(2)
        self.dummy_hash = ""
        self.transport = CookieTransport(
            cookie_name=self.policy.session_cookie,
            cookie_max_age=self.policy.session_seconds,
            cookie_path="/",
            cookie_domain=None,
            cookie_secure=self.policy.secure,
            cookie_httponly=True,
            cookie_samesite="lax",
        )
        self.backend = AuthenticationBackend[User, UUID](
            "cookie", self.transport, self.strategy_dependency
        )
        self.limits: dict[str, deque[float]] = {"bootstrap": deque(), "login": deque()}

    @classmethod
    async def create(cls, settings: Settings, business: Engine) -> "AuthResources":
        self = cls(settings, business)
        self.dummy_hash = await anyio.to_thread.run_sync(
            PASSWORD_HELPER.hash,
            fresh_token(),
            limiter=self.limiter,
        )
        return self

    async def strategy_dependency(self) -> AsyncIterator[HashedSessionStrategy]:
        async with self.sessions() as db:
            yield HashedSessionStrategy(db, self.policy.session_seconds)

    def manager(self, db: AsyncSession) -> UserManager:
        return UserManager(db, self.limiter, self.dummy_hash)

    def admit(self, key: str, maximum: int) -> None:
        window, now = self.limits[key], monotonic()
        while window and window[0] < now - 60:
            window.popleft()
        if len(window) >= maximum:
            raise AuthFailure(429)
        window.append(now)

    async def ready(self) -> bool:
        try:
            async with self.sessions() as db:
                valid: object = await db.scalar(
                    text(
                        "SELECT current_user='evidoc_identity' AND NOT rolsuper "
                        "AND NOT rolcreatedb "
                        "AND NOT rolcreaterole AND NOT rolbypassrls AND NOT rolreplication "
                        "AND NOT pg_has_role(current_user,'evidoc_owner','MEMBER') "
                        "AND NOT pg_has_role(current_user,'evidoc_session_fn','MEMBER') "
                        "FROM pg_roles WHERE rolname=current_user"
                    )
                )
                await db.execute(select(Session.id).limit(1))
                return valid is True
        except SQLAlchemyError:
            return False

    async def actor(self, raw: str | None) -> Actor:
        async with self.sessions() as db:
            strategy = HashedSessionStrategy(db)
            user = await strategy.read_token(raw, self.manager(db))
            row = await strategy.lookup(raw)
            if user is None or row is None:
                raise AuthFailure()
            actor = Actor(user.id, row.id)
        return actor  # all ORM/session state is closed before the sync boundary

    async def cleanup_expired(self, limit: int = 100) -> None:
        if not 1 <= limit <= 100:
            raise ValueError("Cleanup batch must be between 1 and 100")
        async with self.sessions() as db, db.begin():
            expired = (
                select(Session.id)
                .where(
                    or_(
                        Session.expires_at <= func.statement_timestamp(),
                        Session.revoked_at < func.statement_timestamp() - timedelta(days=1),
                    )
                )
                .order_by(Session.expires_at)
                .limit(limit)
            )
            await db.execute(delete(Session).where(Session.id.in_(expired)))
            anonymous = (
                select(Preauth.handle_hash)
                .where(Preauth.expires_at <= func.statement_timestamp())
                .order_by(Preauth.expires_at)
                .limit(limit)
            )
            await db.execute(delete(Preauth).where(Preauth.handle_hash.in_(anonymous)))

    async def bootstrap(
        self, raw_session: str | None, handle: str | None
    ) -> tuple[str, str | None]:
        self.admit("bootstrap", 30)
        await self.cleanup_expired()
        csrf = fresh_token()
        async with self.sessions() as db, db.begin():
            if raw_session is not None:
                strategy = HashedSessionStrategy(db)
                user = await strategy.read_token(raw_session, self.manager(db))
                row = await strategy.lookup(raw_session)
                if user is None or row is None:
                    raise AuthFailure()
                row.csrf_hash = digest(csrf)
                return csrf, None
            state = None
            if valid_token(handle):
                assert handle is not None
                result = await db.execute(
                    select(Preauth)
                    .where(
                        Preauth.handle_hash == digest(handle),
                        Preauth.consumed.is_(False),
                        Preauth.expires_at > func.statement_timestamp(),
                    )
                    .with_for_update()
                )
                state = result.scalar_one_or_none()
            if state is None:
                handle = fresh_token()
                state = Preauth(
                    handle_hash=digest(handle),
                    csrf_hash=digest(csrf),
                    consumed=False,
                    expires_at=func.statement_timestamp() + timedelta(minutes=10),
                )
                db.add(state)
            else:
                state.csrf_hash = digest(csrf)
            assert handle is not None
            return csrf, handle

    async def check_preauth(self, handle: str | None, csrf: str | None) -> str:
        if not valid_token(handle):
            raise AuthFailure(403)
        assert handle is not None
        async with self.sessions() as db:
            result = await db.execute(
                select(Preauth).where(
                    Preauth.handle_hash == digest(handle),
                    Preauth.expires_at > func.statement_timestamp(),
                    Preauth.consumed.is_(False),
                )
            )
            state = result.scalar_one_or_none()
            if state is None or not csrf_matches(csrf, state.csrf_hash):
                raise AuthFailure(403)
        return handle

    async def login(
        self, username: str, password: str, handle: str | None, csrf: str | None
    ) -> Response:
        handle = await self.check_preauth(handle, csrf)
        self.admit("login", 20)
        async with self.sessions() as db:
            user = await self.manager(db).authenticate(
                OAuth2PasswordRequestForm(username=username, password=password)
            )
            if user is None:
                raise AuthFailure()
            user_id, verified_hash = user.id, user.hashed_password
        # Adapter hash upgrade may COMMIT above. Never mix it with issuance/preauth.
        async with self.sessions() as db, db.begin():
            result = await db.execute(
                select(Preauth)
                .where(
                    Preauth.handle_hash == digest(handle),
                    Preauth.expires_at > func.statement_timestamp(),
                    Preauth.consumed.is_(False),
                )
                .with_for_update()
            )
            state = result.scalar_one_or_none()
            if state is None or not csrf_matches(csrf, state.csrf_hash):
                raise AuthFailure(403)
            result_user = await db.execute(
                select(User).where(User.__table__.c.id == user_id).with_for_update()
            )
            user = result_user.scalar_one_or_none()
            if (
                user is None
                or not user.is_active
                or not hmac.compare_digest(user.hashed_password, verified_hash)
            ):
                raise AuthFailure()
            state.consumed = True
            response = await self.backend.login(
                HashedSessionStrategy(db, self.policy.session_seconds), user
            )
            response.delete_cookie(
                self.policy.preauth_cookie,
                path="/",
                secure=self.policy.secure,
                httponly=True,
                samesite="lax",
            )
        return response

    async def logout(self, raw: str | None, csrf: str | None) -> Response:
        actor = await self.actor(raw)
        async with self.sessions() as db, db.begin():
            result = await db.execute(
                select(Session)
                .where(
                    Session.id == actor.session_id,
                    Session.revoked_at.is_(None),
                    Session.expires_at > func.statement_timestamp(),
                )
                .with_for_update()
            )
            state = result.scalar_one_or_none()
            if state is None or not csrf_matches(csrf, state.csrf_hash):
                raise AuthFailure(403)
            user = await db.get(User, actor.user_id)
            if user is None or raw is None:
                raise AuthFailure()
            await HashedSessionStrategy(db).destroy_token(raw, user)
        return await self.transport.get_logout_response()

    def checked_out(self) -> tuple[int, int]:
        return (
            cast(QueuePool, self.identity.sync_engine.pool).checkedout(),
            cast(QueuePool, self.business.pool).checkedout(),
        )

    async def close(self) -> None:
        await self.identity.dispose()
