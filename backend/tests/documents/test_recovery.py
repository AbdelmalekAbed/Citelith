import os
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from evidoc.documents.recovery import reconcile
from evidoc.documents.service import delete_document, finish_upload, open_original, stream_original
from evidoc.storage.local import PrivateStorage
from httpx2 import AsyncClient
from sqlalchemy import event, text
from tenant.conftest import TenantFixture

from .support import blob, headers, original, root, route, store, upload

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.document_integration]


def age_receiving(f: TenantFixture) -> None:
    # Privileged fixture only; production triggers correctly disallow arbitrary timestamp rewrites.
    with f.admin.begin() as c:
        for table in ("documents", "document_versions"):
            c.execute(text("ALTER TABLE evidoc." + table + " DISABLE TRIGGER USER"))
            c.execute(
                text(
                    "UPDATE evidoc."
                    + table
                    + (
                        " SET updated_at=statement_timestamp()-interval '2 hours' WHERE st"
                        "atus='receiving'"
                    )
                )
            )
            c.execute(text("ALTER TABLE evidoc." + table + " ENABLE TRIGGER USER"))


async def test_filesystem_failure_after_receiving_commit_is_inaccessible_and_recoverable(
    documents: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(_self: PrivateStorage, _key: UUID) -> None:
        raise OSError("private path must never escape")

    monkeypatch.setattr(PrivateStorage, "promote", fail)
    result = await upload(api, documents)
    assert result.status_code == 503 and "private path" not in result.text
    assert (await api.get(route(documents))).json()["items"] == []
    age_receiving(documents)
    storage = store(documents)
    try:
        fixed = reconcile(documents.admin, storage)
        assert fixed.abandoned == fixed.purged == 1
        assert reconcile(documents.admin, storage).purged == 0
        assert storage.names("objects") == storage.names("staging") == []
    finally:
        storage.close()


async def test_database_transaction_rollback_removes_metadata_and_stage(
    documents: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Fault in the real runtime transaction after its first INSERT, not a mocked database.
    original_finish = finish_upload

    def faulted(*args: object) -> object:
        def stop(
            _connection: object,
            _cursor: object,
            statement: str,
            _parameters: object,
            _context: object,
            _many: bool,
        ) -> None:
            if statement.startswith("INSERT INTO evidoc.document_versions"):
                raise RuntimeError("injected rollback")

        engine = args[0]
        event.listen(engine, "after_cursor_execute", stop)
        try:
            return original_finish(*args)  # type: ignore[arg-type]
        finally:
            event.remove(engine, "after_cursor_execute", stop)

    monkeypatch.setattr("evidoc.api.documents.finish_upload", faulted)
    assert (await upload(api, documents)).status_code == 500
    with documents.admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.documents")).scalar_one() == 0
    assert list((root(documents) / "staging").iterdir()) == []
    assert list((root(documents) / "objects").iterdir()) == []


async def test_crash_after_promotion_before_publish_expires_without_resurrection(
    documents: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = PrivateStorage.promote

    def interrupted(self: PrivateStorage, key: UUID) -> None:
        real(self, key)
        raise OSError("simulated process interruption after durable rename")

    monkeypatch.setattr(PrivateStorage, "promote", interrupted)
    assert (await upload(api, documents)).status_code == 503
    assert len(list((root(documents) / "objects").iterdir())) == 1
    assert (await api.get(route(documents))).json()["items"] == []
    age_receiving(documents)
    storage = store(documents)
    try:
        result = reconcile(documents.admin, storage)
        assert result.abandoned == result.purged == 1
        assert storage.names("objects") == []
    finally:
        storage.close()


async def test_missing_blob_fails_closed_and_reconciliation_marks_missing(
    documents: TenantFixture, api: AsyncClient
) -> None:
    data = (await upload(api, documents)).json()
    (root(documents) / "objects" / blob(documents, data["id"]).hex).unlink()
    assert (await api.get(original(route(documents), data))).status_code == 503
    storage = store(documents)
    try:
        assert reconcile(documents.admin, storage).missing == 1
        assert (await api.get(route(documents) + "/" + data["id"])).json()["status"] == "missing"
        assert (await api.get(original(route(documents), data))).status_code == 404
    finally:
        storage.close()


async def test_checksum_corruption_denies_download_and_recovery_never_reads_unbounded_blob(
    documents: TenantFixture, api: AsyncClient
) -> None:
    data = (await upload(api, documents)).json()
    (root(documents) / "objects" / blob(documents, data["id"]).hex).write_bytes(
        b"X" * data["byte_size"]
    )
    assert (await api.get(original(route(documents), data))).status_code == 503
    storage = store(documents)
    try:
        assert reconcile(documents.admin, storage).missing == 1
    finally:
        storage.close()


async def test_tombstone_cleanup_after_actor_revocation_redacts_metadata_and_keeps_unrelated_bytes(
    documents: TenantFixture, api: AsyncClient
) -> None:
    data = (await upload(api, documents)).json()
    other = (await upload(api, documents, body=b"Independent")).json()
    key = blob(documents, data["id"])
    deletion_headers = await headers(api)
    assert (
        await api.delete(route(documents) + "/" + data["id"], headers=deletion_headers)
    ).status_code == 202
    documents.sql(
        (
            "UPDATE evidoc.memberships SET is_active=false,revoked_at=statemen"
            "t_timestamp() WHERE workspace_id=:w AND user_id=:u"
        ),
        {"w": documents.spaces[2], "u": documents.actors[0].user_id},
    )
    documents.sql(
        "UPDATE identity.auth_sessions SET revoked_at=statement_timestamp() WHERE user_id=:u",
        {"u": documents.actors[0].user_id},
    )
    storage = store(documents)
    try:
        assert reconcile(documents.admin, storage).purged == 1
        assert not (root(documents) / "objects" / key.hex).exists()
        assert (root(documents) / "objects" / blob(documents, other["id"]).hex).exists()
        assert reconcile(documents.admin, storage).purged == 0
        with documents.admin.connect() as c:
            row = c.execute(
                text(
                    "SELECT status,storage_key,original_filename,sha256,byte_size FROM"
                    " evidoc.document_versions WHERE document_id=:d"
                ),
                {"d": data["id"]},
            ).one()
            assert tuple(row) == ("purged", None, None, None, None)
    finally:
        storage.close()


async def test_aged_unreferenced_stage_and_object_are_collected_recent_files_preserved(
    documents: TenantFixture, api: AsyncClient
) -> None:
    assert (await upload(api, documents)).status_code == 201
    storage = store(documents)
    try:
        for area in ("staging", "objects"):
            for age in (0, 7200):
                path = root(documents) / area / uuid4().hex
                path.write_bytes(b"Orphan")
                os.chmod(path, 0o600)
                now = datetime.now(UTC).timestamp() - age
                os.utime(path, (now, now))
        result = reconcile(documents.admin, storage)
        assert result.orphans == 2
        assert len(storage.names("objects")) == 2 and len(storage.names("staging")) == 1
    finally:
        storage.close()


async def test_cleanup_unlink_failure_rolls_back_and_retry_safely_finishes(
    documents: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = (await upload(api, documents)).json()
    assert (
        await api.delete(route(documents) + "/" + data["id"], headers=await headers(api))
    ).status_code == 202
    storage = store(documents)
    real = storage.remove

    def fail(_area: str, _key: UUID) -> None:
        raise OSError("unlink fault")

    try:
        monkeypatch.setattr(storage, "remove", fail)
        with pytest.raises(OSError):
            reconcile(documents.admin, storage)
        assert (await api.get(original(route(documents), data))).status_code == 404
        monkeypatch.setattr(storage, "remove", real)
        assert reconcile(documents.admin, storage).purged == 1
    finally:
        storage.close()


async def test_concurrent_delete_same_key_and_active_stream_stops_after_tombstone(
    documents: TenantFixture, api: AsyncClient
) -> None:
    data = (await upload(api, documents, body=b"x" * 200000)).json()
    storage = store(documents)
    actor, wid, key = documents.actors[0], documents.spaces[0], uuid4()
    try:
        doc, handle = open_original(
            documents.runtime, storage, actor, wid, UUID(data["id"]), UUID(data["version_id"])
        )
        iterator = stream_original(documents.runtime, actor, wid, doc, handle)
        assert len(next(iterator)) == 65536
        with ThreadPoolExecutor(max_workers=2) as workers:
            futures = [
                workers.submit(delete_document, documents.runtime, actor, wid, doc.id, key)
                for _ in range(2)
            ]
            results = [future.result(timeout=10) for future in futures]
        assert results[0] == results[1]
        assert list(iterator) == [] and handle.closed
        assert reconcile(documents.admin, storage).purged == 1
        assert (await api.get(original(route(documents), data))).status_code == 404
    finally:
        storage.close()
