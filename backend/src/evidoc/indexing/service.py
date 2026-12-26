"""Durable indexing claims, exact source computation and authorized atomic publication."""

import hashlib
from collections.abc import Callable, Mapping
from contextlib import suppress
from itertools import batched
from time import monotonic
from typing import Any
from uuid import UUID, uuid4, uuid5

from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError

from evidoc.auth.context import Actor
from evidoc.documents.service import require_writer
from evidoc.extraction.canonical import ExtractionFailure, WorkBudget
from evidoc.extraction.service import run_result
from evidoc.indexing.chunking import IndexFailure
from evidoc.indexing.passages import passages
from evidoc.indexing.profile import CONFIG, NAME, VERSION
from evidoc.storage.local import PrivateStorage
from evidoc.workspaces.context import tenant_transaction

BATCH = 128
IDENTITY = (
    "workspace_id",
    "document_id",
    "version_id",
    "extraction_id",
    "source_generation",
    "span_id",
)


def eligible(
    connection: Connection, workspace: UUID, document: UUID, version: UUID
) -> Mapping[str, Any]:
    run = run_result(connection, workspace, document, version)
    if run.status != "succeeded":
        raise IndexFailure(409)
    row = (
        connection.execute(
            text(
                "SELECT sp.id AS span_id,sp.workspace_id,sp.document_id,sp.version_id,sp.run_id AS "
                "extraction_id,sp.source_generation,sp.canonical_text,sp.canonical_starts,"
                "sp.byte_starts,sp.byte_ends,sp.format_locators,ir.output_sha,ir.char_count "
                "FROM evidoc.source_spans sp JOIN evidoc.ingestion_runs ir ON ir.workspace_id="
                "sp.workspace_id AND ir.id=sp.run_id WHERE sp.workspace_id=:w AND sp.run_id=:r "
                "AND sp.status='published' AND ir.status='succeeded'"
            ),
            {"w": workspace, "r": run.id},
        )
        .mappings()
        .first()
    )
    if row is None:
        raise IndexFailure(404)
    return dict(row)


def descriptor(connection: Connection, source: Mapping[str, Any]) -> dict[str, Any]:
    row = (
        connection.execute(
            text(
                "SELECT id,status,attempt,chunk_count,error_code,finished_at "
                "FROM evidoc.index_runs "
                "WHERE workspace_id=:w AND span_id=:span AND config_sha=:config"
            ),
            {"w": source["workspace_id"], "span": source["span_id"], "config": CONFIG},
        )
        .mappings()
        .first()
    )
    # An index from an earlier profile stays until its replacement succeeds, but is not searched.
    outdated = (row is None or row["status"] != "succeeded") and connection.execute(
        text(
            "SELECT EXISTS(SELECT 1 FROM evidoc.index_runs WHERE workspace_id=:w "
            "AND span_id=:span AND config_sha<>:config AND status='succeeded')"
        ),
        {"w": source["workspace_id"], "span": source["span_id"], "config": CONFIG},
    ).scalar_one()
    return {
        "workspace_id": str(source["workspace_id"]),
        "document_id": str(source["document_id"]),
        "version_id": str(source["version_id"]),
        "extraction_id": str(source["extraction_id"]),
        "span_id": str(source["span_id"]),
        "generation": source["source_generation"],
        "profile_name": NAME,
        "profile_version": VERSION,
        "config_sha": CONFIG,
        "outdated": bool(outdated),
        **(
            dict(row)
            if row
            else {
                "id": None,
                "status": "not_requested",
                "attempt": 0,
                "chunk_count": None,
                "error_code": None,
                "finished_at": None,
            }
        ),
    }


def status(
    engine: Engine, actor: Actor, workspace: UUID, document: UUID, version: UUID
) -> dict[str, Any]:
    with tenant_transaction(engine, actor, workspace) as connection:
        return descriptor(connection, eligible(connection, workspace, document, version))


