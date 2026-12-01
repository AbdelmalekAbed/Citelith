"""Real PostgreSQL cancellation, race and least-privilege checks."""

from dataclasses import FrozenInstanceError
from functools import partial
from threading import Event
from uuid import uuid4

import anyio
import pytest
from evidoc_auth_spike.app import Profile, create_app
from evidoc_auth_spike.models import User
from evidoc_auth_spike.security import Actor, HashedStrategy, Resources
from httpx2 import ASGITransport, AsyncClient
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError
from support import Harness, bootstrap, login

pytestmark = [pytest.mark.anyio, pytest.mark.concurrency]


async def test_exception_and_inflight_query_cancellation_roll_back(
    harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    _, resources = live
    schema = harness.fixture.schema_name
    with pytest.raises(RuntimeError, match="injected"):
        async with resources.sessions() as db, db.begin():
            await db.execute(text(f"UPDATE {schema}.users SET is_verified=false"))
            raise RuntimeError("injected")
    assert resources.checked_out() == (0, 0)
    scopes: list[anyio.CancelScope] = []
    started = anyio.Event()

    async def work() -> None:
        with anyio.CancelScope() as scope:
            scopes.append(scope)
            async with resources.sessions() as db, db.begin():
                await db.execute(text(f"UPDATE {schema}.users SET is_verified=false"))
                started.set()
                await db.execute(text("SELECT pg_sleep(30)"))

    async with anyio.create_task_group() as group:
        group.start_soon(work)
        await started.wait()
        observed = False
        with anyio.fail_after(3):
            while not observed:
                async with resources.sessions() as db:
                    observed = bool(
                        await db.scalar(
                            text(
                                "SELECT EXISTS(SELECT 1 FROM pg_stat_activity "
                                "WHERE usename=current_user AND wait_event='PgSleep')"
                            )
                        )
                    )
                await anyio.sleep(0.01)
        assert observed
        scopes[0].cancel()
    assert resources.checked_out() == (0, 0)
    async with resources.sessions() as db:
        assert await db.scalar(text(f"SELECT is_verified FROM {schema}.users")) is True
        assert await db.scalar(text("SELECT 42")) == 42


@pytest.mark.parametrize("mutation", [False, True])
async def test_revocation_between_read_and_delivery_rolls_back(
    mutation: bool, harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, resources = live
    await login(client, harness)
    actor = await resources.actor(client.cookies[Profile().session_cookie])
    assert resources.checked_out() == (0, 0)
    field_name = "user_id"
    with pytest.raises(FrozenInstanceError):
        setattr(actor, field_name, actor.user_id)
    reached = Event()
    revoked = Event()
    denied: list[bool] = []

    def before_delivery() -> None:
        reached.set()
        if not revoked.wait(3):
            raise TimeoutError("revoker did not finish")

    async def protected_operation() -> None:
        try:
            await anyio.to_thread.run_sync(
                partial(
                    resources.protected, actor, mutation=mutation, before_delivery=before_delivery
                )
            )
        except PermissionError:
            denied.append(True)

    async with anyio.create_task_group() as group:
        group.start_soon(protected_operation)
        assert await anyio.to_thread.run_sync(reached.wait, 3)
        async with resources.sessions() as db, db.begin():
            await db.execute(
                text(f"UPDATE {harness.fixture.schema_name}.sessions SET revoked=true")
            )
        revoked.set()
    assert denied == [True]
    with resources.business.connect() as c:
        assert (
            c.execute(text(f"SELECT counter FROM {harness.fixture.schema_name}.probe")).scalar_one()
            == 0
        )
    with pytest.raises(PermissionError):
        await anyio.to_thread.run_sync(resources.protected, actor)
    assert resources.checked_out() == (0, 0)


async def test_concurrent_logins_are_isolated_and_password_work_bounded(harness: Harness) -> None:
    resources = Resources(harness.fixture)
    app = create_app(resources)
    actors: list[Actor] = []
    maximum: list[int] = []
    complete = anyio.Event()

    async def one() -> None:
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url=Profile().origin
        ) as client:
            csrf = await login(client, harness)
            actor = await resources.actor(client.cookies[Profile().session_cookie])
            actors.append(actor)
            response = await client.post(
                "/spike/mutation",
                headers={
                    "Origin": Profile().origin,
                    "X-CSRF-Token": csrf,
                },
            )
            assert response.status_code == 200

    async def observe() -> None:
        while not complete.is_set():
            maximum.append(resources.limiter.borrowed_tokens)
            await anyio.sleep(0.002)

    async with app.router.lifespan_context(app):
        async with anyio.create_task_group() as monitor:
            monitor.start_soon(observe)
            async with anyio.create_task_group() as group:
                for _ in range(8):
                    group.start_soon(one)
            complete.set()
        assert len(actors) == len({actor.session_id for actor in actors}) == 8
        assert all(actor.user_id == harness.user_id for actor in actors)
        assert 0 < max(maximum) <= 2
        assert resources.checked_out() == (0, 0)
        with resources.business.connect() as c:
            assert (
                c.execute(
                    text(f"SELECT counter FROM {harness.fixture.schema_name}.probe")
                ).scalar_one()
                == 8
            )


async def test_same_preauth_can_only_be_consumed_once(harness: Harness) -> None:
    resources = Resources(harness.fixture)
    app = create_app(resources)
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url=Profile().origin
        ) as initial:
            csrf = await bootstrap(initial)
            handle = initial.cookies[Profile().preauth_cookie]
        statuses: list[int] = []

        async def attempt() -> None:
            async with AsyncClient(
                transport=ASGITransport(app=app),
                base_url=Profile().origin,
                cookies={Profile().preauth_cookie: handle},
            ) as client:
                response = await client.post(
                    "/spike/auth/login",
                    data={
                        "username": "seed@example.com",
                        "password": harness.password,
                    },
                    headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
                )
                statuses.append(response.status_code)

        async with anyio.create_task_group() as group:
            group.start_soon(attempt)
            group.start_soon(attempt)
        assert sorted(statuses) == [204, 403]


