"""Offline redaction before any parent chunk is redacted."""

from uuid import UUID

from sqlalchemy import Connection, text


def purge(c: Connection, workspace: UUID, version: UUID) -> int:
    params = {"w": workspace, "v": version}
    c.execute(
        text(
            "UPDATE evidoc.embedding_vectors SET embedding=NULL,start_offset=NULL,end_offset=NULL,"
            "text_sha=NULL WHERE workspace_id=:w AND version_id=:v AND payload_bytes>0"
        ),
        params,
    )
    return c.execute(
        text(
            "UPDATE evidoc.embedding_jobs SET status='purged',actor_id=NULL,session_id=NULL,"
            "claim_hash=NULL,lease_until=NULL,total_chunks=NULL,completed_chunks=0,"
            "representation_count=NULL,error_code=NULL,claimed_at=NULL,heartbeat_at=NULL,"
            "recovered_at=NULL,cancelled_at=NULL "
            "WHERE workspace_id=:w AND version_id=:v AND status<>'purged'"
        ),
        params,
    ).rowcount
