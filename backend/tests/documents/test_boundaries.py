import os
import subprocess
import sys
from uuid import UUID, uuid4

import pytest
from evidoc.documents.errors import DocumentFailure
from evidoc.documents.recovery import reconcile
from evidoc.documents.service import open_original, stream_original
from evidoc.storage.local import PrivateStorage
from evidoc.workspaces.context import WorkspaceFailure, tenant_transaction
from httpx2 import AsyncClient
from sqlalchemy import event, text
from sqlalchemy.exc import DBAPIError
from tenant.conftest import TenantFixture

from .support import headers, original, root, route, store, upload
from .test_recovery import age_receiving

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.document_integration]


async def test_process_exit_releases_lock_and_leaves_collectable_partial(
    documents: TenantFixture, api: AsyncClient
) -> None:
    # Real process exit bypasses context-manager finally; no HTTP/database stand-in.
    program = """import os,sys
from pathlib import Path
from evidoc.storage.local import PrivateStorage
s=PrivateStorage(Path(sys.argv[1]),2097152,67108864,sys.argv[2])
with s.locked(), s.staging() as stage:
 stage.write(b"partial before process exit")
 stage.file.flush()
 os.fsync(stage.file.fileno())
 os._exit(19)
"""
    result = subprocess.run(
        [sys.executable, "-c", program, str(root(documents)), documents.settings.db_name],
        capture_output=True,
        check=False,
    )
    assert result.returncode == 19
    storage = store(documents)
    try:
        assert len(storage.names("staging")) == 1
        assert (await upload(api, documents)).status_code == 429
        path = root(documents) / "staging" / storage.names("staging")[0]
        os.utime(path, (1, 1))
        assert reconcile(documents.admin, storage).orphans == 1
        assert (await upload(api, documents)).status_code == 201
    finally:
        storage.close()


