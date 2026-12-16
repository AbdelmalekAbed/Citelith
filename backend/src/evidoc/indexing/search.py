"""Workspace-filtered native FTS with bounded plaintext results and live source guards."""

import re
from collections.abc import Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import Connection, Engine, RowMapping, text
from sqlalchemy.exc import DBAPIError

from evidoc.auth.context import Actor
from evidoc.embeddings.profile import PROFILE
from evidoc.indexing.chunking import IndexFailure
from evidoc.indexing.citations import verified_chunk
from evidoc.indexing.locators import intersections
from evidoc.indexing.profile import CONFIG, LEXICAL_PROFILE, QUERY_CHARS, QUERY_TERMS, TOP_K
from evidoc.workspaces.context import tenant_transaction

# Chunk and index RLS verify the exact immutable source tuple before ranking.
# Fetch provenance only for ranked rows. The caller still locks and rechecks each source.
# Profile v2 (LEXICAL_PROFILE). PostgreSQL normalizes the bound query once with the stored
# English configuration. Each distinct lexeme becomes one quoted literal tsquery operand, with
# quotes and backslashes doubled. Raw user text never enters tsquery syntax. Strict v1
# plainto_tsquery matches keep their exact v1 scores and order, first. Partial matches on any
# lexeme follow, ranked by matched lexeme count, then ts_rank_cd32, then stable identifiers.
SEARCH_SQL = r"""
WITH query AS (
 SELECT terms.q,terms.lexemes,
  CAST(array_to_string(CAST(terms.lexemes AS text[]),' | ') AS tsquery) AS any_q
 FROM (SELECT plainto_tsquery('pg_catalog.english',:query) AS q,
  ARRAY(SELECT CAST(chr(39) || replace(replace(l,'\','\\'),chr(39),chr(39) || chr(39))
   || chr(39) AS tsquery)
   FROM unnest(tsvector_to_array(to_tsvector('pg_catalog.english',:query))) AS l) AS lexemes
 ) terms
),
eligible_indexes AS MATERIALIZED (
 SELECT id FROM evidoc.index_runs
 WHERE workspace_id=:w AND status='succeeded' AND config_sha=:config
),
ranked AS MATERIALIZED (
 SELECT ch.id,ch.workspace_id,ch.document_id,ch.version_id,ch.extraction_id,ch.index_id,
  ch.ordinal,ch.start_offset,ch.end_offset,ch.body,ch.sha256,ch.span_id,ch.source_generation,
  ts_rank_cd(ch.terms,CASE WHEN m.strict THEN query.q ELSE query.any_q END,32) AS score,
  m.strict,m.matched
 FROM evidoc.chunks ch CROSS JOIN query
 CROSS JOIN LATERAL (
  SELECT ch.terms @@ query.q AS strict,
   (SELECT count(*) FROM unnest(query.lexemes) AS lexeme(q) WHERE ch.terms @@ lexeme.q) AS matched
 ) m
 WHERE ch.workspace_id=:w AND ch.index_id IN (SELECT id FROM eligible_indexes)
  AND ch.status='published' AND cardinality(query.lexemes)>0 AND ch.terms @@ query.any_q
 ORDER BY m.strict DESC,m.matched DESC,score DESC,ch.document_id,ch.ordinal,ch.id LIMIT :limit
)
SELECT ranked.*,v.original_filename,v.content_type,sp.canonical_starts,
 sp.byte_starts,sp.byte_ends,sp.format_locators,ir.char_count
FROM ranked JOIN evidoc.source_spans sp ON sp.workspace_id=ranked.workspace_id
 AND sp.id=ranked.span_id
JOIN evidoc.ingestion_runs ir ON ir.workspace_id=ranked.workspace_id
 AND ir.id=ranked.extraction_id
JOIN evidoc.document_versions v ON v.workspace_id=ranked.workspace_id AND v.id=ranked.version_id
ORDER BY ranked.strict DESC,ranked.matched DESC,ranked.score DESC,ranked.document_id,
 ranked.ordinal,ranked.id
"""


