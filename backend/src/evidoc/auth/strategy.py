"""Public Strategy protocol; stock raw-token DatabaseStrategy is intentionally unused."""

from datetime import timedelta
from uuid import UUID

from fastapi_users import BaseUserManager, exceptions
from fastapi_users.authentication.strategy import Strategy
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from evidoc.auth.models import Session, User
from evidoc.auth.tokens import digest, fresh_token, valid_token


class HashedSessionStrategy(Strategy[User, UUID]):
    def __init__(self, db: AsyncSession, lifetime: int = 3600) -> None:
        self.db, self.lifetime = db, lifetime

    async def lookup(self, token: str | None) -> Session | None:
        if not valid_token(token):
            return None
        assert token is not None
        result = await self.db.execute(
            select(Session).where(
                Session.token_hash == digest(token),
                Session.expires_at > func.statement_timestamp(),
                Session.revoked_at.is_(None),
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
        self.db.add(
            Session(
                user_id=user.id,
                token_hash=digest(token),
                csrf_hash=digest(fresh_token()),
                expires_at=func.statement_timestamp() + timedelta(seconds=self.lifetime),
            )
        )
        await self.db.flush()
        return token

    async def destroy_token(self, token: str, user: User) -> None:
        if valid_token(token):
            await self.db.execute(
                update(Session)
                .where(
                    Session.token_hash == digest(token),
                    Session.user_id == user.id,
                    Session.revoked_at.is_(None),
                )
                .values(revoked_at=func.statement_timestamp())
            )