def fail(engine: Engine, actor: Actor, workspace: UUID, run: UUID, token: UUID, code: str) -> None:
    with suppress(Exception), tenant_transaction(engine, actor, workspace) as connection:
        connection.execute(
            text(
                "UPDATE evidoc.index_runs SET status='failed',attempt_token=NULL,error_code=:code,"
                "finished_at=statement_timestamp() WHERE workspace_id=:w AND id=:r "
                "AND status='running' AND attempt_token=:token"
            ),
            {"w": workspace, "r": run, "token": token, "code": code},
        )


def publish(
    engine: Engine,
    storage: PrivateStorage,
    actor: Actor,
    workspace: UUID,
    document: UUID,
    version: UUID,
    key: UUID,
    cancelled: Callable[[], None] = lambda: None,
) -> tuple[dict[str, Any], bool]:
    try:
        return _publish(engine, storage, actor, workspace, document, version, key, cancelled)
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) == "54000":
            raise IndexFailure(429, "resource_limit") from None
        raise


def _publish(
    engine: Engine,
    storage: PrivateStorage,
    actor: Actor,
    workspace: UUID,
    document: UUID,
    version: UUID,
    key: UUID,
    cancelled: Callable[[], None],
) -> tuple[dict[str, Any], bool]:
    budget = WorkBudget(monotonic() + 10, cancelled)
    token = uuid4()
    with storage.locked():
        with tenant_transaction(engine, actor, workspace) as connection:
            require_writer(connection, workspace)
            source = eligible(connection, workspace, document, version)
            fingerprint = hashlib.sha256(
                f"{document}:{version}:{source['extraction_id']}:{CONFIG}".encode()
            ).hexdigest()
            intent = connection.execute(
                text(
                    "SELECT request_hash FROM evidoc.document_operations WHERE workspace_id=:w "
                    "AND actor_id=:u AND kind='index' AND key=:k"
                ),
                {"w": workspace, "u": actor.user_id, "k": key},
            ).first()
            if intent and intent[0] != fingerprint:
                raise IndexFailure(409)
            current = descriptor(connection, source)
            if not intent:
                connection.execute(
                    text(
                        "INSERT INTO evidoc.document_operations(workspace_id,actor_id,kind,key,"
                        "request_hash,document_id) VALUES (:w,:u,'index',:key,:sha,:d)"
                    ),
                    {
                        "w": workspace,
                        "u": actor.user_id,
                        "key": key,
                        "sha": fingerprint,
                        "d": document,
                    },
                )
            if current["status"] == "succeeded":
                return current, False
            if current["attempt"] >= 3:
                raise IndexFailure(409)
            run = current["id"] or uuid4()
            if current["status"] == "running":
                stale = connection.execute(
                    text(
                        "SELECT started_at<statement_timestamp()-interval '60 seconds' "
                        "FROM evidoc.index_runs WHERE id=:r"
                    ),
                    {"r": run},
                ).scalar_one()
                if not stale:
                    raise IndexFailure(409)
            if current["id"] is None:
                connection.execute(
                    text(
                        "INSERT INTO evidoc.index_runs(id,workspace_id,document_id,version_id,"
                        "extraction_id,source_generation,span_id,initiated_by,last_attempt_by,"
                        "attempt_token,input_sha,profile_version,config_sha) "
                        "VALUES(:r,:workspace_id,:document_id,:version_id,"
                        ":extraction_id,:source_generation,:span_id,:u,:u,:token,:output_sha,"
                        ":profile,:config)"
                    ),
                    {
                        **source,
                        "r": run,
                        "u": actor.user_id,
                        "token": token,
                        "profile": VERSION,
                        "config": CONFIG,
                    },
                )
            else:
                connection.execute(
                    text(
                        "UPDATE evidoc.index_runs SET status='running',attempt=attempt+1,"
                        "attempt_token=:token,last_attempt_by=:u,started_at=statement_timestamp(),"
                        "finished_at=NULL,error_code=NULL WHERE workspace_id=:w AND id=:r"
                    ),
                    {"token": token, "u": actor.user_id, "w": workspace, "r": run},
                )
        try:
            canonical = source["canonical_text"]
            if hashlib.sha256(canonical.encode()).hexdigest() != source["output_sha"]:
                raise IndexFailure(503)
            chunks = passages(canonical, source["format_locators"], budget.check)
            if not chunks:
                raise IndexFailure()
            digest = hashlib.sha256(",".join(chunk.sha256 for chunk in chunks).encode()).hexdigest()
            with tenant_transaction(engine, actor, workspace) as connection:
                connection.execute(
                    text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:d AS text),42))"),
                    {"d": document},
                )
                require_writer(connection, workspace)
                fresh = eligible(connection, workspace, document, version)
                if any(
                    fresh[k] != source[k]
                    for k in ("span_id", "extraction_id", "source_generation", "output_sha")
                ):
                    raise IndexFailure(409)
                current_token = connection.execute(
                    text(
                        "SELECT attempt_token FROM evidoc.index_runs "
                        "WHERE workspace_id=:w AND id=:r "
                        "AND status='running' FOR UPDATE"
                    ),
                    {"w": workspace, "r": run},
                ).scalar_one_or_none()
                if current_token != token:
                    raise IndexFailure(409)
                # One statement per batch, so the capacity check does not run for every passage.
                for batch in batched(chunks, BATCH, strict=False):
                    budget.check()
                    connection.execute(
                        text(
                            "INSERT INTO evidoc.chunks(id,workspace_id,document_id,version_id,"
                            "extraction_id,source_generation,span_id,index_id,ordinal,start_offset,"
                            "end_offset,body,sha256) SELECT p.id,:workspace_id,:document_id,"
                            ":version_id,:extraction_id,:source_generation,:span_id,:r,"
                            "p.ordinal,p.lo,p.hi,p.body,p.sha FROM unnest(CAST(:ids AS uuid[]),"
                            "CAST(:ordinals AS integer[]),CAST(:starts AS integer[]),"
                            "CAST(:ends AS integer[]),CAST(:bodies AS text[]),"
                            "CAST(:hashes AS text[])) AS p(id,ordinal,lo,hi,body,sha)"
                        ),
                        {
                            **{name: source[name] for name in IDENTITY},
                            "r": run,
                            "ids": [uuid5(run, str(chunk.ordinal)) for chunk in batch],
                            "ordinals": [chunk.ordinal for chunk in batch],
                            "starts": [chunk.start for chunk in batch],
                            "ends": [chunk.end for chunk in batch],
                            "bodies": [chunk.text for chunk in batch],
                            "hashes": [chunk.sha256 for chunk in batch],
                        },
                    )
                budget.check()
                connection.execute(
                    text(
                        "UPDATE evidoc.index_runs SET status='succeeded',attempt_token=NULL,"
                        "output_sha=:sha,chunk_count=:count,finished_at=statement_timestamp() "
                        "WHERE workspace_id=:w AND id=:r"
                    ),
                    {"w": workspace, "r": run, "sha": digest, "count": len(chunks)},
                )
                result = descriptor(connection, source)
            return result, True
        except BaseException as error:
            code = (
                error.code
                if isinstance(error, (IndexFailure, ExtractionFailure))
                else "processing_error"
            )
            if not isinstance(error, Exception):
                code = "cancelled"
            if isinstance(error, DBAPIError) and getattr(error.orig, "sqlstate", None) == "54000":
                code = "resource_limit"
            # Current revoked authority may deny this update. Offline recovery fails stale attempts.
            fail(engine, actor, workspace, run, token, code)
            if isinstance(error, ExtractionFailure):
                raise IndexFailure(error.status, error.code) from None
            raise
