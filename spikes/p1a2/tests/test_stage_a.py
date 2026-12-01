"""Must pass before implementing Stage B security behavior."""

import secrets
from uuid import UUID

import pytest
from evidoc.core.config import get_settings
from evidoc.persistence.database import create_database_engine, database_ready
from evidoc_auth_spike.config import load_fixture
from evidoc_auth_spike.models import User
from fastapi import FastAPI
from fastapi.testclient import TestClient
from fastapi_users import BaseUserManager, UUIDIDMixin
from fastapi_users.authentication import AuthenticationBackend, CookieTransport
from fastapi_users.authentication.strategy import Strategy
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

pytestmark = pytest.mark.stage_a


@pytest.mark.anyio
async def test_restricted_official_adapter_crud_rollback_cleanup() -> None:
    f = load_fixture()
    engine = create_async_engine(f.url(asynchronous=True), pool_size=1, max_overflow=0)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    email = "stage-a-" + secrets.token_hex(8) + "@example.com"
    try:
        async with sessions() as db:
            row = (
                await db.execute(
                    text(
                        "SELECT current_user, rolsuper, rolcreatedb, rolcreaterole, "
                        "rolbypassrls, rolreplication FROM pg_roles WHERE rolname=current_user"
                    )
                )
            ).one()
            assert row[0] == f.identity and all(value is False for value in row[1:])
            adapter = SQLAlchemyUserDatabase[User, UUID](db, User)
            user = await adapter.create(
                {"email": email, "hashed_password": "noncredential-stage-a-placeholder"}
            )
            uid = user.id
            found = await adapter.get_by_email(email)
            assert found is not None and found.id == uid
            await adapter.update(user, {"is_verified": True})
        async with sessions() as db:
            adapter = SQLAlchemyUserDatabase[User, UUID](db, User)
            retrieved = await adapter.get(uid)
            assert retrieved is not None and retrieved.is_verified
            retrieved.is_verified = False
            await db.flush()
            await db.rollback()
        async with sessions() as db:
            adapter = SQLAlchemyUserDatabase[User, UUID](db, User)
            retrieved = await adapter.get(uid)
            assert retrieved is not None and retrieved.is_verified
            await adapter.delete(retrieved)
        async with sessions() as db:
            assert await SQLAlchemyUserDatabase[User, UUID](db, User).get(uid) is None
    finally:
        await engine.dispose()


def test_public_imports_and_framework_contract() -> None:
    assert all((BaseUserManager, UUIDIDMixin, AuthenticationBackend, CookieTransport, Strategy))

    class Contract(BaseModel):
        value: int

    app = FastAPI()

    @app.get("/compatibility", response_model=Contract)
    def contract() -> Contract:
        return Contract(value=42)

    with TestClient(app) as client:
        assert client.get("/compatibility").json() == {"value": 42}


def test_unchanged_sync_business_interface() -> None:
    engine = create_database_engine(get_settings())
    try:
        assert database_ready(engine)
    finally:
        engine.dispose()
