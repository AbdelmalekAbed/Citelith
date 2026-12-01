import secrets
import threading

import anyio
import pytest
from evidoc.auth import credentials as credential_module
from evidoc.auth.credentials import PASSWORD_HELPER, UserManager
from evidoc.auth.models import User
from evidoc.auth.service import AuthResources
from evidoc.auth.strategy import HashedSessionStrategy
from fastapi.security import OAuth2PasswordRequestForm
from httpx2 import AsyncClient
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher
from sqlalchemy import text

from .support import ORIGIN, Harness, bootstrap

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.auth_integration]


async def test_integrated_hash_upgrade_cannot_overwrite_concurrent_password_change(
    harness: Harness, live: tuple[AsyncClient, AuthResources], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, auth = live
    weak = PasswordHash((Argon2Hasher(time_cost=2, memory_cost=19456, parallelism=1),))
    previous = await anyio.to_thread.run_sync(weak.hash, harness.password)
    replacement = await anyio.to_thread.run_sync(PASSWORD_HELPER.hash, secrets.token_urlsafe(32))
    with harness.identity.begin() as c:
        c.execute(text("UPDATE identity.users SET hashed_password=:hash"), {"hash": previous})
    verified, resume = anyio.Event(), threading.Event()
    original = credential_module.verify_password

    def pause(raw: str, stored: str) -> tuple[bool, str | None]:
        result = original(raw, stored)
        anyio.from_thread.run_sync(verified.set)
        if not resume.wait(timeout=5):
            raise TimeoutError("Test verification barrier timed out")
        return result

    monkeypatch.setattr(credential_module, "verify_password", pause)
    csrf = await bootstrap(client)
    statuses: list[int] = []

    async def attempt() -> None:
        result = await client.post(
            "/api/v1/auth/login",
            data={"username": "seed@example.com", "password": harness.password},
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
        )
        statuses.append(result.status_code)

    async with anyio.create_task_group() as group:
        group.start_soon(attempt)
        await verified.wait()
        try:
            with harness.identity.begin() as c:
                c.execute(
                    text("UPDATE identity.users SET hashed_password=:hash"), {"hash": replacement}
                )
        finally:
            resume.set()
    assert statuses == [401]
    with harness.identity.connect() as c:
        current = c.execute(text("SELECT hashed_password FROM identity.users")).scalar_one()
        assert current == replacement
    async with auth.sessions() as db:
        assert await db.scalar(text("SELECT count(*) FROM identity.auth_sessions")) == 0
        assert await db.scalar(text("SELECT consumed FROM identity.preauth_sessions")) is False


async def test_integrated_password_change_between_verification_and_issue(
    harness: Harness, live: tuple[AsyncClient, AuthResources], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, auth = live
    ready, resume = anyio.Event(), anyio.Event()
    original = UserManager.authenticate

    async def pause(manager: UserManager, credentials: OAuth2PasswordRequestForm) -> User | None:
        user = await original(manager, credentials)
        ready.set()
        await resume.wait()
        return user

    monkeypatch.setattr(UserManager, "authenticate", pause)
    csrf = await bootstrap(client)
    statuses: list[int] = []

    async def attempt() -> None:
        result = await client.post(
            "/api/v1/auth/login",
            data={"username": "seed@example.com", "password": harness.password},
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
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
                text("UPDATE identity.users SET hashed_password=:hash"), {"hash": replacement}
            )
        resume.set()
    assert statuses == [401]
    async with auth.sessions() as db:
        assert await db.scalar(text("SELECT count(*) FROM identity.auth_sessions")) == 0
        assert await db.scalar(text("SELECT consumed FROM identity.preauth_sessions")) is False


async def test_integrated_deactivation_serializes_with_issue(
    harness: Harness, live: tuple[AsyncClient, AuthResources], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, auth = live
    issued, resume, revoker_started = anyio.Event(), anyio.Event(), anyio.Event()
    original = HashedSessionStrategy.write_token

    async def pause(strategy: HashedSessionStrategy, user: User) -> str:
        issued.set()
        await resume.wait()
        return await original(strategy, user)

    monkeypatch.setattr(HashedSessionStrategy, "write_token", pause)
    csrf = await bootstrap(client)
    statuses: list[int] = []

    async def attempt() -> None:
        result = await client.post(
            "/api/v1/auth/login",
            data={"username": "seed@example.com", "password": harness.password},
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
        )
        statuses.append(result.status_code)

    async def deactivate() -> None:
        async with auth.sessions() as db, db.begin():
            revoker_started.set()
            await db.execute(text("UPDATE identity.users SET is_active=false"))

    async with anyio.create_task_group() as group:
        group.start_soon(attempt)
        await issued.wait()
        group.start_soon(deactivate)
        await revoker_started.wait()
        locked = False
        with anyio.fail_after(3):
            while not locked:
                with harness.identity.connect() as c:
                    locked = bool(
                        c.execute(
                            text(
                                "SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE "
                                "usename=current_user AND datname=current_database() AND "
                                "wait_event_type='Lock')"
                            )
                        ).scalar_one()
                    )
                await anyio.sleep(0.005)
        assert locked
        resume.set()
    assert statuses == [204]
    assert (await client.get("/api/v1/auth/me")).status_code == 401
    harness.sql("UPDATE identity.users SET is_active=true")
    assert (await client.get("/api/v1/auth/me")).status_code == 401
