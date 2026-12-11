"""Short tenant transactions around a recoverable, non-atomic filesystem lifecycle."""

import hashlib
import json
import unicodedata
from collections.abc import Iterator
from datetime import datetime
from typing import BinaryIO, Literal
from urllib.parse import unquote
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict
from sqlalchemy import Connection, Engine, text

from evidoc.auth.context import Actor
from evidoc.documents.errors import DocumentFailure
from evidoc.parsing.contract import DOCX, PDF
from evidoc.storage.local import CHUNK, PrivateStorage, StoredBytes
from evidoc.workspaces.context import tenant_transaction


class Document(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: UUID
    workspace_id: UUID
    version_id: UUID
    ordinal: int
    original_filename: str
    content_type: Literal[
        "text/plain",
        "text/markdown",
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ]
    byte_size: int
    sha256: str
    uploaded_by: UUID
    status: Literal["receiving", "stored", "missing"]
    created_at: datetime


class DocumentPage(BaseModel):
    items: list[Document]
    next_cursor: UUID | None


class Deletion(BaseModel):
    document_id: UUID
    deleted_at: datetime
    cleanup_deadline: datetime
    cleanup_status: Literal["pending"] = "pending"


SELECT = """SELECT d.id,d.workspace_id,v.id AS version_id,v.ordinal,v.original_filename,
    v.content_type,v.byte_size,v.sha256,d.uploaded_by,v.status,d.created_at
    FROM evidoc.documents d JOIN evidoc.document_versions v ON v.workspace_id=d.workspace_id
    AND v.document_id=d.id WHERE d.workspace_id=:w AND d.status='active'
    AND v.id=d.current_version_id AND v.status IN ('stored','missing')"""


def upload_name(encoded: str, declared: str) -> tuple[str, str]:
    try:
        if not encoded.isascii() or len(encoded) > 1440:
            raise ValueError
        name = unquote(encoded, encoding="utf-8", errors="strict")
        if (
            not 1 <= len(name) <= 160
            or name != name.strip()
            or name.startswith(".")
            or unicodedata.normalize("NFC", name) != name
            or any(not (c.isalnum() or c in " ._-()") for c in name)
        ):
            raise ValueError
    except (UnicodeError, ValueError):
        raise DocumentFailure(422) from None
    extension = name.rsplit(".", 1)[-1].lower()
    binary_type = {"pdf": PDF, "docx": DOCX}.get(extension)
    if binary_type is not None:
        if declared.strip().lower() != binary_type:
            raise DocumentFailure(415)
        return name, binary_type
    if extension not in {"txt", "md"}:
        raise DocumentFailure(415)
    pieces = [p.strip().lower() for p in declared.split(";")]
    allowed = {"text/plain"} if extension == "txt" else {"text/plain", "text/markdown"}
    if pieces[0] not in allowed or any(
        p not in {"charset=utf-8", 'charset="utf-8"'} for p in pieces[1:]
    ):
        raise DocumentFailure(415)
    return name, "text/plain" if extension == "txt" else "text/markdown"


def require_writer(connection: Connection, wid: UUID) -> None:
    if (
        connection.execute(text("SELECT evidoc.document_write_ok(:w)"), {"w": wid}).scalar_one()
        is not True
    ):
        raise DocumentFailure(403)


def authorize_write(engine: Engine, actor: Actor, wid: UUID) -> None:
    with tenant_transaction(engine, actor, wid) as c:
        require_writer(c, wid)


def get_document(engine: Engine, actor: Actor, wid: UUID, did: UUID) -> Document:
    with tenant_transaction(engine, actor, wid) as c:
        return select_document(c, wid, did)


def select_document(c: Connection, wid: UUID, did: UUID) -> Document:
    row = c.execute(text(SELECT + " AND d.id=:d"), {"w": wid, "d": did}).mappings().first()
    if row is None:
        raise DocumentFailure()
    return Document.model_validate(dict(row))


def list_documents(
    engine: Engine, actor: Actor, wid: UUID, limit: int, after: UUID | None
) -> DocumentPage:
    with tenant_transaction(engine, actor, wid) as c:
        rows = (
            c.execute(
                text(
                    SELECT + " AND (CAST(:after AS uuid) IS NULL OR d.id>CAST(:after AS uuid)) "
                    "ORDER BY d.id LIMIT :n"
                ),
                {"w": wid, "after": after, "n": limit + 1},
            )
            .mappings()
            .all()
        )
        items = [Document.model_validate(dict(row)) for row in rows[:limit]]
        return DocumentPage(items=items, next_cursor=items[-1].id if len(rows) > limit else None)


def finish_upload(
    engine: Engine,
    storage: PrivateStorage,
    actor: Actor,
    wid: UUID,
    key: UUID,
    received: StoredBytes,
    name: str,
    content_type: str,
) -> tuple[Document, bool]:
    """Caller owns the storage mutation lock. Never compensate an uncertain commit blindly."""
    fingerprint = hashlib.sha256(
        json.dumps(
            [name, content_type, received.sha256, received.size],
            ensure_ascii=True,
        ).encode()
    ).hexdigest()
    with tenant_transaction(engine, actor, wid) as c:
        require_writer(c, wid)
        previous = (
            c.execute(
                text(
                    "SELECT request_hash,document_id FROM evidoc.document_operations "
                    "WHERE workspace_id=:w AND actor_id=:u AND kind='upload' AND key=:key"
                ),
                {"w": wid, "u": actor.user_id, "key": key},
            )
            .mappings()
            .first()
        )
        if previous:
            if previous["request_hash"] != fingerprint:
                raise DocumentFailure(409)
            # Receiving/deleted never replay an old private response or publish implicitly.
            return select_document(c, wid, previous["document_id"]), False
        duplicate = (
            c.execute(
                text(
                    "SELECT document_id,status FROM evidoc.document_versions "
                    "WHERE workspace_id=:w AND sha256=:hash "
                    "AND status IN ('receiving','stored','missing')"
                ),
                {"w": wid, "hash": received.sha256},
            )
            .mappings()
            .first()
        )
        if duplicate and duplicate["status"] != "stored":
            raise DocumentFailure(409)
        did, vid = (duplicate["document_id"], None) if duplicate else (uuid4(), uuid4())
        if not duplicate:
            c.execute(
                text("INSERT INTO evidoc.documents(id,workspace_id,uploaded_by) VALUES (:d,:w,:u)"),
                {"d": did, "w": wid, "u": actor.user_id},
            )
            c.execute(
                text(
                    "INSERT INTO evidoc.document_versions(id,workspace_id,document_id,storage_key,"
                    "original_filename,content_type,byte_size,sha256) "
                    "VALUES (:v,:w,:d,:s,:name,:type,:size,:hash)"
                ),
                {
                    "v": vid,
                    "w": wid,
                    "d": did,
                    "s": received.key,
                    "name": name,
                    "type": content_type,
                    "size": received.size,
                    "hash": received.sha256,
                },
            )
        c.execute(
            text(
                "INSERT INTO evidoc.document_operations(workspace_id,actor_id,kind,"
                "key,request_hash,document_id) VALUES (:w,:u,'upload',:key,:hash,:d)"
            ),
            {"w": wid, "u": actor.user_id, "key": key, "hash": fingerprint, "d": did},
        )
        if duplicate:
            return select_document(c, wid, did), False
    # The receiving record is durable but inaccessible as an original/current document.
    storage.promote(received.key)
    with tenant_transaction(engine, actor, wid) as c:
        require_writer(c, wid)
        c.execute(
            text(
                "UPDATE evidoc.document_versions SET status='stored',"
                "updated_at=statement_timestamp() "
                "WHERE workspace_id=:w AND id=:v AND status='receiving'"
            ),
            {"w": wid, "v": vid},
        )
        changed = c.execute(
            text(
                "UPDATE evidoc.documents SET status='active',current_version_id=:v,"
                "updated_at=statement_timestamp() WHERE workspace_id=:w AND id=:d "
                "AND status='receiving'"
            ),
            {"v": vid, "w": wid, "d": did},
        ).rowcount
        if changed != 1:
            raise DocumentFailure(409)
        result = select_document(c, wid, did)
    return result, True


def delete_document(engine: Engine, actor: Actor, wid: UUID, did: UUID, key: UUID) -> Deletion:
    with tenant_transaction(engine, actor, wid) as c:
        require_writer(c, wid)
        c.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:d AS text),42))"), {"d": did}
        )
        previous = (
            c.execute(
                text(
                    "SELECT document_id,created_at FROM evidoc.document_operations "
                    "WHERE workspace_id=:w AND actor_id=:u AND kind='delete' AND key=:k"
                ),
                {"w": wid, "u": actor.user_id, "k": key},
            )
            .mappings()
            .first()
        )
        if previous:
            if previous["document_id"] != did:
                raise DocumentFailure(409)
            timestamp = previous["created_at"]
        else:
            timestamp = c.execute(
                text("SELECT evidoc.logical_delete_document(:w,:d)"), {"w": wid, "d": did}
            ).scalar_one()
            if timestamp is None:
                raise DocumentFailure()
            c.execute(
                text(
                    "INSERT INTO evidoc.document_operations(workspace_id,actor_id,kind,"
                    "key,document_id,created_at) VALUES (:w,:u,'delete',:k,:d,:t)"
                ),
                {"w": wid, "u": actor.user_id, "k": key, "d": did, "t": timestamp},
            )
        deadline = c.execute(
            text("SELECT CAST(:t AS timestamptz)+interval '24 hours'"), {"t": timestamp}
        ).scalar_one()
        return Deletion(document_id=did, deleted_at=timestamp, cleanup_deadline=deadline)


