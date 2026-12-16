"""Exact semantic ranking and reciprocal rank fusion over authorized source chunks."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from time import monotonic
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import Connection, Engine, RowMapping, text
from sqlalchemy.exc import DBAPIError

from evidoc.auth.context import Actor
from evidoc.embeddings.profile import PROFILE
from evidoc.embeddings.query_ipc import QUERY_SECONDS, QueryError, get_vector
from evidoc.indexing.chunking import IndexFailure
from evidoc.indexing.profile import CONFIG, LEXICAL_PROFILE, TOP_K
from evidoc.indexing.search import deliver, lexical_rows, query_text
from evidoc.workspaces.context import tenant_transaction

__all__ = [
    "LEXICAL_PROFILE",
    "Fusion",
    "Mode",
    "bounded_statement",
    "coverage",
    "reciprocal_rank",
    "response",
    "retrieve",
    "semantic_rows",
]

Mode = Literal["lexical", "semantic", "hybrid"]

SEMANTIC_SQL = """
WITH eligible_jobs AS MATERIALIZED (
 SELECT j.id FROM evidoc.embedding_jobs j JOIN evidoc.index_runs i ON i.id=j.index_id
  AND i.workspace_id=j.workspace_id
 WHERE j.workspace_id=:w AND j.status='succeeded' AND j.profile=:model
  AND i.status='succeeded' AND i.config_sha=:config
),
distances AS MATERIALIZED (
 SELECT v.chunk_id,v.job_id,v.ordinal AS match_ordinal,
  v.start_offset AS match_start,v.end_offset AS match_end,
  v.embedding OPERATOR(extensions.<=>) CAST(:query AS extensions.vector(384)) AS distance
 FROM evidoc.embedding_vectors v
 WHERE v.workspace_id=:w AND v.job_id IN (SELECT id FROM eligible_jobs) AND v.embedding IS NOT NULL
),
best AS (
 SELECT DISTINCT ON (chunk_id) * FROM distances ORDER BY chunk_id,distance,match_ordinal
),
ranked AS MATERIALIZED (
 SELECT ch.id,ch.workspace_id,ch.document_id,ch.version_id,ch.extraction_id,ch.index_id,
  ch.ordinal,ch.start_offset,ch.end_offset,ch.body,ch.sha256,ch.span_id,ch.source_generation,
  best.job_id,best.match_start,best.match_end,best.match_ordinal,best.distance,
  1.0-best.distance AS score
 FROM best JOIN evidoc.chunks ch ON ch.id=best.chunk_id
 WHERE ch.workspace_id=:w AND ch.status='published'
 ORDER BY best.distance,ch.document_id,ch.ordinal,ch.id LIMIT :limit
)
SELECT ranked.*,v.original_filename,v.content_type,sp.canonical_starts,
 sp.byte_starts,sp.byte_ends,sp.format_locators,ir.char_count
FROM ranked JOIN evidoc.source_spans sp ON sp.workspace_id=ranked.workspace_id
 AND sp.id=ranked.span_id
JOIN evidoc.ingestion_runs ir ON ir.workspace_id=ranked.workspace_id
 AND ir.id=ranked.extraction_id
JOIN evidoc.document_versions v ON v.workspace_id=ranked.workspace_id AND v.id=ranked.version_id
ORDER BY ranked.distance,ranked.document_id,ranked.ordinal,ranked.id
"""

COVERAGE_SQL = """
WITH eligible AS MATERIALIZED (
 SELECT id,chunk_count FROM evidoc.index_runs
 WHERE workspace_id=:w AND status='succeeded' AND config_sha=:config
)
SELECT count(*) AS lexical_documents, coalesce(sum(e.chunk_count),0) AS lexical_chunks,
 count(j.id) AS semantic_documents, coalesce(sum(j.total_chunks),0) AS semantic_chunks,
 coalesce(sum(j.representation_count),0) AS representations
FROM eligible e LEFT JOIN evidoc.embedding_jobs j ON j.index_id=e.id
 AND j.workspace_id=:w AND j.status='succeeded' AND j.profile=:model