def query_text(value: str) -> str:
    if not 1 <= len(value) <= QUERY_CHARS or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise IndexFailure(422, "invalid_query")
    if len(re.findall(r"\w+", value, re.UNICODE)) > QUERY_TERMS:
        raise IndexFailure(422, "invalid_query")
    return value


def lexical_rows(
    connection: Connection, workspace: UUID, query: str, limit: int
) -> Sequence[RowMapping]:
    nodes = connection.execute(
        text("SELECT numnode(plainto_tsquery('pg_catalog.english',:query))"),
        {"query": query},
    ).scalar_one()
    if nodes > 63:
        raise IndexFailure(422, "invalid_query")
    return (
        connection.execute(
            text(SEARCH_SQL), {"query": query, "w": workspace, "limit": limit, "config": CONFIG}
        )
        .mappings()
        .all()
    )


def deliver(
    connection: Connection, workspace: UUID, rows: Sequence[RowMapping | dict[str, Any]]
) -> list[dict[str, object]]:
    # Keep a stable document lock order through final authority checks.
    for doc in sorted({row["document_id"] for row in rows}, key=str):
        connection.execute(
            text("SELECT pg_advisory_xact_lock_shared(hashtextextended(CAST(:d AS text),42))"),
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
        if (
            "job_id" in row
            and not connection.execute(
                text(
                    "SELECT EXISTS(SELECT 1 FROM evidoc.embedding_jobs WHERE "
                    "id=:j AND workspace_id=:w AND index_id=:i "
                    "AND status='succeeded' AND profile=:p)"
                ),
                {"j": row["job_id"], "w": workspace, "i": row["index_id"], "p": PROFILE},
            ).scalar_one()
        ):
            continue
        start, end = int(row["start_offset"]), int(row["end_offset"])
        if (
            row["workspace_id"] != workspace
            or verified_chunk(
                connection,
                workspace,
                row["document_id"],
                row["version_id"],
                row["extraction_id"],
                row["span_id"],
                row["id"],
                start,
            )
            != (row["index_id"], row["source_generation"], row["body"])
            or end - start != len(row["body"])
            or ("match_start" in row and not start <= row["match_start"] < row["match_end"] <= end)
        ):
            raise IndexFailure(503, "source_unavailable")
        item: dict[str, object] = {
            "chunk_id": str(row["id"]),
            "workspace_id": str(workspace),
            "document_id": str(row["document_id"]),
            "version_id": str(row["version_id"]),
            "extraction_id": str(row["extraction_id"]),
            "index_id": str(row["index_id"]),
            "span_id": str(row["span_id"]),
            "generation": row["source_generation"],
            "ordinal": row["ordinal"],
            "start": start,
            "end": end,
            "text": row["body"],
            "sha256": row["sha256"],
            "score": float(row["score"]),
            "original_filename": row["original_filename"],
            "content_type": row["content_type"],
            "locations": intersections(dict(row), start, end),
            "offset_unit": "unicode_code_points",
        }
        if "match_start" in row:
            lo, hi = int(row["match_start"]), int(row["match_end"])
            item["representation"] = {
                "ordinal": row["match_ordinal"],
                "cosine_distance": float(row["distance"]),
                "start": lo,
                "end": hi,
                "locations": intersections(dict(row), lo, hi),
            }
        items.append(item)
    return items


def search(
    engine: Engine, actor: Actor, workspace: UUID, query: str, limit: int = 5
) -> dict[str, object]:
    value = query_text(query)
    if type(limit) is not int or not 1 <= limit <= TOP_K:
        raise IndexFailure(422, "invalid_query")
    try:
        with tenant_transaction(engine, actor, workspace) as connection:
            connection.execute(text("SET LOCAL statement_timeout='1000ms'"))
            rows = lexical_rows(connection, workspace, value, limit)
            items = deliver(connection, workspace, rows)
        return {"items": items, "profile": LEXICAL_PROFILE, "limit": limit}
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) == "57014":
            raise IndexFailure(503, "query_deadline") from None
        raise
