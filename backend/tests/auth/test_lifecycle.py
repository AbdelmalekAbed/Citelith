import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import anyio
import pytest
from evidoc.auth.credentials import PASSWORD_HELPER
from evidoc.auth.models import Preauth, Session, User
from evidoc.auth.service import AuthResources
from evidoc.auth.strategy import HashedSessionStrategy
from evidoc.auth.tokens import digest, fresh_token
from evidoc.main import create_app
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from httpx2 import ASGITransport, AsyncClient
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from .support import ORIGIN, Harness, bootstrap, login

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.auth_integration]


async def test_integrated_official_adapter_crud_and_rollback(
    harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    _, auth = live
    hashed = await anyio.to_thread.run_sync(PASSWORD_HELPER.hash, fresh_token())
    async with auth.sessions() as db:
        adapter = SQLAlchemyUserDatabase[User, UUID](db, User)
        user = await adapter.create({"email": "adapter@example.com", "hashed_password": hashed})
        uid = user.id
        await adapter.update(user, {"is_verified": True})
    async with auth.sessions() as db:
        found = await SQLAlchemyUserDatabase[User, UUID](db, User).get(uid)
        assert found is not None and found.is_verified
        found.is_verified = False
        await db.flush()
        await db.rollback()
    async with auth.sessions() as db:
        adapter = SQLAlchemyUserDatabase[User, UUID](db, User)
        found = await adapter.get(uid)
        assert found is not None and found.is_verified
        await adapter.delete(found)
    async with auth.sessions() as db:
        assert await SQLAlchemyUserDatabase[User, UUID](db, User).get(uid) is None


async def test_integrated_bounded_expiry_cleanup_preserves_active(
    harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    client, auth = live
    await login(client, harness)
    actor = await auth.actor(client.cookies[auth.policy.session_cookie])
    now = datetime.now(UTC)
    async with auth.sessions() as db, db.begin():
        for _ in range(2):
            db.add(
                Session(
                    user_id=harness.user_id,
                    token_hash=digest(fresh_token()),
                    csrf_hash=digest(fresh_token()),
                    expires_at=now - timedelta(hours=1),
                )
            )
            db.add(
                Preauth(
                    handle_hash=digest(fresh_token()),
                    csrf_hash=digest(fresh_token()),
                    expires_at=now - timedelta(hours=1),
                    consumed=False,
                )
            )
    await auth.cleanup_expired(limit=1)
    async with auth.sessions() as db:
        assert await db.scalar(text("SELECT count(*) FROM identity.auth_sessions")) == 2
        assert await db.get(Session, actor.session_id) is not None
    await auth.cleanup_expired(limit=100)
    assert (await client.get("/api/v1/auth/me")).status_code == 200
    with pytest.raises(ValueError):
        await auth.cleanup_expired(limit=101)


async def test_integrated_password_upgrade_and_csrf_order(
    harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    client, auth = live
    weak = PasswordHash((Argon2Hasher(time_cost=2, memory_cost=19456, parallelism=1),))
    hashed = await anyio.to_thread.run_sync(weak.hash, harness.password)
    with harness.identity.begin() as c:
        c.execute(text("UPDATE identity.users SET hashed_password=:hash"), {"hash": hashed})
    csrf = await bootstrap(client)
    handle = client.cookies[auth.policy.preauth_cookie]
    assert (
        await client.post(
            "/api/v1/auth/login",
            data={"username": "seed@example.com", "password": harness.password},
            headers={"Origin": ORIGIN, "X-CSRF-Token": "invalid"},
        )
    ).status_code == 403
    with harness.identity.connect() as c:
        unchanged = (
            c.execute(text("SELECT hashed_password FROM identity.users")).scalar_one() == hashed
        )
        assert unchanged
    assert (
        await client.post(
            "/api/v1/auth/login",
            data={"username": "seed@example.com", "password": harness.password},
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
        )
    ).status_code == 204
    with harness.identity.connect() as c:
        assert str(
            c.execute(text("SELECT hashed_password FROM identity.users")).scalar_one()
        ).startswith("$argon2id$v=19$m=65536,t=3,p=1$")
        assert (
            c.execute(text("SELECT consumed FROM identity.preauth_sessions")).scalar_one() is True
        )
        assert (
            c.execute(
                text("SELECT count(*) FROM identity.auth_sessions WHERE revoked_at IS NULL")
            ).scalar_one()
            == 1
        )
    client.cookies.clear()
    client.cookies.set(auth.policy.preauth_cookie, handle)
    assert (
        await client.post(
            "/api/v1/auth/login",
            data={"username": "seed@example.com", "password": harness.password},
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
        )
    ).status_code == 403


async def test_integrated_csrf_bound_between_application_instances(
    harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    client, _ = live
    first = await login(client, harness)
    app = create_app(harness.settings)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as other,
    ):
        second = await login(other, harness)
        assert (
            await other.post(
                "/api/v1/auth/logout", headers={"Origin": ORIGIN, "X-CSRF-Token": first}
            )
        ).status_code == 403
        assert (
            await other.post(
                "/api/v1/auth/logout", headers={"Origin": ORIGIN, "X-CSRF-Token": second}
            )
        ).status_code == 204
    assert (await client.get("/api/v1/auth/me")).status_code == 200


async def test_integrated_generic_database_error_rolls_back(
    harness: Harness,
    live: tuple[AsyncClient, AuthResources],
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    client, auth = live
    csrf = await bootstrap(client)

    async def fail(strategy: HashedSessionStrategy, _user: User) -> str:
        await strategy.db.execute(text("SELECT 1/0"))  # real PostgreSQL fault injection
        raise AssertionError("PostgreSQL must reject division by zero")

    monkeypatch.setattr(HashedSessionStrategy, "write_token", fail)
    caplog.set_level(logging.INFO, logger="evidoc")
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": "seed@example.com", "password": harness.password},
        headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
    )
    assert response.status_code == 500 and response.json()["code"] == "internal_error"
    assert auth.policy.session_cookie not in client.cookies and auth.checked_out() == (0, 0)
    with harness.identity.connect() as c:
        assert (
            c.execute(text("SELECT consumed FROM identity.preauth_sessions")).scalar_one() is False
        )
        assert c.execute(text("SELECT count(*) FROM identity.auth_sessions")).scalar_one() == 0
    safe = all(
        value not in response.text + caplog.text for value in (csrf, harness.password, "1/0")
    )
    assert safe


async def test_integrated_input_and_bootstrap_rate_boundaries(
    live: tuple[AsyncClient, AuthResources],
) -> None:
    client, _ = live
    assert (await client.get("/api/v1/auth/csrf?password=do-not-echo")).status_code == 400
    assert (
        await client.get("/api/v1/auth/csrf", headers={"Host": "foreign.invalid"})
    ).status_code == 400
    assert (
        await client.get("/api/v1/auth/csrf", headers={"Sec-Fetch-Site": "cross-site"})
    ).status_code == 403
    assert (await client.post("/api/v1/auth/login", content="x" * 4097)).status_code == 413
    invalid = await client.post("/api/v1/auth/login", data={})
    assert invalid.status_code == 422 and invalid.json()["code"] == "validation_error"
    for _ in range(30):
        assert (await client.get("/api/v1/auth/csrf")).status_code == 200
    assert (await client.get("/api/v1/auth/csrf")).status_code == 429


@pytest.mark.parametrize("table", ["session", "preauth"])
async def test_integrated_digest_constraints(
    table: str, harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    _, auth = live
    with pytest.raises(IntegrityError):
        async with auth.sessions() as db, db.begin():
            if table == "session":
                db.add(
                    Session(
                        user_id=harness.user_id,
                        token_hash=fresh_token(),
                        csrf_hash=digest(fresh_token()),
                        expires_at=datetime.now(UTC) + timedelta(hours=1),
                    )
                )
            else:
                db.add(
                    Preauth(
                        handle_hash=fresh_token(),
                        csrf_hash=digest(fresh_token()),
                        expires_at=datetime.now(UTC) + timedelta(minutes=10),
                        consumed=False,
                    )
                )
            await db.flush()
    assert auth.checked_out() == (0, 0)


async def test_integrated_case_insensitive_identity_uniqueness(harness: Harness) -> None:
    with pytest.raises(IntegrityError), harness.identity.begin() as c:
        c.execute(
            text(
                "INSERT INTO "
                "identity.users(id,email,hashed_password,is_active,is_superuser,is_verified) "
                "VALUES (:id,'SEED@EXAMPLE.COM','invalid',true,false,false)"
            ),
            {"id": uuid4()},
        )
