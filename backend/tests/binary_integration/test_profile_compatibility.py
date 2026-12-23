"""Separate opt-in profile cases. Candidate records are synthetic, never parser writes."""

import hashlib
import json
import os
import re
import subprocess
import sys
from contextlib import closing
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from binary_samples import docx, pdf
from documents.support import headers, route, store, upload
from evidoc.extraction import service
from evidoc.extraction.canonical import CONFIG, ExtractionFailure
from evidoc.indexing.service import publish
from evidoc.parsing.contract import CANDIDATE_HASHES, LEGACY_HASHES, Format, parse
from extraction.test_pipeline import path
from httpx2 import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from tenant.conftest import TenantFixture

from binary_integration.test_binary import send

pytestmark = [pytest.mark.anyio, pytest.mark.integration]
OLD = "0010_semantic_visibility"
NEW = "0011_binary_profiles"


def revision(f: TenantFixture) -> str:
    with f.admin.connect() as c:
        assert c.scalar(text("SELECT current_database()")) == f.settings.db_name
        return str(c.execute(text("SELECT version_num FROM evidoc.alembic_version")).scalar_one())


def migrate(f: TenantFixture, target: str, *, refuse: bool = False) -> None:
    db = f.settings.db_name
    recorded = json.loads(Path(".cache/p1.2a/test-database.json").read_text())["database"]
    if db != recorded or not re.fullmatch("evidoc_test_[0-9a-f]{12}", db):
        raise RuntimeError("Require recorded disposable database")
    assert revision(f) == (NEW if target == OLD else OLD)
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "downgrade" if target == OLD else "upgrade", target],
        env={**os.environ, "EVIDOC_ENVIRONMENT": "test", "EVIDOC_DB_NAME": db},
        capture_output=True,
        timeout=60,
    )
    if refuse:
        assert result.returncode != 0 and b"ingestion_runs_legacy_only" in result.stderr
        assert revision(f) == NEW
    else:
        assert result.returncode == 0 and revision(f) == target


def snapshot(f: TenantFixture) -> list[tuple[object, ...]]:
    with f.admin.connect() as c:
        return [
            tuple(row)
            for row in c.execute(
                text(
                    "SELECT to_jsonb(r),s.canonical_text,s.format_locators,s.canonical_starts "
                    "FROM evidoc.ingestion_runs r LEFT JOIN evidoc.source_spans s ON s.run_id=r.id "
                    "ORDER BY r.id"
                )
            )
        ]


def seed(
    f: TenantFixture,
    doc: dict[str, str],
    fmt: Format,
    *,
    digest: str | None = None,
    state: str = "running",
    attempts: int = 1,
    raw: bytes = b"",
    stale: bool = False,
    version: str = "1.0.0",
) -> None:
    # Only the disposable fixture admin inserts synthetic history. No bypass in the app.
    params = dict(
        w=doc["workspace_id"],
        d=doc["id"],
        v=doc["version_id"],
        u=f.actors[0].user_id,
        r=uuid4(),
        sha=doc["sha256"],
        cfg=digest or CANDIDATE_HASHES[fmt],
        name="evidoc-" + fmt,
        token=uuid4(),
        n=attempts,
        stale=stale,
        ver=version,
    )
    with f.admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO evidoc.ingestion_runs (workspace_id,document_id,version_id,"
                "source_generation,id,initiated_by,last_attempt_by,attempt_token,input_sha,"
                "extractor_name,config_sha,attempt,started_at,extractor_version) VALUES "
                "(:w,:d,:v,1,:r,:u,:u,:token,:sha,:name,:cfg,:n,statement_timestamp()-"
                "CASE WHEN :stale THEN interval '2 minutes' ELSE interval '0' END,:ver)"
            ),
            params,
        )
        if state == "failed":
            c.execute(
                text(
                    "UPDATE evidoc.ingestion_runs SET status='failed',"
                    "error_code='interrupted',finished_at=now(),attempt_token=NULL WHERE id=:r"
                ),
                params,
            )
        elif state == "succeeded":
            # Generate known fixture values with the installed legacy parser.
            value = parse(fmt, raw, lambda: None)
            c.execute(
                text(
                    "INSERT INTO evidoc.source_spans (id,workspace_id,document_id,"
                    "version_id,run_id,source_generation,canonical_text,format_locators) "
                    "VALUES (:s,:w,:d,:v,:r,1,:body,CAST(:loc AS jsonb))"
                ),
                {**params, "s": uuid4(), "body": value.text, "loc": json.dumps(value.locations)},
            )
            c.execute(
                text(
                    "UPDATE evidoc.ingestion_runs SET status='succeeded',attempt_token=NULL,"
                    "finished_at=now(),output_sha=:out,char_count=:chars,line_count=:lines "
                    "WHERE id=:r"
                ),
                {
                    **params,
                    "out": value.sha256,
                    "chars": len(value.text),
                    "lines": len(value.locations),
                },
            )


