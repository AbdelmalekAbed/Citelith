"""Explicit bounded operations: durable claim, verified input, atomic scoped publication."""

import hashlib
import json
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
from evidoc.indexing.citations import verified_chunk
from evidoc.parsing.contract import (
    PROFILE_HASHES,
    PROFILE_VERSION,
    READ_HASHES,
    StructuredText,
    format_for,
    parse,
    writer_compatible,
)
from evidoc.parsing.limits import ParseFailure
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
    location_count: int | None = None
    attempt: int = 0
    error_code: str | None = None
    finished_at: datetime | None = None


def source(c: Connection, wid: UUID, did: UUID, vid: UUID) -> tuple[int, str, str]:
    row = c.execute(
        text(
            "SELECT d.generation,v.sha256,v.content_type FROM evidoc.documents d "
            "JOIN evidoc.document_versions v "
            "ON v.workspace_id=d.workspace_id AND v.document_id=d.id AND v.id=d.current_version_id "
            "WHERE d.workspace_id=:w AND d.id=:d AND v.id=:v AND d.status='active' "
            "AND v.status='stored'"
        ),
        {"w": wid, "d": did, "v": vid},
    ).first()
    if row is None:
        raise ExtractionFailure(404)
    return int(row[0]), str(row[1]), str(row[2])


def _resolve(runs: list[Extraction], pending: Extraction) -> Extraction:
    live = [r for r in runs if r.status in ("succeeded", "running")]
    if len(live) > 1:
        raise ExtractionFailure(409)
    if live:
        return live[0]
    # When both profiles failed, show the active writer's own failure.
    if len(runs) == 1:
        return runs[0]
    return next((r for r in runs if r.config_sha == pending.config_sha), pending)


def _history(
    c: Connection, wid: UUID, did: UUID, vid: UUID, parent: tuple[int, str, str]
) -> tuple[Extraction, list[Extraction]]:
    generation, sha, mime = parent
    fmt = format_for(mime)
    name = f"evidoc-{fmt}" if fmt else NAME
    version = PROFILE_VERSION if fmt else VERSION
    supported = READ_HASHES[fmt] if fmt else frozenset((CONFIG,))
    pending = Extraction(
        workspace_id=wid,
        document_id=did,
        version_id=vid,
        status="not_requested",
        generation=generation,
        extractor_name=name,
        extractor_version=version,
        config_sha=PROFILE_HASHES[fmt] if fmt else CONFIG,
    )
    rows = c.execute(
        text(
            "SELECT id,workspace_id,document_id,version_id,status,extractor_name,"
            "extractor_version,"
            "config_sha,input_sha,output_sha,char_count,"
            "CASE WHEN extractor_name='evidoc-text' THEN line_count END AS line_count,"
            "CASE WHEN extractor_name<>'evidoc-text' THEN line_count END AS location_count,"
            "attempt,source_generation AS generation,"
            "error_code,finished_at "
            "FROM evidoc.ingestion_runs WHERE workspace_id=:w AND document_id=:d "
            "AND version_id=:v AND source_generation=:generation"
        ),
        {"w": wid, "d": did, "v": vid, "generation": generation},
    ).mappings()
    runs = []
    for row in rows:
        if (
            row["extractor_name"] != name
            or row["extractor_version"] != version
            or row["config_sha"] not in supported
            or row["input_sha"] != sha
        ):
            raise ExtractionFailure(409)
        runs.append(Extraction.model_validate(dict(row)))
    return _resolve(runs, pending), runs