def open_original(
    engine: Engine, storage: PrivateStorage, actor: Actor, wid: UUID, did: UUID, vid: UUID
) -> tuple[Document, BinaryIO]:
    handle: BinaryIO | None = None
    try:
        with tenant_transaction(engine, actor, wid) as c:
            c.execute(
                text("SELECT pg_advisory_xact_lock_shared(hashtextextended(CAST(:d AS text),42))"),
                {"d": did},
            )
            row = c.execute(
                text(
                    "SELECT id FROM evidoc.documents WHERE workspace_id=:w "
                    "AND id=:d AND status='active'"
                ),
                {"w": wid, "d": did},
            ).first()
            if row is None:
                raise DocumentFailure()
            doc = select_document(c, wid, did)
            if doc.version_id != vid or doc.status != "stored":
                raise DocumentFailure()
            key = c.execute(
                text(
                    "SELECT storage_key FROM evidoc.document_versions "
                    "WHERE workspace_id=:w AND document_id=:d AND id=:v"
                ),
                {"w": wid, "d": did, "v": vid},
            ).scalar_one()
            try:
                handle = storage.open("objects", key)
            except (OSError, DocumentFailure):
                raise DocumentFailure(503) from None
            # Check corruption before headers without materializing the original in memory.
            if handle.seek(0, 2) != doc.byte_size:
                raise DocumentFailure(503)
            handle.seek(0)
            digest_builder = hashlib.sha256()
            while chunk := handle.read(CHUNK):
                digest_builder.update(chunk)
            digest = digest_builder.hexdigest()
            if digest != doc.sha256 or handle.seek(0, 2) != doc.byte_size:
                raise DocumentFailure(503)
            handle.seek(0)
        return doc, handle
    except BaseException:
        if handle:
            handle.close()
        raise


def stream_original(
    engine: Engine, actor: Actor, wid: UUID, doc: Document, handle: BinaryIO
) -> Iterator[bytes]:
    try:
        while True:
            # No transaction survives a yield/client backpressure. Never replay a stream.
            with tenant_transaction(engine, actor, wid) as c:
                c.execute(
                    text(
                        "SELECT pg_advisory_xact_lock_shared(hashtextextended(CAST(:d AS text),42))"
                    ),
                    {"d": doc.id},
                )
                row = c.execute(
                    text(
                        "SELECT id FROM evidoc.documents WHERE workspace_id=:w "
                        "AND id=:d AND status='active'"
                    ),
                    {"w": wid, "d": doc.id},
                ).first()
                if row is None:
                    return
                chunk = handle.read(CHUNK)
            if not chunk:
                return
            yield chunk
    finally:
        handle.close()
