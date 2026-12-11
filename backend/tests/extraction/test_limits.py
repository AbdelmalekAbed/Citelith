from uuid import UUID, uuid4

import pytest
from documents.support import headers, route, upload
from evidoc.extraction.service import source
from evidoc.workspaces.context import tenant_transaction
from httpx2 import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from tenant.conftest import TenantFixture

from .test_pipeline import path

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.extraction_integration]


@pytest.mark.parametrize(
    "body", [b"x" * (1048576 + 1), b"\n" * 4096], ids=["decoded_limit", "line_limit"]
)
async def test_decoded_and_line_limits_fail_without_partial_publication(
    extraction: TenantFixture, api: AsyncClient, body: bytes
) -> None:
    doc = (await upload(api, extraction, body=body)).json()
    url = path(extraction, doc)
    key = uuid4()
    for attempt in [1, 2, 3]:
        assert (await api.post(url, headers=await headers(api, key=key))).status_code == 422
        state = (await api.get(url)).json()
        assert (
            state["status"] == "failed"
            and state["attempt"] == attempt
            and state["error_code"] == "resource_limit"
        )
    assert (await api.post(url, headers=await headers(api, key=key))).status_code == 409
    with extraction.admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.source_spans")).scalar_one() == 0


async def test_real_global_derived_payload_budget_rejects_publication_atomically(
    extraction: TenantFixture, api: AsyncClient
) -> None:
    csrf = await headers(api)
    succeeded = 0
    for i in range(16):
        body = ("é" * (1048576 - 1) + chr(65 + i)).encode()
        response = await api.post(
            route(extraction), content=body, headers={**csrf, "Idempotency-Key": str(uuid4())}
        )
        assert response.status_code == 201
        result = await api.post(
            path(extraction, response.json()), headers={**csrf, "Idempotency-Key": str(uuid4())}
        )
        if result.status_code == 429:
            break
        assert result.status_code == 201, result.text
        succeeded += 1
    assert succeeded == 15
    with extraction.admin.connect() as c:
        count, size = c.execute(
            text("SELECT count(*),sum(payload_bytes) FROM evidoc.source_spans")
        ).one()
        assert count == 15 and size <= 33554432
        assert (
            c.execute(
                text("SELECT error_code FROM evidoc.ingestion_runs WHERE status='failed'")
            ).scalar_one()
            == "resource_limit"
        )


@pytest.mark.parametrize(
    "fault",
    ["line_count", "cardinality", "first_offset", "char_count", "utf8_bytes", "byte_bounds"],
)
async def test_database_span_count_and_size_constraints(
    extraction: TenantFixture, api: AsyncClient, fault: str
) -> None:
    doc = (await upload(api, extraction)).json()
    rid = uuid4()
    with tenant_transaction(extraction.runtime, extraction.actors[0], extraction.spaces[0]) as c:
        gen, sha, _ = source(c, extraction.spaces[0], UUID(doc["id"]), UUID(doc["version_id"]))
        c.execute(
            text(
                "INSERT INTO evidoc.ingestion_runs(id,workspace_id,document_id,"
                "version_id,source_generation,initiated_by,last_attempt_by,"
                "attempt_token,input_sha) VALUES (:r,:w,:d,:v,:g,:u,:u,:t,:sha)"
            ),
            {
                "r": rid,
                "w": extraction.spaces[0],
                "d": doc["id"],
                "v": doc["version_id"],
                "g": gen,
                "u": extraction.actors[0].user_id,
                "t": uuid4(),
                "sha": sha,
            },
        )
    starts = [0] * 4097 if fault == "line_count" else [1] if fault == "first_offset" else [0]
    bs = [0, 1] if fault == "cardinality" else [0] * len(starts)
    body = (
        "x" * 1048577 if fault == "char_count" else "😀" * 600000 if fault == "utf8_bytes" else "x"
    )
    with (
        pytest.raises(DBAPIError) as rejected,
        tenant_transaction(extraction.runtime, extraction.actors[0], extraction.spaces[0]) as c,
    ):
        c.execute(
            text(
                "INSERT INTO evidoc.source_spans(id,workspace_id,document_id,"
                "version_id,run_id,source_generation,canonical_text,canonical_starts,"
                "byte_starts,byte_ends) VALUES (:id,:w,:d,:v,:r,1,:text,:starts,:bs,"
                ":be)"
            ),
            {
                "id": uuid4(),
                "w": extraction.spaces[0],
                "d": doc["id"],
                "v": doc["version_id"],
                "r": rid,
                "text": body,
                "starts": starts,
                "bs": bs,
                "be": [-1] * len(starts) if fault == "byte_bounds" else [1] * len(starts),
            },
        )
    assert getattr(rejected.value.orig, "sqlstate", None) == "23514"