"""


@dataclass(frozen=True)
class Fusion:
    constant: int = 60
    depth: int = 10


def reciprocal_rank(
    lexical: Sequence[RowMapping | dict[str, Any]],
    semantic: Sequence[RowMapping | dict[str, Any]],
    limit: int,
    profile: Fusion,
) -> list[dict[str, Any]]:
    scores: dict[UUID, float] = {}
    rows: dict[UUID, dict[str, Any]] = {}
    for ranking in (lexical, semantic):
        seen: set[UUID] = set()
        for row in ranking:
            chunk = row["id"]
            if chunk in seen:
                continue
            seen.add(chunk)
            scores[chunk] = scores.get(chunk, 0.0) + 1 / (profile.constant + len(seen))
            rows[chunk] = dict(row)
            if len(seen) == profile.depth:
                break
    identifiers = sorted(
        scores,
        key=lambda chunk: (
            -scores[chunk],
            rows[chunk]["document_id"],
            rows[chunk]["ordinal"],
            chunk,
        ),
    )
    return [{**rows[chunk], "score": scores[chunk]} for chunk in identifiers[:limit]]


def coverage(connection: Connection, workspace: UUID) -> dict[str, int]:
    row = (
        connection.execute(text(COVERAGE_SQL), {"w": workspace, "config": CONFIG, "model": PROFILE})
        .mappings()
        .one()
    )
    return {name: int(value) for name, value in row.items()}


def semantic_rows(
    connection: Connection, workspace: UUID, vector: tuple[float, ...], limit: int
) -> Sequence[RowMapping]:
    return (
        connection.execute(
            text(SEMANTIC_SQL),
            {
                "w": workspace,
                "config": CONFIG,
                "model": PROFILE,
                "query": "[" + ",".join(format(x, ".9g") for x in vector) + "]",
                "limit": limit,
            },
        )
        .mappings()
        .all()
    )


def retrieve(
    engine: Engine,
    actor: Actor,
    database: str,
    workspace: UUID,
    query: str,
    limit: int,
    mode: Mode,
    deadline: float,
    check: Callable[[], None],
    *,
    profile: Fusion = Fusion(),
    timings: dict[str, float] | None = None,
) -> dict[str, object]:
    value = query_text(query)
    if type(limit) is not int or not 1 <= limit <= TOP_K:
        raise IndexFailure(422, "invalid_query")
    vector = None
    request_db_ms = 0.0
    try:
        if mode != "lexical":
            began = monotonic()
            with tenant_transaction(engine, actor, workspace) as connection:
                bounded_statement(connection, deadline)
                available = coverage(connection, workspace)
            request_db_ms = (monotonic() - began) * 1000
            if not available["semantic_documents"]:
                return response(mode, None, available, [], limit)
            check()
            vector = get_vector(database, value, min(deadline, monotonic() + QUERY_SECONDS), check)
            if timings is not None:
                timings.update(
                    query_wait_ms=vector.wait_ms,
                    query_encode_ms=vector.encode_ms,
                    query_exchange_ms=vector.exchange_ms,
                )
        started = monotonic()
        with tenant_transaction(engine, actor, workspace) as connection:
            bounded_statement(connection, deadline)
            available = coverage(connection, workspace)
            if mode != "lexical" and not available["semantic_documents"]:
                return response(mode, None, available, [], limit)
            candidate_limit = max(limit, profile.depth) if mode == "hybrid" else limit
            lexical = (
                lexical_rows(connection, workspace, value, candidate_limit)
                if mode != "semantic"
                else []
            )
            semantic = (
                semantic_rows(connection, workspace, vector.values, candidate_limit)
                if vector is not None
                else []
            )
            fused = monotonic()
            ranked = (
                reciprocal_rank(lexical, semantic, limit, profile)
                if mode == "hybrid"
                else semantic
                if mode == "semantic"
                else lexical
            )
            fusion_ms = (monotonic() - fused) * 1000
            bounded_statement(connection, deadline)
            items = deliver(connection, workspace, ranked)
            check()
            if monotonic() >= deadline:
                raise IndexFailure(503, "query_deadline")
        if timings is not None:
            timings.update(
                db_ms=request_db_ms + (monotonic() - started) * 1000 - fusion_ms,
                fusion_ms=fusion_ms,
            )
        return response(mode, mode, available, items, limit)
    except QueryError as error:
        code = str(error)
        raise IndexFailure(422 if code == "invalid_query" else 503, code) from None
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) == "57014":
            raise IndexFailure(503, "query_deadline") from None
        raise


def bounded_statement(connection: Connection, deadline: float) -> None:
    left = int((deadline - monotonic()) * 1000)
    if left <= 0:
        raise IndexFailure(503, "query_deadline")
    connection.execute(
        text("SELECT set_config('statement_timeout',:ms,true)"), {"ms": str(min(left, 1000))}
    )


def response(
    requested: Mode,
    executed: Mode | None,
    available: dict[str, int],
    items: list[dict[str, object]],
    limit: int,
) -> dict[str, object]:
    return {
        "items": items,
        "profile": LEXICAL_PROFILE if requested == "lexical" else PROFILE,
        "limit": limit,
        "requested_mode": requested,
        "executed_mode": executed,
        "coverage": available,
        "state": "searched" if executed else "no_semantic_index",
    }