def index(f: TenantFixture, doc: dict[str, str]) -> str:
    with closing(store(f)) as storage:
        publish(
            f.runtime,
            storage,
            f.actors[0],
            UUID(doc["workspace_id"]),
            UUID(doc["id"]),
            UUID(doc["version_id"]),
            uuid4(),
        )
    with f.admin.connect() as c:
        return str(
            c.execute(
                text("SELECT id FROM evidoc.chunks WHERE document_id=:d AND start_offset=0"),
                {"d": doc["id"]},
            ).scalar_one()
        )


async def test_populated_roundtrip(binary: TenantFixture, api: AsyncClient) -> None:
    migrate(binary, OLD)
    saved = []
    try:
        for response, config in [
            (await send(api, binary, "pdf", pdf("First", "Second")), LEGACY_HASHES["pdf"]),
            (await send(api, binary, "docx", docx()), LEGACY_HASHES["docx"]),
            (await upload(api, binary), CONFIG),
        ]:
            doc = response.json()
            url = path(binary, doc)
            intent = await headers(api)
            created = await api.post(url, headers=intent)
            assert created.status_code == 201 and created.json()["config_sha"] == config
            chunk = index(binary, doc)
            preview = await api.get(url + "/preview", headers={"X-Evidoc-Chunk": chunk})
            assert preview.status_code == 200
            saved.append((url, intent, created.json(), preview.json(), chunk))
        bad = path(binary, (await send(api, binary, "pdf", pdf("One", ""))).json())
        assert (await api.post(bad, headers=await headers(api))).status_code == 422
        failure = (await api.get(bad)).json()
        assert failure["status"] == "failed"
        before = snapshot(binary)
    finally:
        migrate(binary, NEW)
    assert snapshot(binary) == before
    for url, intent, status, body, chunk in saved:
        assert (await api.get(url)).json() == status
        repeat = await api.post(
            url, headers=await headers(api, key=UUID(intent["Idempotency-Key"]))
        )
        assert repeat.status_code == 200 and repeat.json() == status
        assert (await api.get(url + "/preview", headers={"X-Evidoc-Chunk": chunk})).json() == body
    assert (await api.get(bad)).json() == failure
    migrate(binary, OLD)
    try:
        assert snapshot(binary) == before
    finally:
        migrate(binary, NEW)


