"""Public-library extensions only; no production router or custom user adapter."""

import hashlib
import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from functools import partial
from typing import cast
from uuid import UUID

import anyio
from fastapi.security import OAuth2PasswordRequestForm
from fastapi_users import BaseUserManager, UUIDIDMixin, exceptions
from fastapi_users.authentication.strategy import Strategy
from fastapi_users.password import PasswordHelper
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy import create_engine, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import QueuePool

from evidoc_auth_spike.config import Fixture
from evidoc_auth_spike.models import Session, User

PASSWORD_HELPER = PasswordHelper(
    PasswordHash((Argon2Hasher(time_cost=3, memory_cost=65536, parallelism=1),))
)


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


def verify_password(raw: str, stored: str) -> tuple[bool, str | None]:
    try:
        return PASSWORD_HELPER.verify_and_update(raw, stored)
    except (UnknownHashError, ValueError):
        return False, None


class BoundedManager(UUIDIDMixin, BaseUserManager[User, UUID]):
    """Public authenticate override keeps memory-hard password work off the event loop.

    User lookup/update remain on the official adapter and request-owned async session.
    Adapter rehash commits happen before the independent preauth-consumption transaction.
    """

    def __init__(
        self,
        db: AsyncSession,
        limiter: anyio.CapacityLimiter,
        dummy_hash: str,
    ) -> None:
        super().__init__(SQLAlchemyUserDatabase[User, UUID](db, User), PASSWORD_HELPER)
        self.limiter = limiter
        self.dummy_hash = dummy_hash

    async def authenticate(self, credentials: OAuth2PasswordRequestForm) -> User | None:
        try:
            user: User | None = await self.get_by_email(credentials.username)
        except exceptions.UserNotExists:
            user = None
        stored = user.hashed_password if user is not None else self.dummy_hash
        verified, replacement = await anyio.to_thread.run_sync(
            partial(verify_password, credentials.password, stored),
            limiter=self.limiter,
            abandon_on_cancel=False,
        )
        if not verified or user is None or not user.is_active:
            return None
        if replacement is not None:
            await self.user_db.update(user, {"hashed_password": replacement})
        return user


class HashedStrategy(Strategy[User, UUID]):
    def __init__(self, db: AsyncSession, lifetime: int = 3600) -> None:
        self.db = db
        self.lifetime = lifetime

    async def lookup(self, token: str | None) -> Session | None:
        if not valid_token(token):
            return None
        assert token is not None
        result = await self.db.execute(
            select(Session).where(
                Session.token_hash == digest(token),
                Session.expires_at > func.statement_timestamp(),
                Session.revoked.is_(False),
            )
        )
        return result.scalar_one_or_none()

    async def read_token(
        self, token: str | None, user_manager: BaseUserManager[User, UUID]
    ) -> User | None:
        row = await self.lookup(token)
        if row is None:
            return None
        try:
            user = await user_manager.get(row.user_id)
        except exceptions.UserNotExists:
            return None
        return user if user.is_active else None

    async def write_token(self, user: User) -> str:
        token = fresh_token()
        row = Session(
            user_id=user.id,
            token_hash=digest(token),
            csrf_hash=digest(fresh_token()),
            expires_at=func.statement_timestamp() + timedelta(seconds=self.lifetime),
            revoked=False,
        )
        self.db.add(row)
        await self.db.flush()
        return token

    async def destroy_token(self, token: str, user: User) -> None:
        if valid_token(token):
            await self.db.execute(
                update(Session)
                .where(Session.token_hash == digest(token), Session.user_id == user.id)
                .values(revoked=True)
            )


@dataclass(frozen=True)
class Actor:
    user_id: UUID
    session_id: UUID


class Resources:
    def __init__(self, fixture: Fixture) -> None:
        self.fixture = fixture
        self.identity = create_async_engine(
            fixture.url(asynchronous=True),
            pool_size=2,
            max_overflow=0,
            pool_timeout=5,
            hide_parameters=True,
            connect_args={"server_settings": {"statement_timeout": "5000"}},
        )
        self.sessions = async_sessionmaker(self.identity, expire_on_commit=False)
        self.business = create_engine(
            fixture.url(business=True),
            pool_size=1,
            max_overflow=0,
            pool_timeout=5,
            hide_parameters=True,
            isolation_level="READ COMMITTED",
        )
        self.limiter = anyio.CapacityLimiter(2)
        self.dummy_hash = PASSWORD_HELPER.hash(fresh_token())

    def manager(self, db: AsyncSession) -> BoundedManager:
        return BoundedManager(db, self.limiter, self.dummy_hash)

    async def actor(self, token: str | None) -> Actor:
        async with self.sessions() as db:
            strategy = HashedStrategy(db)
            user = await strategy.read_token(token, self.manager(db))
            row = await strategy.lookup(token)
            if user is None or row is None:
                raise PermissionError("unauthorized")
            actor = Actor(user.id, row.id)
        # Session is already closed here. No ORM state crosses into business code.
        return actor

    def protected(
        self,
        actor: Actor,
        *,
        mutation: bool = False,
        before_delivery: Callable[[], None] | None = None,
    ) -> int:
        schema = self.fixture.schema_name
        values = {"sid": actor.session_id, "uid": actor.user_id}
        predicate = f"{schema}.session_valid(:sid,:uid)"
        with self.business.begin() as connection:
            query = (
                f"UPDATE {schema}.probe SET counter=counter+1 WHERE id=1 AND {predicate} "
                "RETURNING counter"
                if mutation
                else f"SELECT counter FROM {schema}.probe WHERE id=1 AND {predicate}"
            )
            value: object = connection.execute(text(query), values).scalar_one_or_none()
            if not isinstance(value, int):
                raise PermissionError("unauthorized")
            if before_delivery is not None:
                before_delivery()
            if connection.execute(text(f"SELECT {predicate}"), values).scalar_one() is not True:
                raise PermissionError("unauthorized")
        return value

    def checked_out(self) -> tuple[int, int]:
        return (
            cast(QueuePool, self.identity.sync_engine.pool).checkedout(),
            cast(QueuePool, self.business.pool).checkedout(),
        )

    async def close(self) -> None:
        await self.identity.dispose()
        self.business.dispose()