async def test_composite_parent_foreign_key_rejects_cross_document_binding(
    extraction: TenantFixture, api: AsyncClient
) -> None:
    first = (await upload(api, extraction, body=b"first")).json()
    second = (await upload(api, extraction, body=b"second")).json()
    with pytest.raises(DBAPIError) as wrong, extraction.admin.begin() as c:
        c.execute(
            text(
                "INSERT INTO evidoc.ingestion_runs(id,workspace_id,document_id,"
                "version_id,source_generation,initiated_by,last_attempt_by,"
                "attempt_token,input_sha) VALUES (:id,:w,:d,:v,1,:u,:u,:t,:sha)"
            ),
            {
                "id": uuid4(),
                "w": extraction.spaces[0],
                "d": first["id"],
                "v": second["version_id"],
                "u": extraction.actors[0].user_id,
                "t": uuid4(),
                "sha": first["sha256"],
            },
        )
    assert getattr(wrong.value.orig, "sqlstate", None) == "23503"


async def test_pending_run_count_cap_is_enforced_for_real_restricted_insert(
    extraction: TenantFixture, api: AsyncClient
) -> None:
    import hashlib

    doc = (await upload(api, extraction)).json()
    # Capacity-only setup represents interrupted pending runs; no file processing is
    # claimed for these administrator-created metadata fixtures.
    with extraction.admin.begin() as c:
        for i in range(256):
            did, vid = uuid4(), uuid4()
            params = {
                "d": did,
                "v": vid,
                "w": extraction.spaces[0],
                "u": extraction.actors[0].user_id,
                "s": uuid4(),
                "sha": hashlib.sha256(f"capacity{i}".encode()).hexdigest(),
                "r": uuid4(),
                "t": uuid4(),
            }
            c.execute(
                text("INSERT INTO evidoc.documents(id,workspace_id,uploaded_by) VALUES (:d,:w,:u)"),
                params,
            )
            c.execute(
                text(
                    "INSERT INTO evidoc.document_versions(id,workspace_id,document_id,"
                    "storage_key,original_filename,content_type,byte_size,sha256) VALUES "
                    "(:v,:w,:d,:s,'capacity.txt','text/plain',1,:sha)"
                ),
                params,
            )
            c.execute(
                text("UPDATE evidoc.document_versions SET status='stored' WHERE id=:v"), params
            )
            c.execute(
                text(
                    "UPDATE evidoc.documents SET status='active',current_version_id=:v WHERE id=:d"
                ),
                params,
            )
            c.execute(
                text(
                    "INSERT INTO evidoc.ingestion_runs(id,workspace_id,document_id,"
                    "version_id,source_generation,initiated_by,last_attempt_by,"
                    "attempt_token,input_sha) VALUES (:r,:w,:d,:v,1,:u,:u,:t,:sha)"
                ),
                params,
            )
    result = await api.post(path(extraction, doc), headers=await headers(api))
    assert result.status_code == 429
    with extraction.admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.ingestion_runs")).scalar_one() == 256