@pytest.mark.parametrize("fmt", ["pdf", "docx"])
async def test_candidate_replay_and_denial(
    binary: TenantFixture, api: AsyncClient, fmt: Format
) -> None:
    raw = pdf("One", "Two") if fmt == "pdf" else docx()
    doc = (await send(api, binary, fmt, raw, space=2)).json()
    seed(binary, doc, fmt, state="succeeded", raw=raw)
    url = path(binary, doc, 2)
    status = (await api.get(url)).json()
    assert status["config_sha"] == CANDIDATE_HASHES[fmt] and status["status"] == "succeeded"
    chunk = index(binary, doc)
    preview = (await api.get(url + "/preview", headers={"X-Evidoc-Chunk": chunk})).json()
    expected = parse(fmt, raw, lambda: None)
    assert preview["locations"] == [
        {
            **loc,
            "preview_start": loc["start"],
            "preview_end": loc["end"],
            "text": expected.text[int(loc["start"]) : int(loc["end"])],
        }
        for loc in expected.locations
    ]
    assert (await api.get(path(binary, doc, 1) + "/preview")).status_code == 404
    before = snapshot(binary)
    intent = await headers(api)
    for _ in range(2):
        repeat = await api.post(
            url, headers=await headers(api, key=UUID(intent["Idempotency-Key"]))
        )
        assert repeat.status_code == 200 and repeat.json() == status
    with binary.admin.connect() as c:
        fingerprint = c.scalar(
            text(
                "SELECT request_hash FROM evidoc.document_operations "
                "WHERE kind='extract' AND key=:k"
            ),
            {"k": intent["Idempotency-Key"]},
        )
        assert (
            fingerprint
            == hashlib.sha256(
                f"{doc['id']}:{doc['version_id']}:{CANDIDATE_HASHES[fmt]}".encode()
            ).hexdigest()
        )
    migrate(binary, OLD, refuse=True)
    assert snapshot(binary) == before
    if fmt == "pdf":
        assert (
            await api.delete(route(binary, 2) + "/" + doc["id"], headers=await headers(api))
        ).status_code == 202
    else:
        binary.sql(
            "UPDATE evidoc.memberships SET is_active=false,revoked_at=now() "
            "WHERE workspace_id=:w AND user_id=:u",
            {"w": binary.spaces[2], "u": binary.actors[0].user_id},
        )
    assert (await api.get(url)).status_code == 404
    assert (await api.get(url + "/preview", headers={"X-Evidoc-Chunk": chunk})).status_code == 404


@pytest.mark.parametrize("fmt", ["pdf", "docx"])
async def test_profile_allowlist(binary: TenantFixture, api: AsyncClient, fmt: Format) -> None:
    raw = pdf("One") if fmt == "pdf" else docx()
    doc = (await send(api, binary, fmt, raw)).json()
    other = "docx" if fmt == "pdf" else "pdf"
    for digest in ("0" * 64, CONFIG, LEGACY_HASHES[other], CANDIDATE_HASHES[other]):
        with pytest.raises(IntegrityError, match="ingestion_runs_profile_check"):
            seed(binary, doc, fmt, digest=digest)
    with pytest.raises(IntegrityError, match="ingestion_runs_extractor_version_check"):
        seed(binary, doc, fmt, version="2.0.0")
    seed(binary, doc, fmt, state="failed")
    status = (await api.get(path(binary, doc))).json()
    assert status["config_sha"] == CANDIDATE_HASHES[fmt]
    assert status["status"] == "failed" and status["error_code"] == "interrupted"


@pytest.mark.parametrize("attempts", [2, 3])
async def test_shared_attempt_limit(binary: TenantFixture, api: AsyncClient, attempts: int) -> None:
    doc = (await send(api, binary, "pdf", pdf("First", ""))).json()
    seed(binary, doc, "pdf", state="failed", attempts=attempts)
    url = path(binary, doc)
    first = (await api.get(url)).json()
    assert first["attempt"] == attempts
    before = snapshot(binary)
    retry = await api.post(url, headers=await headers(api))
    assert retry.status_code == (422 if attempts == 2 else 409)
    assert (await api.post(url, headers=await headers(api))).status_code == 409
    rows = snapshot(binary)
    assert all(item in rows for item in before)
    assert len(rows) == (2 if attempts == 2 else 1)
    if attempts == 2:
        current = (await api.get(url)).json()
        assert current["config_sha"] == LEGACY_HASHES["pdf"]
        assert current["attempt"] == 1 and current["status"] == "failed"


