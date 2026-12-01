"""Owned public UserManager override; retain official adapter/password primitives."""

import hmac
from functools import partial
from uuid import UUID

import anyio
from fastapi.security import OAuth2PasswordRequestForm
from fastapi_users import BaseUserManager, UUIDIDMixin, exceptions
from fastapi_users.password import PasswordHelper
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from evidoc.auth.models import User

PASSWORD_HELPER = PasswordHelper(
    PasswordHash((Argon2Hasher(time_cost=3, memory_cost=65536, parallelism=1),))
)


def verify_password(raw: str, stored: str) -> tuple[bool, str | None]:
    try:
        return PASSWORD_HELPER.verify_and_update(raw, stored)
    except (UnknownHashError, ValueError):
        return False, None


class UserManager(UUIDIDMixin, BaseUserManager[User, UUID]):
    """Pin-reviewed public override: no AsyncSession/ORM work moves into worker threads.

    Adapter-managed hash-upgrade commits precede the separate issuance transaction.
    Missing users still incur an Argon2 verification. No credential values are logged.
    """

    def __init__(self, db: AsyncSession, limiter: anyio.CapacityLimiter, dummy_hash: str) -> None:
        super().__init__(SQLAlchemyUserDatabase[User, UUID](db, User), PASSWORD_HELPER)
        self.db = db
        self.limiter, self.dummy_hash = limiter, dummy_hash

    async def authenticate(self, credentials: OAuth2PasswordRequestForm) -> User | None:
        try:
            user: User | None = await self.get_by_email(credentials.username)
        except exceptions.UserNotExists:
            user = None
        stored = user.hashed_password if user is not None else self.dummy_hash
        verified, upgraded = await anyio.to_thread.run_sync(
            partial(verify_password, credentials.password, stored),
            limiter=self.limiter,
            abandon_on_cancel=False,
        )
        if not verified or user is None or not user.is_active:
            return None
        if upgraded is not None:
            # Hash upgrade must never overwrite a password changed during verification.
            result = await self.db.execute(
                select(User)
                .where(User.__table__.c.id == user.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
            current = result.scalar_one_or_none()
            if (
                current is None
                or not current.is_active
                or not hmac.compare_digest(current.hashed_password, stored)
            ):
                return None
            await self.user_db.update(user, {"hashed_password": upgraded})
        return user
