from uuid import UUID

import pytest
from documents.support import headers, route, store, upload
from httpx2 import AsyncClient
from sqlalchemy import text
from tenant.conftest import TenantFixture

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.extraction_integration]


def path(f: TenantFixture, data: dict[str, object], space: int = 0) -> str:
    return f"{route(f, space)}/{data['id']}/versions/{data['version_id']}/extraction"


async def test_extract_status_preview_replay_and_exact_provenance(
    extraction: TenantFixture, api: AsyncClient
) -> None:
    raw = b"\xef\xbb\xbf" + "é\r\nB\rC\n".encode()
    doc = (await upload(api, extraction, body=raw)).json()
    url = path(extraction, doc)
    assert (await api.get(url)).json()["status"] == "not_requested"
    request = await headers(api)
    result = await api.post(url, headers=request)
    assert result.status_code == 201, result.text
    value = result.json()
    assert value["status"] == "succeeded" and value["line_count"] == 4 and value["char_count"] == 6
    repeat = await api.post(url, headers=request)
    assert repeat.status_code == 200 and repeat.json() == value
    assert (await api.get(url)).json() == value
    preview = (await api.get(url + "/preview")).json()
    assert "".join(line["text"] for line in preview["lines"]) == "é\nB\nC\n"
    assert preview["run_id"] == value["id"] and preview["extractor_version"] == "1.0.0"
    line = preview["lines"][1]
    assert (
        line["number"] == 2
        and line["original_line_byte_start"] == 7
        and line["original_line_byte_end"] == 9
    )
    assert raw[7:9].decode().replace("\r", "\n") == line["text"]
    with extraction.admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.ingestion_runs")).scalar_one() == 1
        assert c.execute(text("SELECT count(*) FROM evidoc.source_spans")).scalar_one() == 1


async def test_duplicate_profile_and_changed_intent_binding(
    extraction: TenantFixture, api: AsyncClient
) -> None:
    first = (await upload(api, extraction, body=b"One")).json()
    second = (await upload(api, extraction, body=b"Two")).json()
    h = await headers(api)
    original = await api.post(path(extraction, first), headers=h)
    assert original.status_code == 201
    duplicate = await api.post(path(extraction, first), headers=await headers(api))
    assert duplicate.status_code == 200 and duplicate.json()["id"] == original.json()["id"]
    assert (
        await api.post(
            path(extraction, second), headers=await headers(api, key=UUID(h["Idempotency-Key"]))
        )
    ).status_code == 409


async def test_long_line_unicode_preview_is_bounded_by_server_codepoints(
    extraction: TenantFixture, api: AsyncClient
) -> None:
    doc = (await upload(api, extraction, body=("😀" * 5000 + "\nend").encode())).json()
    url = path(extraction, doc)
    assert (await api.post(url, headers=await headers(api))).status_code == 201
    first = (await api.get(url + "/preview?limit=4096")).json()
    assert first["next_offset"] == 4096 and len(first["lines"][0]["text"]) == 4096
    second = (await api.get(url + "/preview?offset=4096&limit=4096")).json()
    assert second["next_offset"] is None
    assert "".join(line["text"] for line in second["lines"]) == "😀" * 904 + "\nend"
    assert (await api.get(url + "/preview?limit=4097")).status_code == 422


async def test_member_can_preview_but_cannot_extract(
    extraction: TenantFixture, api: AsyncClient
) -> None:
    doc = (await upload(api, extraction, space=2)).json()
    url = path(extraction, doc, 2)
    assert (await api.post(url, headers=await headers(api))).status_code == 201
    extraction.sql(
        "UPDATE evidoc.memberships SET role='member' WHERE workspace_id=:w AND user_id=:u",
        {"w": extraction.spaces[2], "u": extraction.actors[0].user_id},
    )
    assert (await api.get(url + "/preview")).status_code == 200
    assert (await api.post(url, headers=await headers(api))).status_code == 403


async def test_deleted_source_denies_raw_text_and_physical_purge_redacts(
    extraction: TenantFixture, api: AsyncClient
) -> None:
    from evidoc.documents.recovery import reconcile
    from evidoc.workspaces.context import tenant_transaction

    doc = (await upload(api, extraction, body=b"PRIVATE DERIVED")).json()
    url = path(extraction, doc)
    assert (await api.post(url, headers=await headers(api))).status_code == 201
    assert (
        await api.delete(route(extraction) + "/" + doc["id"], headers=await headers(api))
    ).status_code == 202
    assert (await api.get(url)).status_code == 404 and (
        await api.get(url + "/preview")
    ).status_code == 404
    with tenant_transaction(extraction.runtime, extraction.actors[0], extraction.spaces[0]) as c:
        assert c.execute(text("SELECT canonical_text FROM evidoc.source_spans")).all() == []
        assert c.execute(text("SELECT id FROM evidoc.ingestion_runs")).all() == []
    storage = store(extraction)
    try:
        assert reconcile(extraction.admin, storage).purged == 1
    finally:
        storage.close()
    with extraction.admin.connect() as c:
        assert c.execute(
            text("SELECT status,canonical_text,canonical_starts FROM evidoc.source_spans")
        ).one() == ("purged", None, None)
        assert c.execute(
            text("SELECT status,input_sha,output_sha,char_count FROM evidoc.ingestion_runs")
        ).one() == ("purged", None, None, None)


@pytest.mark.parametrize(
    "body", [b"\xef\xbb\xbf", b" \t\r\n\n"], ids=["bom_only", "whitespace_only"]
)
async def test_empty_canonical_source_fails_clearly_without_publishing_knowledge(
    extraction: TenantFixture, api: AsyncClient, body: bytes
) -> None:
    doc = (await upload(api, extraction, body=body)).json()
    url = path(extraction, doc)
    assert (await api.post(url, headers=await headers(api))).status_code == 422
    state = (await api.get(url)).json()
    assert state["status"] == "failed" and state["error_code"] == "empty_text"
    assert (await api.get(url + "/preview")).status_code == 404
    with extraction.admin.connect() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.source_spans")).scalar_one() == 0
