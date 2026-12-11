"""Explicit bounded operations: durable claim, verified input, atomic scoped publication."""

import hashlib
from bisect import bisect_right
from collections.abc import Callable
from contextlib import suppress
from datetime import datetime
from time import monotonic
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict
from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import DBAPIError

from evidoc.auth.context import Actor
from evidoc.documents.errors import DocumentFailure
from evidoc.documents.service import open_original, require_writer
from evidoc.extraction.canonical import (
    CONFIG,
    MAX_BYTES,
    NAME,
    VERSION,
    ExtractionFailure,
    WorkBudget,
    extract_text,
)
from evidoc.storage.local import CHUNK, PrivateStorage
from evidoc.workspaces.context import tenant_transaction


class Extraction(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: UUID | None = None
    workspace_id: UUID
    document_id: UUID
    version_id: UUID
    status: Literal["not_requested", "running", "succeeded", "failed"]
    generation: int = 1
    extractor_name: str = NAME
    extractor_version: str = VERSION
    config_sha: str = CONFIG
    input_sha: str | None = None
    output_sha: str | None = None
    char_count: int | None = None
    line_count: int | None = None
    attempt: int = 0
    error_code: str | None = None
    finished_at: datetime | None = None


def source(c: Connection, wid: UUID, did: UUID, vid: UUID) -> tuple[int, str]:
    row = c.execute(
        text(
            "SELECT d.generation,v.sha256 FROM evidoc.documents d JOIN evidoc.document_versions v "
            "ON v.workspace_id=d.workspace_id AND v.document_id=d.id AND v.id=d.current_version_id "
            "WHERE d.workspace_id=:w AND d.id=:d AND v.id=:v AND d.status='active' "
            "AND v.status='stored'"
        ),
        {"w": wid, "d": did, "v": vid},
    ).first()
    if row is None:
        raise ExtractionFailure(404)
    return int(row[0]), str(row[1])


def run_result(c: Connection, wid: UUID, did: UUID, vid: UUID) -> Extraction:
    source(c, wid, did, vid)
    row = (
        c.execute(
            text(
                "SELECT id,workspace_id,document_id,version_id,status,extractor_name,"
                "extractor_version,"
                "config_sha,input_sha,output_sha,char_count,line_count,attempt,"
                "error_code,finished_at "
                "FROM evidoc.ingestion_runs WHERE workspace_id=:w AND document_id=:d "
                "AND version_id=:v "
                "AND config_sha=:config"
            ),
            {"w": wid, "d": did, "v": vid, "config": CONFIG},
        )
        .mappings()
        .first()
    )
    return (
        Extraction.model_validate(dict(row))
        if row
        else Extraction(workspace_id=wid, document_id=did, version_id=vid, status="not_requested")
    )


def status(engine: Engine, actor: Actor, wid: UUID, did: UUID, vid: UUID) -> Extraction:
    with tenant_transaction(engine, actor, wid) as c:
        return run_result(c, wid, did, vid)


def verified_bytes(
    engine: Engine,
    storage: PrivateStorage,
    actor: Actor,
    wid: UUID,
    did: UUID,
    vid: UUID,
    budget: WorkBudget,
) -> bytes:
    try:
        doc, handle = open_original(engine, storage, actor, wid, did, vid)
        try:
            chunks = []
            total = 0
            while True:
                budget.check()
                chunk = handle.read(CHUNK)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_BYTES:
                    raise ExtractionFailure(503, "invalid_source")
                chunks.append(chunk)
            raw = b"".join(chunks)
            if len(raw) != doc.byte_size or hashlib.sha256(raw).hexdigest() != doc.sha256:
                raise ExtractionFailure(503, "invalid_source")
            return raw  # This exact checked buffer, not a third file read, is decoded.
        finally:
            handle.close()
    except DocumentFailure as error:
        raise ExtractionFailure(error.status, "invalid_source") from None
    except OSError:
        raise ExtractionFailure(503, "invalid_source") from None


def fail_run(engine: Engine, actor: Actor, wid: UUID, rid: UUID, token: UUID, code: str) -> None:
    # Lost authority can prevent this update. Stale offline recovery never publishes it.
    with suppress(Exception), tenant_transaction(engine, actor, wid) as c:
        c.execute(
            text(
                "UPDATE evidoc.ingestion_runs SET status='failed',attempt_token=NULL,"
                "error_code=:code,finished_at=statement_timestamp() WHERE workspace_id=:w "
                "AND id=:r AND status='running' AND attempt_token=:token"
            ),
            {"w": wid, "r": rid, "token": token, "code": code},
        )


def _extract(
    engine: Engine,
    storage: PrivateStorage,
    actor: Actor,
    wid: UUID,
    did: UUID,
    vid: UUID,
    key: UUID,
    cancelled: Callable[[], None] = lambda: None,
) -> tuple[Extraction, bool]:
    budget = WorkBudget(monotonic() + 10, cancelled)
    rid: UUID | None = None
    token = uuid4()
    with storage.locked():
        with tenant_transaction(engine, actor, wid) as c:
            require_writer(c, wid)
            generation, sha = source(c, wid, did, vid)
            fingerprint = hashlib.sha256(f"{did}:{vid}:{CONFIG}".encode()).hexdigest()
            previous = c.execute(
                text(
                    "SELECT request_hash FROM evidoc.document_operations "
                    "WHERE workspace_id=:w AND actor_id=:u AND kind='extract' "
                    "AND key=:k"
                ),
                {"w": wid, "u": actor.user_id, "k": key},
            ).first()
            if previous and previous[0] != fingerprint:
                raise ExtractionFailure(409)
            current = run_result(c, wid, did, vid)
            rid = current.id
            replay = current.status == "succeeded"
            if current.status == "running":
                stale = c.execute(
                    text(
                        "SELECT started_at<statement_timestamp()-interval '60 seconds' "
                        "FROM evidoc.ingestion_runs WHERE id=:r"
                    ),
                    {"r": rid},
                ).scalar_one()
                if not stale:
                    raise ExtractionFailure(409)
            if not replay:
                if current.attempt >= 3:
                    raise ExtractionFailure(409)
                if rid is None:
                    rid = uuid4()
                    c.execute(
                        text(
                            "INSERT INTO evidoc.ingestion_runs(id,workspace_id,document_id,"
                            "version_id,source_generation,initiated_by,last_attempt_by,"
                            "attempt_token,"
                            "input_sha) VALUES (:r,:w,:d,:v,:g,:u,:u,:token,:sha)"
                        ),
                        {
                            "r": rid,
                            "w": wid,
                            "d": did,
                            "v": vid,
                            "g": generation,
                            "u": actor.user_id,
                            "token": token,
                            "sha": sha,
                        },
                    )
                else:
                    c.execute(
                        text(
                            "UPDATE evidoc.ingestion_runs SET status='running',"
                            "attempt=attempt+1,attempt_token=:token,last_attempt_by=:u,"
                            "started_at=statement_timestamp(),finished_at=NULL,error_code=NULL "
                            "WHERE id=:r AND workspace_id=:w"
                        ),
                        {"token": token, "u": actor.user_id, "r": rid, "w": wid},
                    )
            if not previous:
                c.execute(
                    text(
                        "INSERT INTO evidoc.document_operations(workspace_id,actor_id,"
                        "kind,key,request_hash,document_id) VALUES (:w,:u,'extract',:k,:hash,:d)"
                    ),
                    {"w": wid, "u": actor.user_id, "k": key, "hash": fingerprint, "d": did},
                )
        try:
            raw = verified_bytes(engine, storage, actor, wid, did, vid, budget)
            result = None if replay else extract_text(raw, budget)
            if result is not None and not result.text.strip():
                raise ExtractionFailure(422, "empty_text")
            budget.check()
            with tenant_transaction(engine, actor, wid) as c:
                c.execute(
                    text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:d AS text),42))"),
                    {"d": did},
                )
                require_writer(c, wid)
                if source(c, wid, did, vid) != (generation, sha):
                    raise ExtractionFailure(409)
                if result is not None:
                    eligible = c.execute(
                        text(
                            "SELECT id FROM evidoc.ingestion_runs WHERE id=:r "
                            "AND workspace_id=:w AND status='running' AND attempt_token=:token "
                            "FOR UPDATE"
                        ),
                        {"r": rid, "w": wid, "token": token},
                    ).first()
                    if eligible is None:
                        raise ExtractionFailure(409)
                    budget.check()
                    c.execute(
                        text(
                            "INSERT INTO evidoc.source_spans(id,workspace_id,document_id,"
                            "version_id,run_id,source_generation,canonical_text,canonical_starts,"
                            "byte_starts,byte_ends) VALUES (:id,:w,:d,:v,:r,:g,:text,:starts,:bs,"
                            ":be)"
                        ),
                        {
                            "id": uuid4(),
                            "w": wid,
                            "d": did,
                            "v": vid,
                            "r": rid,
                            "g": generation,
                            "text": result.text,
                            "starts": result.starts,
                            "bs": result.byte_starts,
                            "be": result.byte_ends,
                        },
                    )
                    budget.check()
                    c.execute(
                        text(
                            "UPDATE evidoc.ingestion_runs SET status='succeeded',"
                            "attempt_token=NULL,output_sha=:sha,char_count=:chars,"
                            "line_count=:lines,"
                            "finished_at=statement_timestamp() WHERE id=:r AND workspace_id=:w"
                        ),
                        {
                            "sha": result.sha256,
                            "chars": len(result.text),
                            "lines": len(result.starts),
                            "r": rid,
                            "w": wid,
                        },
                    )
                returned = run_result(c, wid, did, vid)
            return returned, not replay
        except BaseException as error:
            code = error.code if isinstance(error, ExtractionFailure) else "processing_error"
            if isinstance(error, DBAPIError) and getattr(error.orig, "sqlstate", None) == "54000":
                code = "resource_limit"
            if not isinstance(error, Exception):
                code = "cancelled"
            if rid and not replay:
                fail_run(engine, actor, wid, rid, token, code)
            if code == "invalid_source":
                with suppress(Exception), tenant_transaction(engine, actor, wid) as c:
                    c.execute(
                        text("SELECT evidoc.extraction_source_fault(:w,:d,:v)"),
                        {"w": wid, "d": did, "v": vid},
                    )
            if isinstance(error, DBAPIError) and getattr(error.orig, "sqlstate", None) == "54000":
                raise ExtractionFailure(429, "resource_limit") from None
            raise


