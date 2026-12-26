import hashlib
from contextlib import closing
from uuid import UUID, uuid4

import pytest
from binary_samples import docx, pdf
from documents.support import headers, route, store
from evidoc.indexing import service
from evidoc.indexing.profile import CONFIG, VERSION
from evidoc.parsing.contract import DOCX, PDF
from evidoc.workspaces.context import tenant_transaction
from httpx2 import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from tenant.conftest import TenantFixture

from .support import extracted, find, path

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.index_integration]
PROFILE = {"profile": VERSION, "config": CONFIG}


@pytest.mark.parametrize("fmt", ["txt", "md", "pdf", "docx"])
async def test_real_format_locations_bind_every_overlapping_original_source(
    indexing: TenantFixture, api: AsyncClient, fmt: str
) -> None:
    if fmt in ("txt", "md"):
        raw = b"\xef\xbb\xbfHarbor pump\r\nSecond inspection\rFinal policy\n"
    elif fmt == "pdf":
        raw = pdf("Harbor pump", "Second inspection")
    else:
        raw = docx()
    mime = {"txt": "text/plain", "md": "text/markdown", "pdf": PDF, "docx": DOCX}[fmt]
    sent = await api.post(
        route(indexing), content=raw, headers=await headers(api, name="format." + fmt, mime=mime)
    )
    assert sent.status_code == 201, sent.text
    doc = sent.json()
    assert (
        await api.post(
            path(indexing, doc).removesuffix("/index") + "/extraction", headers=await headers(api)
        )
    ).status_code == 201
    assert (await api.post(path(indexing, doc), headers=await headers(api))).status_code == 201
    hits = (await find(api, indexing, "Repère" if fmt == "docx" else "pump")).json()["items"]
    assert len(hits) == 1
    locations = hits[0]["locations"]
    assert len(locations) == (4 if fmt == "docx" else 2 if fmt == "pdf" else 3)
    if fmt in ("txt", "md"):
        assert locations[0]["original_line_byte_start"] == 3
        assert locations[0]["original_line_byte_end"] == 16
        assert [loc["kind"] for loc in locations] == ["line"] * 3
    else:
        assert all("original_line_byte_start" not in loc for loc in locations)
        if fmt == "pdf":
            assert [loc["page"] for loc in locations] == [1, 2]
        else:
            assert [loc["kind"] for loc in locations] == ["heading", "cell", "cell", "paragraph"]


@pytest.mark.parametrize("fault", ["body", "sha", "ordinal", "count", "digest"])
async def test_database_rejects_incomplete_or_forged_chunk_publication(
    indexing: TenantFixture, api: AsyncClient, fault: str
) -> None:
    doc = await extracted(api, indexing)
    with (
        pytest.raises(DBAPIError) as failure,
        tenant_transaction(indexing.runtime, indexing.actors[0], indexing.spaces[0]) as c,
    ):
        source = service.eligible(
            c, indexing.spaces[0], UUID(str(doc["id"])), UUID(str(doc["version_id"]))
        )
        run = uuid4()
        c.execute(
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
                **PROFILE,
                "r": run,
                "u": indexing.actors[0].user_id,
                "token": uuid4(),
            },
        )
        body = "wrong text" if fault == "body" else source["canonical_text"]
        digest = hashlib.sha256(body.encode()).hexdigest()
        c.execute(
            text(
                "INSERT INTO evidoc.chunks(id,workspace_id,document_id,version_id,"
                "extraction_id,source_generation,span_id,index_id,ordinal,start_offset,"
                "end_offset,body,sha256) VALUES(:id,:workspace_id,:document_id,:version_id,"
                ":extraction_id,:source_generation,:span_id,:r,:ord,0,:end,:body,:sha)"
            ),
            {
                **source,
                "id": uuid4(),
                "r": run,
                "ord": 2 if fault == "ordinal" else 1,
                "end": len(body),
                "body": body,
                "sha": "0" * 64 if fault == "sha" else digest,
            },
        )
        c.execute(
            text(
                "UPDATE evidoc.index_runs SET status='succeeded',attempt_token=NULL,"
                "chunk_count=:n,output_sha=:sha WHERE id=:r"
            ),
            {
                "r": run,
                "n": 2 if fault == "count" else 1,
                "sha": "0" * 64
                if fault == "digest"
                else hashlib.sha256(digest.encode()).hexdigest(),
            },
        )
    assert getattr(failure.value.orig, "sqlstate", None) == "23514"
    assert (await find(api, indexing, "pump")).json()["items"] == []


async def test_composite_chunk_parent_rejects_foreign_version(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    local = await extracted(api, indexing)
    foreign = await extracted(api, indexing, b"Other original.\n", space=2)
    with (
        pytest.raises(DBAPIError) as failed,
        tenant_transaction(indexing.runtime, indexing.actors[0], indexing.spaces[0]) as c,
    ):
        source = service.eligible(
            c, indexing.spaces[0], UUID(str(local["id"])), UUID(str(local["version_id"]))
        )
        source = dict(source)
        source["version_id"] = foreign["version_id"]
        c.execute(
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
                **PROFILE,
                "r": uuid4(),
                "u": indexing.actors[0].user_id,
                "token": uuid4(),
            },
        )
    assert getattr(failed.value.orig, "sqlstate", None) in {"42501", "23503"}


