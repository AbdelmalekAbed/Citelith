import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID, uuid4

import pytest
from documents.support import headers, root, route, store, upload
from evidoc.documents.recovery import reconcile
from evidoc.documents.service import delete_document
from evidoc.extraction import service
from evidoc.extraction.canonical import extract_text
from evidoc.workspaces.context import tenant_transaction
from httpx2 import AsyncClient
from sqlalchemy import event, text
from tenant.conftest import TenantFixture

from .test_pipeline import path

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.extraction_integration]


async def test_atomic_publication_fault_rolls_back_all_text_and_same_intent_retries(
    extraction: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = (await upload(api, extraction)).json()
    url = path(extraction, doc)
    key = uuid4()

    def stop(
        _c: object, _cursor: object, statement: str, _p: object, _ctx: object, _many: bool
    ) -> None:
        if "INSERT INTO evidoc.source_spans" in statement:
            raise RuntimeError("injected transaction fault")

    event.listen(extraction.runtime, "after_cursor_execute", stop)
    storage = store(extraction)
    try:
        with pytest.raises(RuntimeError):
            service.extract(
                extraction.runtime,
                storage,
                extraction.actors[0],
                extraction.spaces[0],
                UUID(doc["id"]),
                UUID(doc["version_id"]),
                key,
            )
        event.remove(extraction.runtime, "after_cursor_execute", stop)
        with extraction.admin.connect() as c:
            assert c.execute(text("SELECT count(*) FROM evidoc.source_spans")).scalar_one() == 0
        state = (await api.get(url)).json()
        assert state["status"] == "failed"
        result = await api.post(url, headers=await headers(api, key=key))
        assert (
            result.status_code == 201
            and result.json()["attempt"] == 2
            and result.json()["id"] == state["id"]
        )
    finally:
        if event.contains(extraction.runtime, "after_cursor_execute", stop):
            event.remove(extraction.runtime, "after_cursor_execute", stop)
        storage.close()


async def test_cpu_processing_has_no_db_transaction_and_cancellation_hides_partial_results(
    extraction: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = (await upload(api, extraction)).json()
    url = path(extraction, doc)
    real = extract_text

    def cancelled(*args: object) -> object:
        assert extraction.runtime.pool.checkedout() == 0  # type: ignore[attr-defined]
        with tenant_transaction(
            extraction.runtime, extraction.actors[0], extraction.spaces[0]
        ) as c:
            assert c.execute(text("SELECT canonical_text FROM evidoc.source_spans")).all() == []
        real(*args)  # type: ignore[arg-type]
        raise InterruptedError("controlled CPU cancellation")

    monkeypatch.setattr(service, "extract_text", cancelled)
    storage = store(extraction)
    try:
        with pytest.raises(InterruptedError):
            service.extract(
                extraction.runtime,
                storage,
                extraction.actors[0],
                extraction.spaces[0],
                UUID(doc["id"]),
                UUID(doc["version_id"]),
                uuid4(),
            )
        assert (await api.get(url)).json()["status"] == "failed"
        assert (await api.get(url + "/preview")).status_code == 404
    finally:
        storage.close()


@pytest.mark.parametrize("change", ["session", "membership", "role", "delete"])
async def test_revocation_or_delete_before_atomic_publication_never_publishes(
    extraction: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    doc = (await upload(api, extraction, space=2)).json()
    url = path(extraction, doc, 2)
    real = extract_text

    def revoke(*args: object) -> object:
        result = real(*args)  # type: ignore[arg-type]
        if change == "session":
            extraction.sql(
                "UPDATE identity.auth_sessions SET revoked_at=statement_timestamp() "
                "WHERE user_id=:u",
                {"u": extraction.actors[0].user_id},
            )
        elif change == "membership":
            extraction.sql(
                "UPDATE evidoc.memberships SET is_active=false,"
                "revoked_at=statement_timestamp() WHERE workspace_id=:w AND user_id=:u",
                {"w": extraction.spaces[2], "u": extraction.actors[0].user_id},
            )
        elif change == "role":
            extraction.sql(
                "UPDATE evidoc.memberships SET role='member' WHERE workspace_id=:w AND user_id=:u",
                {"w": extraction.spaces[2], "u": extraction.actors[0].user_id},
            )
        else:
            delete_document(
                extraction.runtime,
                extraction.actors[0],
                extraction.spaces[2],
                UUID(doc["id"]),
                uuid4(),
            )
        return result

    monkeypatch.setattr(service, "extract_text", revoke)
    result = await api.post(url, headers=await headers(api))
    assert (
        result.status_code
        == {"session": 401, "membership": 404, "role": 403, "delete": 404}[change]
    )
    with extraction.admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.source_spans")).scalar_one() == 0


async def test_concurrent_extraction_requests_have_one_result_and_explicit_replay(
    extraction: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = (await upload(api, extraction)).json()
    url = path(extraction, doc)
    real = extract_text
    entered, release = threading.Event(), threading.Event()

    def pause(*args: object) -> object:
        entered.set()
        assert release.wait(5)
        return real(*args)  # type: ignore[arg-type]

    monkeypatch.setattr(service, "extract_text", pause)
    storage = store(extraction)
    key = uuid4()
    try:
        with ThreadPoolExecutor(max_workers=1) as workers:
            future = workers.submit(
                service.extract,
                extraction.runtime,
                storage,
                extraction.actors[0],
                extraction.spaces[0],
                UUID(doc["id"]),
                UUID(doc["version_id"]),
                key,
            )
            try:
                assert entered.wait(5)
                state = await api.get(url)
                assert state.json()["status"] == "running"
                assert (await api.get(url + "/preview")).status_code == 404
                assert (await api.post(url, headers=await headers(api, key=key))).status_code == 429
            finally:
                release.set()
            result, _ = future.result(timeout=10)
        repeat = await api.post(url, headers=await headers(api, key=key))
        assert repeat.status_code == 200 and repeat.json()["id"] == str(result.id)
        with extraction.admin.connect() as c:
            assert c.execute(text("SELECT count(*) FROM evidoc.ingestion_runs")).scalar_one() == 1
    finally:
        storage.close()


async def test_real_process_exit_stale_recovery_and_same_intent_retry(
    extraction: TenantFixture, api: AsyncClient
) -> None:
    doc = (await upload(api, extraction)).json()
    key = uuid4()
    program = """import sys,os
from pathlib import Path
from uuid import UUID
from evidoc.core.config import Settings
from evidoc.persistence.database import create_database_engine
from evidoc.storage.local import PrivateStorage
from evidoc.auth.context import Actor
from evidoc.extraction.service import extract
s=Settings(environment="test",db_name=sys.argv[1],document_storage_root=Path(sys.argv[2]))
e=create_database_engine(s)
f=PrivateStorage(s.document_storage_root,s.document_max_bytes,s.document_storage_budget,s.db_name)
extract(e,f,Actor(UUID(sys.argv[3]),UUID(sys.argv[4])),UUID(sys.argv[5]),UUID(sys.argv[6]),UUID(sys.argv[7]),UUID(sys.argv[8]),lambda:os._exit(19))
"""
    process_result = subprocess.run(
        [
            sys.executable,
            "-c",
            program,
            extraction.settings.db_name,
            str(root(extraction)),
            str(extraction.actors[0].user_id),
            str(extraction.actors[0].session_id),
            str(extraction.spaces[0]),
            doc["id"],
            doc["version_id"],
            str(key),
        ],
        capture_output=True,
        check=False,
    )
    assert process_result.returncode == 19
    url = path(extraction, doc)
    assert (await api.get(url)).json()["status"] == "running"
    assert (await api.post(url, headers=await headers(api, key=key))).status_code == 409
    with extraction.admin.begin() as c:
        c.execute(text("ALTER TABLE evidoc.ingestion_runs DISABLE TRIGGER USER"))
        c.execute(
            text(
                "UPDATE evidoc.ingestion_runs SET "
                "started_at=statement_timestamp()-interval '2 minutes'"
            )
        )
        c.execute(text("ALTER TABLE evidoc.ingestion_runs ENABLE TRIGGER USER"))
    storage = store(extraction)
    try:
        reconcile(extraction.admin, storage)
    finally:
        storage.close()
    assert (await api.get(url)).json()["error_code"] == "interrupted"
    result = await api.post(url, headers=await headers(api, key=key))
    assert result.status_code == 201 and result.json()["attempt"] == 2


async def test_cleanup_failure_retries_without_exposing_or_erasing_unrelated_results(
    extraction: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    docs = []
    for body in [b"Delete derived", b"Keep derived"]:
        doc = (await upload(api, extraction, body=body)).json()
        docs.append(doc)
        assert (
            await api.post(path(extraction, doc), headers=await headers(api))
        ).status_code == 201
    assert (
        await api.delete(route(extraction) + "/" + docs[0]["id"], headers=await headers(api))
    ).status_code == 202
    extraction.sql(
        "UPDATE identity.auth_sessions SET revoked_at=statement_timestamp() WHERE user_id=:u",
        {"u": extraction.actors[0].user_id},
    )
    storage = store(extraction)
    real = storage.remove

    def fail(_area: str, _key: UUID) -> None:
        raise OSError("controlled unlink fault")

    try:
        monkeypatch.setattr(storage, "remove", fail)
        with pytest.raises(OSError):
            reconcile(extraction.admin, storage)
        monkeypatch.setattr(storage, "remove", real)
        assert reconcile(extraction.admin, storage).purged == 1
        assert reconcile(extraction.admin, storage).purged == 0
        with extraction.admin.connect() as c:
            values = c.execute(
                text("SELECT canonical_text,status FROM evidoc.source_spans ORDER BY status")
            ).all()
            assert any(row[0] == "Keep derived" and row[1] == "published" for row in values)
            assert any(row[0] is None and row[1] == "purged" for row in values)
    finally:
        storage.close()


async def test_actual_request_cancellation_closes_processing_and_records_no_partial_text(
    extraction: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import time

    import anyio
    from evidoc.extraction.canonical import CanonicalText, WorkBudget

    doc = (await upload(api, extraction)).json()
    url = path(extraction, doc)
    h = await headers(api)
    entered = threading.Event()

    def controlled(raw: bytes, budget: WorkBudget) -> CanonicalText:
        entered.set()
        while True:
            budget.check()
            time.sleep(0.005)

    monkeypatch.setattr(service, "extract_text", controlled)

    async def operation() -> None:
        await api.post(url, headers=h)

    async with anyio.create_task_group() as group:
        group.start_soon(operation)
        assert await anyio.to_thread.run_sync(entered.wait, 3)
        group.cancel_scope.cancel()
    with extraction.admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.source_spans")).scalar_one() == 0
        state = c.execute(text("SELECT status,error_code FROM evidoc.ingestion_runs")).one()
        assert state == ("failed", "cancelled")
    storage = store(extraction)
    try:
        with storage.locked():
            pass
    finally:
        storage.close()


async def test_processing_deadline_fails_without_publication(
    extraction: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from evidoc.extraction.canonical import CanonicalText, WorkBudget

    doc = (await upload(api, extraction)).json()
    url = path(extraction, doc)

    def expired(_raw: bytes, budget: WorkBudget) -> CanonicalText:
        budget.deadline = 0
        budget.check()
        raise AssertionError("unreachable")

    monkeypatch.setattr(service, "extract_text", expired)
    assert (await api.post(url, headers=await headers(api))).status_code == 503
    state = (await api.get(url)).json()
    assert state["status"] == "failed" and state["error_code"] == "deadline"
    assert (await api.get(url + "/preview")).status_code == 404
