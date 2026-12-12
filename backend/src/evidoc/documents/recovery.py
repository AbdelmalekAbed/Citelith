"""Offline, bounded and idempotent reconciliation. No scheduler or runtime bypass."""

import hashlib
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Engine, text

from evidoc.documents.errors import DocumentFailure
from evidoc.embeddings.recovery import purge as purge_embeddings
from evidoc.extraction.recovery import recover_runs
from evidoc.indexing.recovery import recover as recover_index
from evidoc.storage.local import CHUNK, PrivateStorage


@dataclass
class RecoveryResult:
    examined: int = 0
    abandoned: int = 0
    purged: int = 0
    orphans: int = 0
    missing: int = 0
    overdue: int = 0
    next_cursor: UUID | None = None
    embeddings_purged: int = 0
    indexes_recovered: int = 0
    indexes_purged: int = 0
    extractions_recovered: int = 0
    extractions_purged: int = 0


def reconcile(
    engine: Engine, storage: PrivateStorage, *, limit: int = 100, after: UUID | None = None
) -> RecoveryResult:
    if not 1 <= limit <= 100:
        raise ValueError("Recovery limit must be 1..100")
    result = RecoveryResult()
    with storage.locked(), engine.begin() as c:
        c.execute(text("SET LOCAL ROLE evidoc_cleanup_fn"))
        if c.execute(text("SELECT current_user")).scalar_one() != "evidoc_cleanup_fn":
            raise DocumentFailure(503)
        rows = (
            c.execute(
                text(
                    "SELECT id,workspace_id,document_id,storage_key,sha256,byte_size,status,"
                    "updated_at < statement_timestamp()-interval '1 hour' AS stale "
                    "FROM evidoc.document_versions WHERE status<>'purged' "
                    "AND (CAST(:a AS uuid) IS NULL OR id>CAST(:a AS uuid)) ORDER BY id LIMIT :n"
                ),
                {"a": after, "n": limit},
            )
            .mappings()
            .all()
        )
        for row in rows:
            result.examined += 1
            result.next_cursor = row["id"]
            params = {"w": row["workspace_id"], "d": row["document_id"], "v": row["id"]}
            status = row["status"]
            if status == "receiving" and row["stale"]:
                c.execute(
                    text(
                        "UPDATE evidoc.document_versions SET status='deleted',"
                        "updated_at=statement_timestamp() WHERE workspace_id=:w AND id=:v"
                    ),
                    params,
                )
                c.execute(
                    text(
                        "UPDATE evidoc.documents SET status='deleted',generation=generation+1,"
                        "deleted_at=statement_timestamp(),updated_at=statement_timestamp() "
                        "WHERE workspace_id=:w AND id=:d AND status='receiving'"
                    ),
                    params,
                )
                result.abandoned += 1
                status = "deleted"
            if status == "deleted":
                overdue = c.execute(
                    text(
                        "SELECT deleted_at < statement_timestamp()-interval '24 hours' "
                        "FROM evidoc.documents WHERE workspace_id=:w AND id=:d"
                    ),
                    params,
                ).scalar_one()
                result.overdue += int(overdue)
                result.embeddings_purged += purge_embeddings(c, row["workspace_id"], row["id"])
                result.indexes_purged += recover_index(c, row["workspace_id"], row["id"], True)
                result.extractions_purged += recover_runs(c, row["workspace_id"], row["id"], True)
                # Unlink only this version's private key; dedup never shares a blob.
                for area in ("staging", "objects"):
                    storage.remove(area, row["storage_key"])
                c.execute(
                    text(
                        "UPDATE evidoc.document_versions SET status='purged',storage_key=NULL,"
                        "original_filename=NULL,content_type=NULL,byte_size=NULL,sha256=NULL,"
                        "updated_at=statement_timestamp() WHERE workspace_id=:w AND id=:v"
                    ),
                    params,
                )
                c.execute(
                    text(
                        "UPDATE evidoc.documents SET status='purged',current_version_id=NULL,"
                        "purged_at=statement_timestamp(),updated_at=statement_timestamp() "
                        "WHERE workspace_id=:w AND id=:d AND status='deleted'"
                    ),
                    params,
                )
                c.execute(
                    text(
                        "UPDATE evidoc.document_operations SET request_hash=NULL "
                        "WHERE workspace_id=:w AND document_id=:d "
                        "AND kind IN ('upload','embedding')"
                    ),
                    params,
                )
                result.purged += 1
            elif status in ("stored", "missing"):
                result.indexes_recovered += recover_index(c, row["workspace_id"], row["id"], False)
                result.extractions_recovered += recover_runs(
                    c, row["workspace_id"], row["id"], False
                )
                intact = False
                try:
                    with storage.open("objects", row["storage_key"]) as file:
                        if file.seek(0, 2) == row["byte_size"]:
                            file.seek(0)
                            digest = hashlib.sha256()
                            while chunk := file.read(CHUNK):
                                digest.update(chunk)
                            intact = digest.hexdigest() == row["sha256"]
                except FileNotFoundError:
                    pass
                if not intact:
                    result.missing += 1
                    if status == "stored":
                        c.execute(
                            text(
                                "UPDATE evidoc.document_versions SET status='missing',"
                                "updated_at=statement_timestamp() WHERE workspace_id=:w AND id=:v"
                            ),
                            params,
                        )
        # Files have generated UUIDs only. Never remove unknown names, symlinks or directories.
        remaining = limit
        for area in ("staging", "objects"):
            for name in storage.names(area):
                if remaining == 0:
                    break
                key = UUID(hex=name)
                if not storage.older_than(area, key, 3600):
                    continue
                referenced = c.execute(
                    text("SELECT 1 FROM evidoc.document_versions WHERE storage_key=:s LIMIT 1"),
                    {"s": key},
                ).first()
                if referenced is None:
                    storage.remove(area, key)
                    result.orphans += 1
                    remaining -= 1
        # Minimum24h idempotency; expired records contain no cached response bodies.
        c.execute(
            text(
                "DELETE FROM evidoc.document_operations WHERE (workspace_id,actor_id,kind,key) IN "
                "(SELECT workspace_id,actor_id,kind,key FROM evidoc.document_operations "
                "WHERE created_at<statement_timestamp()-interval '24 hours' ORDER BY created_at "
                "LIMIT :n)"
            ),
            {"n": limit},
        )
    return result