def preview(
    engine: Engine,
    storage: PrivateStorage,
    actor: Actor,
    wid: UUID,
    did: UUID,
    vid: UUID,
    offset: int,
    limit: int,
) -> dict[str, object]:
    # Readers never acquire a write identity. A failed check denies this response;
    # writer extraction/maintenance commits source-health invalidation for SQL policies.
    verified_bytes(engine, storage, actor, wid, did, vid, WorkBudget(monotonic() + 10))
    with tenant_transaction(engine, actor, wid) as c:
        c.execute(
            text("SELECT pg_advisory_xact_lock_shared(hashtextextended(CAST(:d AS text),42))"),
            {"d": did},
        )
        run = run_result(c, wid, did, vid)
        if run.status != "succeeded" or run.char_count is None:
            raise ExtractionFailure(404)
        row = (
            c.execute(
                text(
                    "SELECT id,canonical_starts,byte_starts,byte_ends FROM evidoc.source_spans "
                    "WHERE workspace_id=:w AND run_id=:r"
                ),
                {"w": wid, "r": run.id},
            )
            .mappings()
            .first()
        )
        if row is None or offset > run.char_count:
            raise ExtractionFailure(422)
        starts, bs, be = row["canonical_starts"], row["byte_starts"], row["byte_ends"]
        index = max(0, bisect_right(starts, offset) - 1)
        end = min(
            run.char_count,
            offset + limit,
            starts[index + 20] if index + 20 < len(starts) else run.char_count,
        )
        snippet = c.execute(
            text(
                "SELECT substring(canonical_text FROM :start FOR :n) "
                "FROM evidoc.source_spans WHERE workspace_id=:w AND run_id=:r"
            ),
            {"start": offset + 1, "n": end - offset, "w": wid, "r": run.id},
        ).scalar_one()
        if snippet is None:
            raise ExtractionFailure(404)
        lines = []
        for i in range(index, min(index + 20, len(starts))):
            line_end = starts[i + 1] if i + 1 < len(starts) else run.char_count
            left, right = max(offset, starts[i]), min(end, line_end)
            if left > right or (left == right and i != len(starts) - 1):
                continue
            if starts[i] > end:
                break
            lines.append(
                {
                    "number": i + 1,
                    "canonical_line_start": starts[i],
                    "canonical_line_end": line_end,
                    "original_line_byte_start": bs[i],
                    "original_line_byte_end": be[i],
                    "preview_start": left,
                    "preview_end": right,
                    "text": snippet[left - offset : right - offset],
                }
            )
        return {
            "workspace_id": str(wid),
            "document_id": str(did),
            "version_id": str(vid),
            "run_id": str(run.id),
            "span_id": str(row["id"]),
            "extractor_name": NAME,
            "extractor_version": VERSION,
            "offset_unit": "unicode_code_points",
            "start": offset,
            "end": end,
            "next_offset": end if end < run.char_count else None,
            "lines": lines,
        }


def extract(
    engine: Engine,
    storage: PrivateStorage,
    actor: Actor,
    wid: UUID,
    did: UUID,
    vid: UUID,
    key: UUID,
    cancelled: Callable[[], None] = lambda: None,
) -> tuple[Extraction, bool]:
    try:
        return _extract(engine, storage, actor, wid, did, vid, key, cancelled)
    except DBAPIError as error:
        if getattr(error.orig, "sqlstate", None) == "54000":
            raise ExtractionFailure(429, "resource_limit") from None
        raise
