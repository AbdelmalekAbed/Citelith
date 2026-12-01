import threading
import time
from concurrent.futures import ThreadPoolExecutor
from typing import cast
from uuid import uuid4

import psycopg
import pytest
from evidoc.auth.errors import AuthFailure
from evidoc.persistence import database
from evidoc.workspaces.context import WorkspaceFailure, tenant_transaction
from evidoc.workspaces.service import WorkspaceCreate, create_workspace, get_workspace
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from .conftest import TenantFixture

pytestmark = [pytest.mark.integration, pytest.mark.tenant_integration]


@pytest.mark.parametrize("revoke", ["session", "membership"])
def test_concurrent_revocation_before_completion_rolls_back(
    tenant: TenantFixture, revoke: str
) -> None:
    actor = tenant.actors[0]
    wid = tenant.spaces[2]
    with (
        pytest.raises(AuthFailure if revoke == "session" else WorkspaceFailure),
        tenant_transaction(tenant.runtime, actor, wid) as c,
    ):
        assert c.execute(text("SELECT count(*) FROM evidoc.workspaces")).scalar_one() == 1
        with ThreadPoolExecutor(1) as worker:

            def change() -> None:
                if revoke == "session":
                    with tenant.identity.begin() as other:
                        other.execute(
                            text(
                                "UPDATE identity.auth_sessions SET "
                                "revoked_at=statement_timestamp() "
                                "WHERE id=:id"
                            ),
                            {"id": actor.session_id},
                        )
                else:
                    tenant.sql(
                        "UPDATE evidoc.memberships SET is_active=false,"
                        "revoked_at=statement_timestamp() WHERE workspace_id=:w AND "
                        "user_id=:u",
                        {"w": wid, "u": actor.user_id},
                    )

            worker.submit(change).result(timeout=5)
        assert c.execute(text("SELECT count(*) FROM evidoc.workspaces")).scalar_one() == 0


def test_concurrent_same_key_has_one_atomic_owner(tenant: TenantFixture) -> None:
    barrier = threading.Barrier(2)
    key = uuid4()
    # Separate actual runtime pools; size-one reuse tested independently.
    second = database.create_database_engine(tenant.settings, pool_size=1)

    def create(which: bool) -> tuple[str, bool]:
        barrier.wait(timeout=5)
        value, created = create_workspace(
            second if which else tenant.runtime,
            tenant.actors[0],
            WorkspaceCreate(name="Concurrent"),
            key,
        )
        return str(value.id), created

    try:
        with ThreadPoolExecutor(2) as workers:
            left = workers.submit(create, False)
            right = workers.submit(create, True)
            a, b = left.result(timeout=10), right.result(timeout=10)
        assert a[0] == b[0] and sorted([a[1], b[1]]) == [False, True]
        with tenant.admin.connect() as c:
            assert (
                c.execute(
                    text("SELECT count(*) FROM evidoc.memberships WHERE workspace_id=:w"),
                    {"w": a[0]},
                ).scalar_one()
                == 1
            )
    finally:
        second.dispose()


@pytest.mark.parametrize("finish", ["commit", "rollback", "exception"])
def test_size_one_pool_clears_committed_session_settings_and_local_context(
    tenant: TenantFixture, finish: str
) -> None:
    with tenant.runtime.connect() as c:
        pid = c.execute(text("SELECT pg_backend_pid()")).scalar_one()
        c.execute(
            text("SELECT set_config('app.actor_id',:v,false)"), {"v": str(tenant.actors[0].user_id)}
        )
        if finish == "commit":
            c.commit()
        else:
            c.rollback()
    for actor, wid in [
        (tenant.actors[0], tenant.spaces[0]),
        (tenant.actors[1], tenant.spaces[1]),
    ] * 3:
        if finish == "exception":
            with pytest.raises(RuntimeError), tenant_transaction(tenant.runtime, actor, wid) as c:
                assert c.execute(text("SELECT id FROM evidoc.workspaces")).scalars().all() == [wid]
                raise RuntimeError("controlled rollback")
        else:
            assert get_workspace(tenant.runtime, actor, wid).id == wid
        with tenant.runtime.connect() as c:
            assert c.execute(text("SELECT pg_backend_pid()")).scalar_one() == pid
            assert c.execute(text("SELECT count(*) FROM evidoc.workspaces")).scalar_one() == 0
            for key in (
                "app.actor_id",
                "app.session_id",
                "app.workspace_id",
                "app.access_mode",
                "app.creation_key",
            ):
                assert (
                    c.execute(
                        text("SELECT NULLIF(current_setting(:k,true),'')"), {"k": key}
                    ).scalar_one()
                    is None
                )
            assert c.execute(text("SHOW statement_timeout")).scalar_one() == "3s"


