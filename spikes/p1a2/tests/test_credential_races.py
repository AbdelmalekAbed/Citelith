"""Public-hook barriers make real credential/revocation races deterministic."""

import secrets

import anyio
import pytest
from evidoc_auth_spike.app import Profile
from evidoc_auth_spike.models import User
from evidoc_auth_spike.security import PASSWORD_HELPER, BoundedManager, HashedStrategy, Resources
from fastapi.security import OAuth2PasswordRequestForm
from httpx2 import AsyncClient
from sqlalchemy import text
from support import Harness, bootstrap

pytestmark = [pytest.mark.anyio, pytest.mark.concurrency]


async def test_password_changed_after_verification_cannot_issue_session(
    harness: Harness, live: tuple[AsyncClient, Resources], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, resources = live
    ready, resume = anyio.Event(), anyio.Event()
    original = BoundedManager.authenticate

    async def pause(manager: BoundedManager, credentials: OAuth2PasswordRequestForm) -> User | None:
        user = await original(manager, credentials)
        ready.set()
        await resume.wait()
        return user

    monkeypatch.setattr(BoundedManager, "authenticate", pause)
    csrf = await bootstrap(client)
    statuses: list[int] = []

    async def attempt() -> None:
        result = await client.post(
            "/spike/auth/login",
            data={
                "username": "seed@example.com",
                "password": harness.password,
            },
            headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
        )
        statuses.append(result.status_code)

    async with anyio.create_task_group() as group:
        group.start_soon(attempt)
        await ready.wait()
        replacement = await anyio.to_thread.run_sync(
            PASSWORD_HELPER.hash, secrets.token_urlsafe(32)
        )
        with harness.identity.begin() as c:
            c.execute(
                text(f"UPDATE {harness.fixture.schema_name}.users SET hashed_password=:hash"),
                {"hash": replacement},
            )
        resume.set()
    assert statuses == [401]
    async with resources.sessions() as db:
        assert (
            await db.scalar(text(f"SELECT count(*) FROM {harness.fixture.schema_name}.sessions"))
            == 0
        )
        assert (
            await db.scalar(text(f"SELECT consumed FROM {harness.fixture.schema_name}.preauth"))
            is False
        )


async def test_disable_serializes_with_issuance_and_revokes_new_row(
    harness: Harness, live: tuple[AsyncClient, Resources], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, resources = live
    issued, resume, revoker_started = anyio.Event(), anyio.Event(), anyio.Event()
    original = HashedStrategy.write_token

    async def pause(strategy: HashedStrategy, user: User) -> str:
        issued.set()  # user row lock is held by the issuance transaction
        await resume.wait()
        return await original(strategy, user)

    monkeypatch.setattr(HashedStrategy, "write_token", pause)
    csrf = await bootstrap(client)
    statuses: list[int] = []

    async def attempt() -> None:
        result = await client.post(
            "/spike/auth/login",
            data={
                "username": "seed@example.com",
                "password": harness.password,
            },
            headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
        )
        statuses.append(result.status_code)

    async def disable() -> None:
        async with resources.sessions() as db, db.begin():
            revoker_started.set()
            await db.execute(
                text(f"UPDATE {harness.fixture.schema_name}.users SET is_active=false")
            )

    async with anyio.create_task_group() as group:
        group.start_soon(attempt)
        await issued.wait()
        group.start_soon(disable)
        await revoker_started.wait()
        locked = False
        with anyio.fail_after(3):
            while not locked:
                with harness.identity.connect() as c:
                    locked = bool(
                        c.execute(
                            text(
                                "SELECT EXISTS(SELECT 1 FROM pg_stat_activity "
                                "WHERE usename=current_user AND wait_event_type='Lock')"
                            )
                        ).scalar_one()
                    )
                await anyio.sleep(0.005)
        assert locked
        resume.set()
    assert statuses == [204]
    assert (await client.get("/spike/auth/me")).status_code == 401
    harness.sql("UPDATE {schema}.users SET is_active=true")
    assert (await client.get("/spike/auth/me")).status_code == 401
    assert resources.checked_out() == (0, 0)
