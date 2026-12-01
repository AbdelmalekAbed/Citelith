"""Real integrated role/pool transactions; public-hook barriers schedule races only."""

from dataclasses import FrozenInstanceError
from functools import partial
from threading import Event
from typing import cast
from uuid import uuid4

import anyio
import pytest
from evidoc.auth.context import Actor
from evidoc.auth.errors import AuthFailure
from evidoc.auth.models import User
from evidoc.auth.service import AuthResources
from evidoc.auth.strategy import HashedSessionStrategy
from evidoc.main import create_app
from httpx2 import ASGITransport, AsyncClient
from sqlalchemy import text

from .support import ORIGIN, Harness, bootstrap, login

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.auth_integration]


@pytest.mark.parametrize("part", ["user", "session"])
async def test_integrated_forged_actor_identifiers(
    part: str, harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    client, auth = live
    await login(client, harness)
    actor = await auth.actor(client.cookies[auth.policy.session_cookie])
    forged = Actor(uuid4(), actor.session_id) if part == "user" else Actor(actor.user_id, uuid4())
    with pytest.raises(AuthFailure):
        await anyio.to_thread.run_sync(harness.protected, auth.business, forged)


async def test_integrated_exception_and_running_query_cancellation(
    harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    _, auth = live
    with pytest.raises(RuntimeError, match="injected"):
        async with auth.sessions() as db, db.begin():
            await db.execute(text("UPDATE identity.users SET is_verified=false"))
            raise RuntimeError("injected")
    assert auth.checked_out() == (0, 0)
    scopes: list[anyio.CancelScope] = []
    started = anyio.Event()

    async def operation() -> None:
        with anyio.CancelScope() as scope:
            scopes.append(scope)
            async with auth.sessions() as db, db.begin():
                await db.execute(text("UPDATE identity.users SET is_verified=false"))
                started.set()
                await db.execute(text("SELECT pg_sleep(30)"))

    async with anyio.create_task_group() as group:
        group.start_soon(operation)
        await started.wait()
        observed = False
        with anyio.fail_after(3):
            while not observed:
                async with auth.sessions() as db:
                    observed = bool(
                        await db.scalar(
                            text(
                                "SELECT EXISTS(SELECT 1 FROM pg_stat_activity "
                                "WHERE datname=current_database() AND usename=current_user AND "
                                "wait_event='PgSleep')"
                            )
                        )
                    )
                await anyio.sleep(0.01)
        assert observed
        scopes[0].cancel()
    assert auth.checked_out() == (0, 0)
    async with auth.sessions() as db:
        assert await db.scalar(text("SELECT is_verified FROM identity.users")) is True


@pytest.mark.parametrize("mutation", [False, True])
async def test_integrated_concurrent_revocation_before_completion(
    mutation: bool, harness: Harness, live: tuple[AsyncClient, AuthResources]
) -> None:
    client, auth = live
    await login(client, harness)
    actor = await auth.actor(client.cookies[auth.policy.session_cookie])
    field = "user_id"
    with pytest.raises(FrozenInstanceError):
        setattr(actor, field, actor.user_id)
    reached, revoked = Event(), Event()
    denied: list[bool] = []

    def pause() -> None:
        reached.set()
        if not revoked.wait(3):
            raise TimeoutError("revoker did not finish")

    async def protected() -> None:
        try:
            await anyio.to_thread.run_sync(
                partial(
                    harness.protected,
                    auth.business,
                    actor,
                    mutation=mutation,
                    before_completion=pause,
                )
            )
        except AuthFailure:
            denied.append(True)

    async with anyio.create_task_group() as group:
        group.start_soon(protected)
        assert await anyio.to_thread.run_sync(reached.wait, 3)
        async with auth.sessions() as db, db.begin():
            await db.execute(
                text("UPDATE identity.auth_sessions SET revoked_at=statement_timestamp()")
            )
        revoked.set()
    assert denied == [True]
    with auth.business.connect() as c:
        assert c.execute(text("SELECT counter FROM evidoc.auth_test_probe")).scalar_one() == 0
    assert (await client.get("/api/v1/auth/me")).status_code == 401


async def test_integrated_concurrent_login_isolation_and_hash_bound(harness: Harness) -> None:
    app = create_app(harness.settings)
    async with app.router.lifespan_context(app):
        auth = cast(AuthResources, app.state.auth)
        ids: list[object] = []
        counts: list[int] = []
        done = anyio.Event()

        async def one() -> None:
            async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
                await login(client, harness)
                actor = await auth.actor(client.cookies[auth.policy.session_cookie])
                ids.append(actor.session_id)
                assert actor.user_id == harness.user_id
                await anyio.to_thread.run_sync(
                    partial(harness.protected, auth.business, actor, mutation=True)
                )
                assert (await client.get("/api/v1/auth/me")).json() == {"id": str(harness.user_id)}

        async def monitor() -> None:
            while not done.is_set():
                counts.append(auth.limiter.borrowed_tokens)
                await anyio.sleep(0.002)

        async with anyio.create_task_group() as observing:
            observing.start_soon(monitor)
            async with anyio.create_task_group() as group:
                for _ in range(8):
                    group.start_soon(one)
            done.set()
        assert len(ids) == len(set(ids)) == 8
        assert 0 < max(counts) <= 2
        assert auth.checked_out() == (0, 0)
        with auth.business.connect() as c:
            assert c.execute(text("SELECT counter FROM evidoc.auth_test_probe")).scalar_one() == 8


async def test_integrated_atomic_preauth_consumption(harness: Harness) -> None:
    app = create_app(harness.settings)
    async with app.router.lifespan_context(app):
        auth = cast(AuthResources, app.state.auth)
        async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
            csrf = await bootstrap(client)
            handle = client.cookies[auth.policy.preauth_cookie]
        statuses: list[int] = []

        async def attempt() -> None:
            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url=ORIGIN,
                cookies={auth.policy.preauth_cookie: handle},
            ) as client:
                result = await client.post(
                    "/api/v1/auth/login",
                    data={"username": "seed@example.com", "password": harness.password},
                    headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
                )
                statuses.append(result.status_code)

        async with anyio.create_task_group() as group:
            group.start_soon(attempt)
            group.start_soon(attempt)
        assert sorted(statuses) == [204, 403]


@pytest.mark.parametrize("point", ["password", "insert"])
async def test_integrated_cancelled_login_is_atomic(
    point: str,
    harness: Harness,
    live: tuple[AsyncClient, AuthResources],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, auth = live
    ready = anyio.Event()
    original = HashedSessionStrategy.write_token

    async def pause(strategy: HashedSessionStrategy, user: User) -> str:
        raw = await original(strategy, user)
        ready.set()
        await anyio.sleep_forever()
        return raw

    if point == "insert":
        monkeypatch.setattr(HashedSessionStrategy, "write_token", pause)
    csrf = await bootstrap(client)
    scopes: list[anyio.CancelScope] = []

    async def attempt() -> None:
        with anyio.CancelScope() as scope:
            scopes.append(scope)
            await client.post(
                "/api/v1/auth/login",
                data={"username": "seed@example.com", "password": harness.password},
                headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
            )

    async with anyio.create_task_group() as group:
        group.start_soon(attempt)
        with anyio.fail_after(3):
            if point == "insert":
                await ready.wait()
            else:
                while auth.limiter.borrowed_tokens == 0:
                    await anyio.sleep(0.001)
        scopes[0].cancel()
    assert auth.checked_out() == (0, 0)
    async with auth.sessions() as db:
        assert await db.scalar(text("SELECT count(*) FROM identity.auth_sessions")) == 0
        assert await db.scalar(text("SELECT consumed FROM identity.preauth_sessions")) is False
    assert auth.policy.session_cookie not in client.cookies