def test_running_postgres_query_cancellation_rolls_back_and_reuses_clean_connection(
    tenant: TenantFixture,
) -> None:
    ready = threading.Event()
    handle: list[psycopg.Connection[tuple[object, ...]]] = []
    pid: list[int] = []

    def work() -> str | None:
        try:
            with tenant_transaction(tenant.runtime, tenant.actors[0], tenant.spaces[0]) as c:
                handle.append(
                    cast(psycopg.Connection[tuple[object, ...]], c.connection.driver_connection)
                )
                pid.append(c.execute(text("SELECT pg_backend_pid()")).scalar_one())
                ready.set()
                c.execute(text("SELECT pg_sleep(20)"))
        except DBAPIError as e:
            return getattr(e.orig, "sqlstate", None)
        return None

    with ThreadPoolExecutor(1) as worker:
        future = worker.submit(work)
        assert ready.wait(timeout=5)
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            with tenant.admin.connect() as c:
                sleeping = c.execute(
                    text("SELECT wait_event='PgSleep' FROM pg_stat_activity WHERE pid=:p"),
                    {"p": pid[0]},
                ).scalar_one()
            if sleeping:
                break
            time.sleep(0.01)
        assert sleeping
        handle[0].cancel()
        assert future.result(timeout=5) == "57014"
    with tenant.runtime.connect() as c:
        assert c.execute(text("SELECT pg_backend_pid()")).scalar_one() == pid[0]
        assert c.execute(text("SELECT count(*) FROM evidoc.workspaces")).scalar_one() == 0


def test_reset_failure_discards_physical_connection(
    tenant: TenantFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    original = database.clear_session_context
    connection = tenant.runtime.connect()
    pid = connection.execute(text("SELECT pg_backend_pid()")).scalar_one()
    connection.commit()

    def fail(_raw: psycopg.Connection[tuple[object, ...]]) -> None:
        raise RuntimeError("injected reset failure")

    monkeypatch.setattr(database, "clear_session_context", fail)
    connection.close()
    monkeypatch.setattr(database, "clear_session_context", original)
    with tenant.runtime.connect() as c:
        assert c.execute(text("SELECT pg_backend_pid()")).scalar_one() != pid
        assert c.execute(text("SELECT count(*) FROM evidoc.workspaces")).scalar_one() == 0


def test_creation_error_after_first_insert_is_atomic(
    tenant: TenantFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    from evidoc.workspaces import service
    from evidoc.workspaces.context import require_membership

    original = require_membership

    def fail(*args: object) -> None:
        raise RuntimeError("controlled error before commit")

    monkeypatch.setattr(service, "require_membership", fail)
    key = uuid4()
    with pytest.raises(RuntimeError):
        create_workspace(tenant.runtime, tenant.actors[0], WorkspaceCreate(name="Rolled back"), key)
    monkeypatch.setattr(service, "require_membership", original)
    with tenant.admin.connect() as c:
        assert (
            c.execute(
                text("SELECT count(*) FROM evidoc.workspaces WHERE creation_key=:k"), {"k": key}
            ).scalar_one()
            == 0
        )