@pytest.mark.parametrize("stale", [True, False])
async def test_other_profile_claim(binary: TenantFixture, api: AsyncClient, stale: bool) -> None:
    doc = (await send(api, binary, "pdf", pdf("Claim"))).json()
    seed(binary, doc, "pdf", stale=stale)
    url = path(binary, doc)
    assert (await api.get(url)).json()["status"] == "running"
    response = await api.post(url, headers=await headers(api))
    if stale:
        assert response.status_code == 201
        assert response.json()["config_sha"] == LEGACY_HASHES["pdf"]
        with binary.admin.connect() as c:
            assert c.execute(
                text(
                    "SELECT status,error_code,attempt_token FROM evidoc.ingestion_runs "
                    "WHERE config_sha=:h"
                ),
                {"h": CANDIDATE_HASHES["pdf"]},
            ).one() == ("failed", "interrupted", None)
    else:
        assert response.status_code == 409 and len(snapshot(binary)) == 1


async def test_competing_profile_cannot_claim_during_parse(
    binary: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = (await send(api, binary, "pdf", pdf("Concurrent"))).json()

    def compete(*args: object) -> object:
        # Independent database transaction while the application holds a durable claim.
        with pytest.raises(IntegrityError, match="uq_extraction_live_version"):
            seed(binary, doc, "pdf")
        return parse(*args)  # type: ignore[arg-type]

    monkeypatch.setattr(service, "parse", compete)
    assert (await api.post(path(binary, doc), headers=await headers(api))).status_code == 201
    with pytest.raises(IntegrityError, match="uq_extraction_live_version"):
        seed(binary, doc, "pdf")
    assert len(snapshot(binary)) == 1


async def test_ambiguous_success_fails_closed() -> None:
    pending = service.Extraction(
        workspace_id=uuid4(),
        document_id=uuid4(),
        version_id=uuid4(),
        extractor_name="evidoc-pdf",
        config_sha=LEGACY_HASHES["pdf"],
        status="not_requested",
    )
    runs = [
        pending.model_copy(update={"status": "succeeded", "config_sha": h, "id": uuid4()})
        for h in (LEGACY_HASHES["pdf"], CANDIDATE_HASHES["pdf"])
    ]
    with pytest.raises(ExtractionFailure) as failure:
        service._resolve(runs, pending)
    assert failure.value.status == 409


async def test_runtime_drift_blocks_writes_but_not_replay(
    binary: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from evidoc.parsing import contract

    saved = path(binary, (await send(api, binary, "pdf", pdf("Before drift"))).json())
    fresh = path(binary, (await send(api, binary, "pdf", pdf("After drift"))).json())
    assert (await api.post(saved, headers=await headers(api))).status_code == 201
    before = snapshot(binary)
    monkeypatch.setattr(contract, "version", lambda package: "7.4.2")
    assert (await api.post(fresh, headers=await headers(api))).status_code == 503
    assert (await api.post(saved, headers=await headers(api))).status_code == 200
    assert snapshot(binary) == before


async def test_concurrent_requests_share_one_publication(
    binary: TenantFixture, api: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    import asyncio
    from threading import Event

    url = path(binary, (await send(api, binary, "pdf", pdf("Overlap"))).json())
    entered, release = Event(), Event()

    def pause(*args: object) -> object:
        entered.set()
        assert release.wait(5)
        return parse(*args)  # type: ignore[arg-type]

    monkeypatch.setattr(service, "parse", pause)
    intent = await headers(api)
    first = asyncio.create_task(api.post(url, headers=intent))
    try:
        assert await asyncio.to_thread(entered.wait, 5)
        second = await api.post(url, headers=intent)
    finally:
        release.set()
        result = await first
    assert result.status_code == 201 and second.status_code in (409, 429)
    assert len(snapshot(binary)) == 1
    assert (await api.post(url, headers=intent)).json() == result.json()


@pytest.mark.parametrize(
    ("foreign", "attempt", "other"),
    [(False, 3, 0), (True, 3, 0), (False, 1, 2), (True, 2, 1)],
)
async def test_exhausted_stale_claim_commits_before_conflict(
    binary: TenantFixture,
    api: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    foreign: bool,
    attempt: int,
    other: int,
) -> None:
    doc = (await send(api, binary, "pdf", pdf("Interrupted"))).json()
    url = path(binary, doc)
    active, candidate = LEGACY_HASHES["pdf"], CANDIDATE_HASHES["pdf"]
    if other:
        seed(
            binary,
            doc,
            "pdf",
            digest=active if foreign else candidate,
            state="failed",
            attempts=other,
        )
    seed(binary, doc, "pdf", digest=candidate if foreign else active, attempts=attempt, stale=True)
    with binary.admin.begin() as c:
        claim = c.execute(
            text("SELECT id,attempt_token FROM evidoc.ingestion_runs WHERE status='running'")
        ).one()
    before = snapshot(binary)

    def unexpected_parse(*args: object) -> None:
        pytest.fail("An exhausted claim must not invoke the parser")

    monkeypatch.setattr(service, "parse", unexpected_parse)
    intent = await headers(api)
    assert (await api.post(url, headers=intent)).status_code == 409
    # Observe the commit independently and apply the late publisher's eligibility predicate.
    with binary.admin.begin() as c:
        params = {"r": claim.id, "w": binary.spaces[0], "token": claim.attempt_token}
        assert c.execute(
            text(
                "SELECT status,error_code,attempt,attempt_token IS NULL,finished_at IS NOT NULL "
                "FROM evidoc.ingestion_runs WHERE id=:r"
            ),
            params,
        ).one() == ("failed", "interrupted", attempt, True, True)
        assert (
            c.execute(
                text(
                    "SELECT id FROM evidoc.ingestion_runs WHERE id=:r AND workspace_id=:w "
                    "AND status='running' AND attempt_token=:token FOR UPDATE"
                ),
                params,
            ).first()
            is None
        )
        assert c.scalar(text("SELECT sum(attempt) FROM evidoc.ingestion_runs")) == 3
        assert c.scalar(text("SELECT count(*) FROM evidoc.source_spans")) == 0
        assert (
            c.scalar(text("SELECT count(*) FROM evidoc.document_operations WHERE kind='extract'"))
            == 0
        )
    after = snapshot(binary)
    assert len(after) == len(before)
    assert sum(row in after for row in before) == len(before) - 1
    assert (await api.post(url, headers=intent)).status_code == 409
    assert snapshot(binary) == after
    assert (await api.get(url + "/preview")).status_code == 404


@pytest.mark.parametrize(("stale", "writer", "expected"), [(False, True, 409), (True, False, 403)])
async def test_exhaustion_does_not_override_live_claim_or_authority(
    binary: TenantFixture, api: AsyncClient, stale: bool, writer: bool, expected: int
) -> None:
    doc = (await send(api, binary, "pdf", pdf("Protected"), space=2)).json()
    seed(binary, doc, "pdf", digest=LEGACY_HASHES["pdf"], attempts=3, stale=stale)
    if not writer:
        binary.sql(
            "UPDATE evidoc.memberships SET role='member' WHERE workspace_id=:w AND user_id=:u",
            {"w": binary.spaces[2], "u": binary.actors[0].user_id},
        )
    before = snapshot(binary)
    assert (
        await api.post(path(binary, doc, 2), headers=await headers(api))
    ).status_code == expected
    assert snapshot(binary) == before


async def test_last_available_retry_then_replay(binary: TenantFixture, api: AsyncClient) -> None:
    doc = (await send(api, binary, "pdf", pdf("Final attempt"))).json()
    seed(binary, doc, "pdf", digest=LEGACY_HASHES["pdf"], attempts=2, stale=True)
    url = path(binary, doc)
    intent = await headers(api)
    result = await api.post(url, headers=intent)
    assert result.status_code == 201 and result.json()["attempt"] == 3
    assert result.json()["status"] == "succeeded"
    before = snapshot(binary)
    replay = await api.post(url, headers=intent)
    assert replay.status_code == 200 and replay.json() == result.json()
    assert snapshot(binary) == before