async def test_cancelled_password_request_issues_no_session(
    harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, resources = live
    csrf = await bootstrap(client)
    scopes: list[anyio.CancelScope] = []

    async def attempt() -> None:
        with anyio.CancelScope() as scope:
            scopes.append(scope)
            await client.post(
                "/spike/auth/login",
                data={
                    "username": "seed@example.com",
                    "password": harness.password,
                },
                headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
            )

    async with anyio.create_task_group() as group:
        group.start_soon(attempt)
        with anyio.fail_after(3):
            while resources.limiter.borrowed_tokens == 0:
                await anyio.sleep(0.001)
        scopes[0].cancel()
    assert resources.checked_out() == (0, 0)
    async with resources.sessions() as db:
        assert (
            await db.scalar(text(f"SELECT count(*) FROM {harness.fixture.schema_name}.sessions"))
            == 0
        )
        assert (
            await db.scalar(text(f"SELECT consumed FROM {harness.fixture.schema_name}.preauth"))
            is False
        )


@pytest.mark.parametrize("business", [False, True])
async def test_real_login_roles_have_no_escalation_or_ddl(harness: Harness, business: bool) -> None:
    f = harness.fixture
    engine = create_engine(f.url(business=business), hide_parameters=True)
    statements = [
        f"SET ROLE {f.owner}",
        "SET ROLE evidoc_owner",
        "SET ROLE evidoc_migrator",
        f"CREATE TABLE {f.schema_name}.forbidden(id int)",
        "CREATE TEMP TABLE forbidden(id int)",
        f"TRUNCATE {f.schema_name}.users",
        "SELECT * FROM evidoc.alembic_version",
    ]
    if business:
        statements += [
            f"SELECT * FROM {f.schema_name}.users",
            f"SELECT * FROM {f.schema_name}.sessions",
        ]
    try:
        with engine.connect() as c:
            flags = c.execute(
                text(
                    "SELECT current_user,rolsuper,rolcreatedb,rolcreaterole,rolbypassrls "
                    "FROM pg_roles WHERE rolname=current_user"
                )
            ).one()
            assert flags[0] == (f.business if business else f.identity)
            assert all(flag is False for flag in flags[1:])
            c.rollback()
            for statement in statements:
                with pytest.raises(DBAPIError) as error:
                    c.execute(text(statement))
                assert getattr(error.value.orig, "sqlstate", None) == "42501"
                c.rollback()
    finally:
        engine.dispose()


async def test_forged_immutable_identifiers_fail_closed(
    harness: Harness, live: tuple[AsyncClient, Resources]
) -> None:
    client, resources = live
    await login(client, harness)
    actor = await resources.actor(client.cookies[Profile().session_cookie])
    for forged in (Actor(uuid4(), actor.session_id), Actor(actor.user_id, uuid4())):
        with pytest.raises(PermissionError):
            await anyio.to_thread.run_sync(resources.protected, forged)


async def test_cancel_after_session_insert_rolls_back_preauth_and_session(
    harness: Harness, live: tuple[AsyncClient, Resources], monkeypatch: pytest.MonkeyPatch
) -> None:
    client, resources = live
    ready = anyio.Event()
    original = HashedStrategy.write_token

    async def pause(strategy: HashedStrategy, user: User) -> str:
        token = await original(strategy, user)
        ready.set()  # real INSERT/flush succeeded; outer transaction is not committed
        await anyio.sleep_forever()
        return token

    monkeypatch.setattr(HashedStrategy, "write_token", pause)
    csrf = await bootstrap(client)
    scopes: list[anyio.CancelScope] = []

    async def attempt() -> None:
        with anyio.CancelScope() as scope:
            scopes.append(scope)
            await client.post(
                "/spike/auth/login",
                data={
                    "username": "seed@example.com",
                    "password": harness.password,
                },
                headers={"Origin": Profile().origin, "X-CSRF-Token": csrf},
            )

    async with anyio.create_task_group() as group:
        group.start_soon(attempt)
        await ready.wait()
        scopes[0].cancel()
    assert resources.checked_out() == (0, 0)
    async with resources.sessions() as db:
        assert (
            await db.scalar(text(f"SELECT count(*) FROM {harness.fixture.schema_name}.sessions"))
            == 0
        )
        assert (
            await db.scalar(text(f"SELECT consumed FROM {harness.fixture.schema_name}.preauth"))
            is False
        )
    assert Profile().session_cookie not in client.cookies
