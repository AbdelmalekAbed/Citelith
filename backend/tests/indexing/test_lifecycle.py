import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Event
from uuid import UUID, uuid4

import pytest
from documents.support import headers, root, store
from evidoc.documents.recovery import reconcile
from evidoc.documents.service import delete_document
from evidoc.indexing import service
from evidoc.indexing.chunking import IndexFailure
from evidoc.indexing.passages import passages
from httpx2 import AsyncClient
from sqlalchemy import event, text
from tenant.conftest import TenantFixture

from .support import extracted, find, path

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.index_integration]


@pytest.mark.parametrize("change", ["delete", "membership", "session", "role"])
async def test_final_authority_change_denies_index_publication(
    indexing: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    doc = await extracted(api, indexing, space=2)

    def change_source(*args: object) -> object:
        result = passages(*args)  # type: ignore[arg-type]
        assert indexing.runtime.pool.checkedout() == 0  # type: ignore[attr-defined]
        if change == "delete":
            delete_document(
                indexing.runtime,
                indexing.actors[0],
                indexing.spaces[2],
                UUID(str(doc["id"])),
                uuid4(),
            )
        elif change == "session":
            indexing.sql(
                "UPDATE identity.auth_sessions SET revoked_at=statement_timestamp() "
                "WHERE user_id=:u",
                {"u": indexing.actors[0].user_id},
            )
        else:
            clause = (
                "role='member'"
                if change == "role"
                else "is_active=false,revoked_at=statement_timestamp()"
            )
            indexing.sql(
                "UPDATE evidoc.memberships SET " + clause + " WHERE workspace_id=:w AND user_id=:u",
                {"w": indexing.spaces[2], "u": indexing.actors[0].user_id},
            )
        return result

    monkeypatch.setattr(service, "passages", change_source)
    result = await api.post(path(indexing, doc, 2), headers=await headers(api))
    assert (
        result.status_code
        == {"delete": 404, "membership": 404, "session": 401, "role": 403}[change]
    )
    with indexing.admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.chunks")).scalar_one() == 0
        assert (
            c.execute(
                text("SELECT count(*) FROM evidoc.index_runs WHERE status='succeeded'")
            ).scalar_one()
            == 0
        )


async def test_mid_publication_rollback_has_no_chunks_and_explicit_retry_keeps_run_identity(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    doc = await extracted(api, indexing, ("policy inspection " * 130).encode())
    key = uuid4()

    def stop(
        _c: object, _cur: object, statement: str, _p: object, _ctx: object, _many: bool
    ) -> None:
        if "INSERT INTO evidoc.chunks" in statement:
            raise RuntimeError("controlled SQL interruption")

    event.listen(indexing.runtime, "after_cursor_execute", stop)
    try:
        with closing(store(indexing)) as storage, pytest.raises(RuntimeError):
            service.publish(
                indexing.runtime,
                storage,
                indexing.actors[0],
                indexing.spaces[0],
                UUID(str(doc["id"])),
                UUID(str(doc["version_id"])),
                key,
            )
    finally:
        event.remove(indexing.runtime, "after_cursor_execute", stop)
    with indexing.admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.chunks")).scalar_one() == 0
    current = (await api.get(path(indexing, doc))).json()
    assert current["status"] == "failed"
    assert (await find(api, indexing, "policy")).json()["items"] == []
    retry = await api.post(path(indexing, doc), headers=await headers(api, key=key))
    assert (
        retry.status_code == 201
        and retry.json()["id"] == current["id"]
        and retry.json()["attempt"] == 2
    )


async def test_concurrent_index_requests_expose_pending_and_one_immutable_result(
    indexing: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = await extracted(api, indexing)
    entered, release = Event(), Event()

    def pause(*args: object) -> object:
        entered.set()
        assert release.wait(5)
        return passages(*args)  # type: ignore[arg-type]

    monkeypatch.setattr(service, "passages", pause)
    key = uuid4()
    with closing(store(indexing)) as storage, ThreadPoolExecutor(max_workers=1) as worker:
        future = worker.submit(
            service.publish,
            indexing.runtime,
            storage,
            indexing.actors[0],
            indexing.spaces[0],
            UUID(str(doc["id"])),
            UUID(str(doc["version_id"])),
            key,
        )
        try:
            assert entered.wait(5)
            assert (await api.get(path(indexing, doc))).json()["status"] == "running"
            assert (await find(api, indexing, "pump")).json()["items"] == []
            assert (
                await api.post(path(indexing, doc), headers=await headers(api, key=key))
            ).status_code == 429
        finally:
            release.set()
        first, _ = future.result(timeout=10)
    replay = await api.post(path(indexing, doc), headers=await headers(api, key=key))
    assert replay.status_code == 200 and replay.json()["id"] == str(first["id"])
    with indexing.admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.index_runs")).scalar_one() == 1


async def test_actual_request_cancellation_releases_lock_and_publishes_nothing(
    indexing: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import time

    import anyio

    doc = await extracted(api, indexing)
    h = await headers(api)

    def wait_for_cancel(*args: object) -> object:
        check = args[2]
        while True:
            check()  # type: ignore[operator]
            time.sleep(0.01)

    monkeypatch.setattr(service, "passages", wait_for_cancel)
    with anyio.move_on_after(0.3) as scope:
        await api.post(path(indexing, doc), headers=h)
    assert scope.cancel_called
    state = (await api.get(path(indexing, doc))).json()
    assert state["status"] == "failed" and state["error_code"] == "cancelled"
    assert (await find(api, indexing, "pump")).json()["items"] == []
    monkeypatch.setattr(service, "passages", passages)
    assert (
        await api.post(
            path(indexing, doc), headers=await headers(api, key=UUID(h["Idempotency-Key"]))
        )
    ).status_code == 201


async def test_deadline_and_bounded_attempts_leave_no_partial_index(
    indexing: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = await extracted(api, indexing)

    def deadline(*args: object) -> object:
        raise IndexFailure(503, "deadline")

    monkeypatch.setattr(service, "passages", deadline)
    key = uuid4()
    for _ in range(3):
        result = await api.post(path(indexing, doc), headers=await headers(api, key=key))
        assert result.status_code == 503
    assert (await api.get(path(indexing, doc))).json()["attempt"] == 3
    assert (
        await api.post(path(indexing, doc), headers=await headers(api, key=key))
    ).status_code == 409
    assert (await find(api, indexing, "pump")).json()["items"] == []


async def test_real_process_exit_claim_is_recovered_offline_and_retry_preserves_identity(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    doc = await extracted(api, indexing)
    key = uuid4()
    payload = {
        "database": indexing.settings.db_name,
        "root": str(root(indexing)),
        "user": str(indexing.actors[0].user_id),
        "session": str(indexing.actors[0].session_id),
        "workspace": str(indexing.spaces[0]),
        "document": str(doc["id"]),
        "version": str(doc["version_id"]),
        "key": str(key),
    }
    program = """import json,os,sys
from pathlib import Path
from uuid import UUID
from evidoc.core.config import Settings
from evidoc.persistence.database import create_database_engine
from evidoc.storage.local import PrivateStorage
from evidoc.auth.context import Actor
from evidoc.indexing import service
p=json.load(sys.stdin)
e=create_database_engine(Settings(environment='test',db_name=p['database']))
s=PrivateStorage(Path(p['root']),2097152,67108864,p['database'])
service.passages=lambda *a: os._exit(19)
service.publish(e,s,Actor(UUID(p['user']),UUID(p['session'])),UUID(p['workspace']),UUID(p['document']),UUID(p['version']),UUID(p['key']))
"""
    proc = subprocess.run(
        [sys.executable, "-c", program],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=False,
        timeout=10,
    )
    assert proc.returncode == 19
    current = (await api.get(path(indexing, doc))).json()
    assert current["status"] == "running"
    # Fixture clock advancement only, under its privileged setup identity.
    with indexing.admin.begin() as c:
        c.execute(text("ALTER TABLE evidoc.index_runs DISABLE TRIGGER index_immutable"))
        c.execute(
            text(
                "UPDATE evidoc.index_runs SET started_at=statement_timestamp()-interval '2 minutes'"
            )
        )
        c.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
        c.execute(text("ALTER TABLE evidoc.index_runs ENABLE TRIGGER index_immutable"))
    with closing(store(indexing)) as storage:
        assert reconcile(indexing.admin, storage).indexes_recovered == 1
    assert (await api.get(path(indexing, doc))).json()["error_code"] == "interrupted"
    result = await api.post(path(indexing, doc), headers=await headers(api, key=key))
    assert (
        result.status_code == 201
        and result.json()["id"] == current["id"]
        and result.json()["attempt"] == 2
    )


async def test_interrupted_physical_cleanup_can_retry_after_actor_revocation(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    doc = await extracted(api, indexing)
    assert (await api.post(path(indexing, doc), headers=await headers(api))).status_code == 201
    delete_document(
        indexing.runtime, indexing.actors[0], indexing.spaces[0], UUID(str(doc["id"])), uuid4()
    )
    indexing.sql(
        "UPDATE identity.auth_sessions SET revoked_at=statement_timestamp() WHERE user_id=:u",
        {"u": indexing.actors[0].user_id},
    )

    def stop(_c: object, _cur: object, stmt: str, _p: object, _ctx: object, _many: bool) -> None:
        if "UPDATE evidoc.document_versions SET status='purged'" in stmt:
            raise RuntimeError("stop after unlink")

    with closing(store(indexing)) as storage:
        event.listen(indexing.admin, "after_cursor_execute", stop)
        try:
            with pytest.raises(RuntimeError):
                reconcile(indexing.admin, storage)
            assert storage.names("objects") == []
        finally:
            event.remove(indexing.admin, "after_cursor_execute", stop)
        assert reconcile(indexing.admin, storage).indexes_purged == 1
        assert reconcile(indexing.admin, storage).indexes_purged == 0
    with indexing.admin.connect() as c:
        assert c.execute(text("SELECT body,terms,sha256 FROM evidoc.chunks")).one() == (
            None,
            None,
            None,
        )