async def test_near_maximum_canonical_input_is_bounded_and_immutable(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    raw = ("Pump inspection policy. " + "x" * 850 + "\n") * 1100
    assert 900000 < len(raw) < 1048576
    doc = await extracted(api, indexing, raw.encode())
    with closing(store(indexing)) as storage:
        result, _ = service.publish(
            indexing.runtime,
            storage,
            indexing.actors[0],
            indexing.spaces[0],
            UUID(str(doc["id"])),
            UUID(str(doc["version_id"])),
            uuid4(),
        )
    assert 1000 < result["chunk_count"] <= 2100
    with tenant_transaction(indexing.runtime, indexing.actors[0], indexing.spaces[0]) as c:
        maximum = c.execute(
            text("SELECT max(length(body)),max(end_offset),sum(payload_bytes) FROM evidoc.chunks")
        ).one()
        assert maximum[0] <= 1000 and maximum[1] == len(raw.rstrip())
        assert maximum[2] < 67108864


async def test_multilingual_profile_behavior_is_explicit_and_no_language_inferred(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    doc = await extracted(api, indexing, "Les reçus de taxi doivent mentionner la date.\n".encode())
    assert (await api.post(path(indexing, doc), headers=await headers(api))).status_code == 201
    assert len((await find(api, indexing, "reçus taxi")).json()["items"]) == 1
    assert (await find(api, indexing, "receipt voyage")).json()["items"] == []
    with indexing.runtime.begin() as c:
        en, fr, simple = c.execute(
            text(
                "SELECT to_tsvector('english','running'),"
                "to_tsvector('french','réclamations'),"
                "to_tsvector('simple','réclamations')"
            )
        ).one()
        assert "run" in en and fr != simple


async def test_global_payload_capacity_uses_real_generated_accounting_and_rejects_claim(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    # Privileged fixture setup creates unpublished capacity rows, not claimed successful indexing.
    # Real publication must reject a crossing of the actual generated64MiB accounting.
    await extracted(api, indexing, ("é" * 1000).encode())
    pending = await extracted(api, indexing, b"Budget indexing verification. " * 400)
    with indexing.admin.begin() as c:
        # Repeat across independent source spans using valid fixture-only originals/provenance.
        c.execute(text("ALTER TABLE evidoc.chunks DISABLE TRIGGER chunk_capacity"))
        unit = c.execute(
            text(
                "SELECT octet_length(:body)+octet_length("
                "to_tsvector('pg_catalog.english',:body)::text)+128"
            ),
            {"body": "é" * 1000},
        ).scalar_one()
        remaining = 67108864 - 512
        for _ in range(12):
            amount = min(1536, remaining // unit)
            if amount == 0:
                break
            remaining -= amount * unit
            did, vid, rid, sid, idx = uuid4(), uuid4(), uuid4(), uuid4(), uuid4()
            params = {
                **PROFILE,
                "w": indexing.spaces[0],
                "d": did,
                "v": vid,
                "r": rid,
                "s": sid,
                "idx": idx,
                "u": indexing.actors[0].user_id,
                "key": uuid4(),
                "sha": hashlib.sha256(str(did).encode()).hexdigest(),
            }
            c.execute(
                text(
                    "INSERT INTO evidoc.documents(id,workspace_id,uploaded_by,status) "
                    "VALUES(:d,:w,:u,'receiving')"
                ),
                params,
            )
            c.execute(
                text(
                    "INSERT INTO evidoc.document_versions(id,workspace_id,document_id,"
                    "storage_key,original_filename,content_type,byte_size,sha256,status) "
                    "VALUES(:v,:w,:d,:key,'capacity.txt','text/plain',2000,:sha,'stored')"
                ),
                params,
            )
            c.execute(
                text(
                    "UPDATE evidoc.documents SET status='active',current_version_id=:v WHERE id=:d"
                ),
                params,
            )
            c.execute(
                text(
                    "INSERT INTO evidoc.ingestion_runs(id,workspace_id,document_id,version_id,"
                    "source_generation,initiated_by,last_attempt_by,attempt_token,input_sha) "
                    "VALUES(:r,:w,:d,:v,1,:u,:u,:key,:sha)"
                ),
                params,
            )
            c.execute(
                text(
                    "INSERT INTO evidoc.source_spans(id,workspace_id,document_id,version_id,"
                    "run_id,source_generation,canonical_text,canonical_starts,byte_starts,"
                    "byte_ends) "
                    "VALUES(:s,:w,:d,:v,:r,1,:body,ARRAY[0],ARRAY[0],ARRAY[2000])"
                ),
                {**params, "body": "é" * 1000},
            )
            c.execute(
                text(
                    "INSERT INTO evidoc.index_runs(id,workspace_id,document_id,version_id,"
                    "extraction_id,source_generation,span_id,initiated_by,last_attempt_by,"
                    "attempt_token,input_sha,profile_version,config_sha) "
                    "VALUES(:idx,:w,:d,:v,:r,1,:s,:u,:u,:key,:sha,"
                    ":profile,:config)"
                ),
                params,
            )
            c.execute(
                text(
                    "INSERT INTO evidoc.chunks(id,workspace_id,document_id,version_id,"
                    "extraction_id,source_generation,span_id,index_id,ordinal,start_offset,"
                    "end_offset,body,sha256) SELECT gen_random_uuid(),:w,:d,:v,:r,1,:s,:idx,n,"
                    "0,1000,:body,:sha FROM generate_series(1,:amount) n"
                ),
                {**params, "body": "é" * 1000, "amount": amount},
            )
        c.execute(text("ALTER TABLE evidoc.chunks ENABLE TRIGGER chunk_capacity"))
        total = c.execute(text("SELECT sum(payload_bytes) FROM evidoc.chunks")).scalar_one()
        assert 67103864 < total < 67108864
    result = await api.post(path(indexing, pending), headers=await headers(api))
    assert result.status_code == 429, result.text
    with indexing.admin.connect() as c:
        assert c.execute(text("SELECT sum(payload_bytes) FROM evidoc.chunks")).scalar_one() == total
        assert (
            c.execute(
                text("SELECT count(*) FROM evidoc.index_runs WHERE status='succeeded'")
            ).scalar_one()
            == 0
        )


async def test_global_run_limit_rejects_257th_claim_without_partial_index(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    pending = await extracted(api, indexing)
    # Recorded disposable fixture only: unpublished metadata reaches the run bound.
    # Disable the separate extraction-count guard during setup, then restore it.
    with indexing.admin.begin() as c:
        c.execute(text("ALTER TABLE evidoc.ingestion_runs DISABLE TRIGGER extraction_capacity"))
        c.execute(text("ALTER TABLE evidoc.source_spans DISABLE TRIGGER extraction_capacity"))
        for _ in range(256):
            params = {
                **PROFILE,
                "w": indexing.spaces[0],
                "u": indexing.actors[0].user_id,
                "d": uuid4(),
                "v": uuid4(),
                "r": uuid4(),
                "s": uuid4(),
                "idx": uuid4(),
                "key": uuid4(),
                "sha": hashlib.sha256(uuid4().bytes).hexdigest(),
            }
            c.execute(
                text(
                    "INSERT INTO evidoc.documents(id,workspace_id,uploaded_by,status) "
                    "VALUES(:d,:w,:u,'receiving')"
                ),
                params,
            )
            c.execute(
                text(
                    "INSERT INTO evidoc.document_versions(id,workspace_id,document_id,"
                    "storage_key,original_filename,content_type,byte_size,sha256,status) "
                    "VALUES(:v,:w,:d,:key,'capacity.txt','text/plain',1,:sha,'stored')"
                ),
                params,
            )
            c.execute(
                text(
                    "UPDATE evidoc.documents SET status='active',current_version_id=:v WHERE id=:d"
                ),
                params,
            )
            c.execute(
                text(
                    "INSERT INTO evidoc.ingestion_runs(id,workspace_id,document_id,version_id,"
                    "source_generation,initiated_by,last_attempt_by,attempt_token,input_sha) "
                    "VALUES(:r,:w,:d,:v,1,:u,:u,:key,:sha)"
                ),
                params,
            )
            c.execute(
                text(
                    "INSERT INTO evidoc.source_spans(id,workspace_id,document_id,version_id,"
                    "run_id,source_generation,canonical_text,canonical_starts,"
                    "byte_starts,byte_ends) "
                    "VALUES(:s,:w,:d,:v,:r,1,'x',ARRAY[0],ARRAY[0],ARRAY[1])"
                ),
                params,
            )
            c.execute(
                text(
                    "INSERT INTO evidoc.index_runs(id,workspace_id,document_id,version_id,"
                    "extraction_id,source_generation,span_id,initiated_by,last_attempt_by,"
                    "attempt_token,input_sha,profile_version,config_sha) "
                    "VALUES(:idx,:w,:d,:v,:r,1,:s,:u,:u,:key,:sha,"
                    ":profile,:config)"
                ),
                params,
            )
        c.execute(text("ALTER TABLE evidoc.ingestion_runs ENABLE TRIGGER extraction_capacity"))
        c.execute(text("ALTER TABLE evidoc.source_spans ENABLE TRIGGER extraction_capacity"))
    result = await api.post(path(indexing, pending), headers=await headers(api))
    assert result.status_code == 429, result.text
    with indexing.admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.index_runs")).scalar_one() == 256
        assert c.execute(text("SELECT count(*) FROM evidoc.chunks")).scalar_one() == 0