@pytest.mark.parametrize("change", ["membership", "role"])
async def test_revocation_after_promotion_denies_publication_and_recovery_does_not_publish(
    documents: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    real = PrivateStorage.promote

    def revoke(self: PrivateStorage, key: UUID) -> None:
        real(self, key)
        query = (
            (
                "UPDATE evidoc.memberships SET is_active=false,revoked_at=statement_timestamp() "
                "WHERE workspace_id=:w AND user_id=:u"
            )
            if change == "membership"
            else (
                "UPDATE evidoc.memberships SET role='member' WHERE workspace_id=:w AND user_id=:u"
            )
        )
        documents.sql(query, {"w": documents.spaces[2], "u": documents.actors[0].user_id})

    monkeypatch.setattr(PrivateStorage, "promote", revoke)
    assert (await upload(api, documents, space=2)).status_code == (
        404 if change == "membership" else 403
    )
    age_receiving(documents)
    storage = store(documents)
    try:
        result = reconcile(documents.admin, storage)
        assert result.abandoned == result.purged == 1
        assert storage.names("objects") == []
    finally:
        storage.close()


async def test_revocation_during_download_closes_handle_before_next_chunk(
    documents: TenantFixture, api: AsyncClient
) -> None:
    data = (await upload(api, documents, space=2, body=b"a" * 200000)).json()
    storage = store(documents)
    try:
        doc, handle = open_original(
            documents.runtime,
            storage,
            documents.actors[0],
            documents.spaces[2],
            UUID(data["id"]),
            UUID(data["version_id"]),
        )
        stream = stream_original(
            documents.runtime, documents.actors[0], documents.spaces[2], doc, handle
        )
        assert len(next(stream)) == 65536
        documents.sql(
            (
                "UPDATE evidoc.memberships SET is_active=false,revoked_at=statemen"
                "t_timestamp() WHERE workspace_id=:w AND user_id=:u"
            ),
            {"w": documents.spaces[2], "u": documents.actors[0].user_id},
        )
        with pytest.raises(WorkspaceFailure):
            next(stream)
        assert handle.closed
    finally:
        storage.close()


async def test_current_version_composite_fk_rejects_different_document_and_workspace(
    documents: TenantFixture, api: AsyncClient
) -> None:
    data = (await upload(api, documents)).json()
    with (
        pytest.raises(DBAPIError) as wrong,
        tenant_transaction(documents.runtime, documents.actors[0], documents.spaces[0]) as c,
    ):
        did = uuid4()
        c.execute(
            text("INSERT INTO evidoc.documents(id,workspace_id,uploaded_by) VALUES (:d,:w,:u)"),
            {"d": did, "w": documents.spaces[0], "u": documents.actors[0].user_id},
        )
        c.execute(
            text("UPDATE evidoc.documents SET status='active',current_version_id=:v WHERE id=:d"),
            {"v": data["version_id"], "d": did},
        )
    assert getattr(wrong.value.orig, "sqlstate", None) == "23503"


async def test_disk_reserve_refuses_upload_and_preserves_existing_data(
    documents: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        os, "fstatvfs", lambda _fd: os.statvfs_result((4096, 4096, 0, 0, 0, 0, 0, 0, 0, 255))
    )
    result = await upload(api, documents)
    assert result.status_code == 503
    assert list((root(documents) / "staging").iterdir()) == []


async def test_cleanup_rejects_unrecognized_file_without_removing_it(
    documents: TenantFixture, api: AsyncClient
) -> None:
    assert (await upload(api, documents)).status_code == 201
    unknown = root(documents) / "objects" / "unrelated.txt"
    unknown.write_text("Do not remove")
    os.chmod(unknown, 0o600)
    storage = store(documents)
    try:
        with pytest.raises(DocumentFailure):
            reconcile(documents.admin, storage)
        assert unknown.read_text() == "Do not remove"
    finally:
        storage.close()


async def test_database_failure_after_physical_unlink_can_retry_tombstone_purge(
    documents: TenantFixture, api: AsyncClient
) -> None:
    data = (await upload(api, documents)).json()
    assert (
        await api.delete(route(documents) + "/" + data["id"], headers=await headers(api))
    ).status_code == 202
    storage = store(documents)

    def stop(
        _c: object, _cursor: object, statement: str, _p: object, _ctx: object, _many: bool
    ) -> None:
        # Derived redaction now precedes unlink. Keep this fault at the original
        # post-unlink version update, rather than at an earlier derived no-op.
        if "UPDATE evidoc.document_versions SET status='purged'" in statement:
            raise RuntimeError("rollback after unlink")

    event.listen(documents.admin, "after_cursor_execute", stop)
    try:
        with pytest.raises(RuntimeError):
            reconcile(documents.admin, storage)
        assert storage.names("objects") == []
        assert (await api.get(original(route(documents), data))).status_code == 404
        event.remove(documents.admin, "after_cursor_execute", stop)
        assert reconcile(documents.admin, storage).purged == 1
    finally:
        if event.contains(documents.admin, "after_cursor_execute", stop):
            event.remove(documents.admin, "after_cursor_execute", stop)
        storage.close()


@pytest.mark.parametrize("disconnect_at", ["headers", "body"])
async def test_asgi_download_disconnect_closes_real_original_even_before_iterator_starts(
    documents: TenantFixture, api: AsyncClient, disconnect_at: str
) -> None:
    from evidoc.api.documents import OriginalResponse
    from starlette.requests import ClientDisconnect
    from starlette.types import Message

    data = (await upload(api, documents)).json()
    storage = store(documents)
    try:
        doc, handle = open_original(
            documents.runtime,
            storage,
            documents.actors[0],
            documents.spaces[0],
            UUID(data["id"]),
            UUID(data["version_id"]),
        )
        response = OriginalResponse(
            handle,
            stream_original(
                documents.runtime, documents.actors[0], documents.spaces[0], doc, handle
            ),
        )

        async def receive() -> Message:
            return {"type": "http.disconnect"}

        async def send(message: Message) -> None:
            if message["type"] == (
                "http.response.start" if disconnect_at == "headers" else "http.response.body"
            ):
                raise OSError("test client disconnected")

        with pytest.raises(ClientDisconnect):
            await response({"type": "http", "asgi": {"spec_version": "2.4"}}, receive, send)
        assert handle.closed, "Original FD must close synchronously on disconnect"
    finally:
        handle.close()
        storage.close()