def run_result(c: Connection, wid: UUID, did: UUID, vid: UUID) -> Extraction:
    return _history(c, wid, did, vid, source(c, wid, did, vid))[0]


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
            c.execute(
                text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:d AS text),42))"),
                {"d": did},
            )
            generation, sha, mime = source(c, wid, did, vid)
            current, runs = _history(c, wid, did, vid, (generation, sha, mime))
            replay = current.status == "succeeded"
            fmt = format_for(mime)
            active = PROFILE_HASHES[fmt] if fmt else CONFIG
            config = current.config_sha if replay else active
            fingerprint = hashlib.sha256(f"{did}:{vid}:{config}".encode()).hexdigest()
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
            rid = next((r.id for r in runs if r.config_sha == config), None)
            exhausted = not replay and sum(r.attempt for r in runs) >= 3
            if current.status == "running":
                stale_token = c.execute(
                    text(
                        "SELECT attempt_token FROM evidoc.ingestion_runs "
                        "WHERE id=:r AND workspace_id=:w AND status='running' "
                        "AND attempt=:attempt AND source_generation=:generation "
                        "AND started_at<statement_timestamp()-interval '60 seconds' FOR UPDATE"
                    ),
                    {
                        "r": current.id,
                        "w": wid,
                        "attempt": current.attempt,
                        "generation": generation,
                    },
                ).scalar_one_or_none()
                if stale_token is None:
                    raise ExtractionFailure(409)
                if exhausted or current.config_sha != active:
                    c.execute(
                        text(
                            "UPDATE evidoc.ingestion_runs SET status='failed',attempt_token=NULL,"
                            "finished_at=statement_timestamp(),error_code='interrupted' "
                            "WHERE id=:r AND workspace_id=:w AND status='running' "
                            "AND attempt_token=:token"
                        ),
                        {"r": current.id, "w": wid, "token": stale_token},
                    )
            if not replay and not exhausted:
                if fmt and not writer_compatible():
                    raise ExtractionFailure(503, "parser_unavailable")
                if rid is None:
                    rid = uuid4()
                    c.execute(
                        text(
                            "INSERT INTO evidoc.ingestion_runs(id,workspace_id,document_id,"
                            "version_id,source_generation,initiated_by,last_attempt_by,"
                            "attempt_token,"
                            "input_sha,extractor_name,config_sha) "
                            "VALUES (:r,:w,:d,:v,:g,:u,:u,:token,:sha,:name,:config)"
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
                            "name": f"evidoc-{fmt}" if fmt else NAME,
                            "config": config,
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
            if not previous and not exhausted:
                c.execute(
                    text(
                        "INSERT INTO evidoc.document_operations(workspace_id,actor_id,"
                        "kind,key,request_hash,document_id) VALUES (:w,:u,'extract',:k,:hash,:d)"
                    ),
                    {"w": wid, "u": actor.user_id, "k": key, "hash": fingerprint, "d": did},
                )
        # Let tenant_transaction revalidate authority and commit any interruption first.
        if exhausted:
            raise ExtractionFailure(409)
        try:
            raw = verified_bytes(engine, storage, actor, wid, did, vid, budget)
            result = None
            if not replay:
                try:
                    result = parse(fmt, raw, budget.check) if fmt else extract_text(raw, budget)
                except ParseFailure as failure:
                    status_code = 503 if failure.code.startswith("parser_") else 422
                    raise ExtractionFailure(status_code, failure.code) from None
            if result is not None and not result.text.strip():
                raise ExtractionFailure(422, "empty_text")
            budget.check()
            with tenant_transaction(engine, actor, wid) as c:
                c.execute(
                    text("SELECT pg_advisory_xact_lock(hashtextextended(CAST(:d AS text),42))"),
                    {"d": did},
                )
                require_writer(c, wid)
                if source(c, wid, did, vid) != (generation, sha, mime):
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
                    structured = result if isinstance(result, StructuredText) else None
                    c.execute(
                        text(
                            "INSERT INTO evidoc.source_spans(id,workspace_id,document_id,"
                            "version_id,run_id,source_generation,canonical_text,canonical_starts,"
                            "byte_starts,byte_ends,format_locators) "
                            "VALUES (:id,:w,:d,:v,:r,:g,:text,:starts,:bs,:be,CAST(:loc AS jsonb))"
                        ),
                        {
                            "id": uuid4(),
                            "w": wid,
                            "d": did,
                            "v": vid,
                            "r": rid,
                            "g": generation,
                            "text": result.text,
                            "starts": None if isinstance(result, StructuredText) else result.starts,
                            "bs": None
                            if isinstance(result, StructuredText)
                            else result.byte_starts,
                            "be": None if isinstance(result, StructuredText) else result.byte_ends,
                            "loc": json.dumps(structured.locations) if structured else None,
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
                            "lines": len(
                                result.locations
                                if isinstance(result, StructuredText)
                                else result.starts
                            ),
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
    citation: UUID | None = None,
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
                    "SELECT id,canonical_starts,byte_starts,byte_ends,format_locators "
                    "FROM evidoc.source_spans "
                    "WHERE workspace_id=:w AND run_id=:r"
                ),
                {"w": wid, "r": run.id},
            )
            .mappings()
            .first()
        )
        if row is None or offset > run.char_count:
            raise ExtractionFailure(422)
        if citation is not None and (
            run.id is None
            or verified_chunk(c, wid, did, vid, run.id, row["id"], citation, offset) is None
        ):
            raise ExtractionFailure(404)
        if row["format_locators"] is not None:
            return structured_preview(c, run, row["id"], row["format_locators"], offset, limit)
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
            "extractor_name": run.extractor_name,
            "extractor_version": run.extractor_version,
            "offset_unit": "unicode_code_points",
            "start": offset,
            "end": end,
            "next_offset": end if end < run.char_count else None,
            "lines": lines,
        }


def structured_preview(
    connection: Connection,
    run: Extraction,
    span_id: UUID,
    locations: list[dict[str, int | str]],
    offset: int,
    limit: int,
) -> dict[str, object]:
    assert run.char_count is not None
    index = bisect_right([int(item["end"]) for item in locations], offset)
    selected = locations[index : index + 20]
    end = min(offset + limit, run.char_count)
    if selected:
        end = min(end, int(selected[-1]["end"]))
    snippet = connection.execute(
        text(
            "SELECT substring(canonical_text FROM :start FOR :count) FROM evidoc.source_spans "
            "WHERE workspace_id=:w AND id=:id"
        ),
        {"w": run.workspace_id, "id": span_id, "start": offset + 1, "count": end - offset},
    ).scalar_one()
    fragments = []
    for item in selected:
        left, right = max(offset, int(item["start"])), min(end, int(item["end"]))
        if left >= end:
            break
        fragments.append(
            {
                **item,
                "preview_start": left,
                "preview_end": right,
                "text": snippet[left - offset : right - offset],
            }
        )
    return {
        "workspace_id": str(run.workspace_id),
        "document_id": str(run.document_id),
        "version_id": str(run.version_id),
        "run_id": str(run.id),
        "span_id": str(span_id),
        "extractor_name": run.extractor_name,
        "extractor_version": run.extractor_version,
        "offset_unit": "unicode_code_points",
        "start": offset,
        "end": end,
        "next_offset": end if end < run.char_count else None,
        "locations": fragments,
        "coverage": "supported_profile_only",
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
