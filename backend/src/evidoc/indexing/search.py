"""Workspace-filtered native FTS with bounded plaintext results and live source guards."""

import re
from uuid import UUID

from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

from evidoc.auth.context import Actor
from evidoc.indexing.chunking import IndexFailure
from evidoc.indexing.locators import intersections
from evidoc.indexing.profile import CONFIG, QUERY_CHARS, QUERY_TERMS, TOP_K
from evidoc.workspaces.context import tenant_transaction

SEARCH_SQL = """
WITH query AS (SELECT plainto_tsquery('pg_catalog.english',:query) AS q)
SELECT ch.id,ch.document_id,ch.version_id,ch.extraction_id,ch.index_id,ch.ordinal,
 ch.start_offset,ch.end_offset,ch.body,ch.sha256,ch.span_id,ch.source_generation,
 ts_rank_cd(ch.terms,query.q,32) AS score,v.original_filename,v.content_type,
 sp.canonical_starts,sp.byte_starts,sp.byte_ends,sp.format_locators,ir.char_count
FROM evidoc.chunks ch JOIN evidoc.index_runs idx
 ON idx.workspace_id=ch.workspace_id AND idx.id=ch.index_id
JOIN evidoc.source_spans sp ON sp.workspace_id=ch.workspace_id AND sp.id=ch.span_id
JOIN evidoc.ingestion_runs ir ON ir.workspace_id=ch.workspace_id AND ir.id=ch.extraction_id
JOIN evidoc.document_versions v ON v.workspace_id=ch.workspace_id AND v.id=ch.version_id
JOIN evidoc.documents d ON d.workspace_id=ch.workspace_id AND d.id=ch.document_id
CROSS JOIN query
WHERE ch.workspace_id=:w AND idx.status='succeeded' AND idx.config_sha=:config
 AND ch.status='published' AND ir.status='succeeded' AND sp.status='published'
 AND d.status='active' AND d.current_version_id=ch.version_id AND v.status='stored'
 AND d.generation=ch.source_generation AND ch.terms @@ query.q AND numnode(query.q)>0
ORDER BY score DESC,ch.document_id,ch.ordinal,ch.id LIMIT :limit
"""


def query_text(value: str) -> str:
    if not 1 <= len(value) <= QUERY_CHARS or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise IndexFailure(422, "invalid_query")
    if len(re.findall(r"\w+", value, re.UNICODE)) > QUERY_TERMS:
        raise IndexFailure(422, "invalid_query")
    return value


def search(
    engine: Engine, actor: Actor, workspace: UUID, query: str, limit: int = 5
) -> dict[str, object]:
    value = query_text(query)
    if type(limit) is not int or not 1 <= limit <= TOP_K:
        raise IndexFailure(422, "invalid_query")
    try:
        with tenant_transaction(engine, actor, workspace) as connection:
            connection.execute(text("SET LOCAL statement_timeout='1000ms'"))
            nodes = connection.execute(
                text("SELECT numnode(plainto_tsquery('pg_catalog.english',:query))"),
                {"query": value},
            ).scalar_one()
            if nodes > 63:
                raise IndexFailure(422, "invalid_query")
            rows = (
                connection.execute(
                    text(SEARCH_SQL),
                    {
                        "query": value,
                        "w": workspace,
                        "limit": limit,
                        "config": CONFIG,
                    },
                )
                .mappings()
                .all()
            )
            # Keep a stable document lock order through final authority checks.
            for doc in sorted({row["document_id"] for row in rows}, key=str):
                connection.execute(
                    text(
                        "SELECT pg_advisory_xact_lock_shared(hashtextextended(CAST(:d AS text),42))"
                    ),
                    {"d": doc},
                )
            items = []
            for row in rows:
                live = connection.execute(
                    text("SELECT evidoc.index_source_live(:w,:d,:v,:r,:g,:s)"),
                    {
                        "w": workspace,
                        "d": row["document_id"],
                        "v": row["version_id"],
                        "r": row["extraction_id"],
                        "g": row["source_generation"],
                        "s": row["span_id"],
                    },
                ).scalar_one()
                if not live:
                    continue
                items.append(
                    {
                        "chunk_id": str(row["id"]),
                        "workspace_id": str(workspace),
                        "document_id": str(row["document_id"]),
                        "version_id": str(row["version_id"]),
                        "extraction_id": str(row["extraction_id"]),
                        "index_id": str(row["index_id"]),
                        "span_id": str(row["span_id"]),
                        "generation": row["source_generation"],
                        "ordinal": row["ordinal"],
                        "start": row["start_offset"],
                        "end": row["end_offset"],
                        "text": row["body"],
                        "sha256": row["sha256"],
                        "score": float(row["score"]),
                        "original_filename": row["original_filename"],
                        "content_type": row["content_type"],
                        "locations": intersections(
                            dict(row), row["start_offset"], row["end_offset"]
                        ),
                        "offset_unit": "unicode_code_points",
                    }
                )
        return {"items": items, "profile": "english-plain-ts_rank_cd32", "limit": limit}
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) == "57014":
            raise IndexFailure(503, "query_deadline") from None
        raise
