"""Reconstruct an immutable published chunk under the caller's tenant and source lock."""

from hashlib import sha256
from uuid import UUID

from sqlalchemy import Connection, text

from evidoc.indexing.chunking import SIZE


def exact_excerpt(body: str, canonical: str, digest: str, length: int) -> bool:
    return (
        0 < length <= SIZE
        and len(body) == length
        and body == canonical
        and sha256(body.encode()).hexdigest() == digest
    )


def verified_chunk(
    connection: Connection,
    workspace: UUID,
    document: UUID,
    version: UUID,
    run: UUID,
    span: UUID,
    chunk: UUID,
    start: int,
) -> tuple[UUID, int, str] | None:
    row = (
        connection.execute(
            text("""
        SELECT ch.index_id,ch.source_generation,ch.body,ch.sha256,
               ch.end_offset-ch.start_offset AS length,
               substring(sp.canonical_text FROM ch.start_offset+1
                         FOR ch.end_offset-ch.start_offset) AS canonical
        FROM evidoc.chunks ch JOIN evidoc.source_spans sp
          ON sp.workspace_id=ch.workspace_id AND sp.id=ch.span_id
          AND sp.run_id=ch.extraction_id AND sp.source_generation=ch.source_generation
        WHERE ch.workspace_id=:w AND ch.document_id=:d AND ch.version_id=:v
          AND ch.extraction_id=:r AND ch.span_id=:s AND ch.id=:chunk
          AND ch.status='published' AND ch.start_offset=:start
        """),
            {
                "w": workspace,
                "d": document,
                "v": version,
                "r": run,
                "s": span,
                "chunk": chunk,
                "start": start,
            },
        )
        .mappings()
        .first()
    )
    if not row or not exact_excerpt(row["body"], row["canonical"], row["sha256"], row["length"]):
        return None
    return row["index_id"], row["source_generation"], row["body"]
