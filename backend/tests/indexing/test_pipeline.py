from contextlib import closing
from uuid import uuid4

import pytest
from documents.support import headers, route, store
from evidoc.documents.recovery import reconcile
from evidoc.workspaces.context import tenant_transaction
from httpx2 import AsyncClient
from sqlalchemy import text
from tenant.conftest import TenantFixture

from .support import extracted, find, path

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.index_integration]


async def test_exact_chunks_lexical_search_provenance_and_idempotency(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    raw = ("Harbor pump policy inspection.\n" * 80 + "Unrelated depot guide.").encode()
    doc = await extracted(api, indexing, raw)
    url = path(indexing, doc)
    assert (await api.get(url)).json()["status"] == "not_requested"
    h = await headers(api)
    first = await api.post(url, headers=h)
    assert first.status_code == 201, first.text
    assert first.json()["status"] == "succeeded" and first.json()["chunk_count"] == 7
    repeat = await api.post(url, headers=h)
    assert repeat.status_code == 200 and repeat.json() == first.json()
    with tenant_transaction(indexing.runtime, indexing.actors[0], indexing.spaces[0]) as c:
        rows = c.execute(
            text("SELECT ordinal,start_offset,end_offset,body FROM evidoc.chunks ORDER BY ordinal")
        ).all()
        assert len(rows) == 7
        for ordinal, start, end, body in rows:
            assert body == raw.decode()[start:end] and ordinal >= 1
            assert end - start <= 1000
    response = await find(api, indexing, "pump inspections")
    assert response.status_code == 200, response.text
    hits = response.json()["items"]
    assert 1 <= len(hits) <= 5
    assert hits[0]["document_id"] == doc["id"] and hits[0]["locations"][0]["kind"] == "line"
    assert raw.decode()[hits[0]["start"] : hits[0]["end"]] == hits[0]["text"]
    assert hits[0]["locations"][0]["original_line_byte_start"] == 0
    preview = url.removesuffix("/index") + "/extraction/preview"
    second = next(hit for hit in hits if hit["start"] > 0)
    reference = {"X-Evidoc-Chunk": second["chunk_id"]}
    opened = await api.get(preview + f"?offset={second['start']}", headers=reference)
    assert opened.status_code == 200 and opened.json()["run_id"] == second["extraction_id"]
    assert (await api.get(preview + "?offset=0", headers=reference)).status_code == 404
    assert (await api.get(preview, headers={"X-Evidoc-Chunk": str(uuid4())})).status_code == 404
    assert "storage_key" not in response.text and "canonical_text" not in response.text
    assert len((await find(api, indexing, "absentgalacticterm")).json()["items"]) == 0


async def test_index_request_key_cannot_change_target_even_after_successful_replay(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    a = await extracted(api, indexing)
    b = await extracted(api, indexing, b"Other source policy.\n")
    assert (await api.post(path(indexing, a), headers=await headers(api))).status_code == 201
    key = uuid4()
    assert (
        await api.post(path(indexing, a), headers=await headers(api, key=key))
    ).status_code == 200
    assert (
        await api.post(path(indexing, b), headers=await headers(api, key=key))
    ).status_code == 409


async def test_member_searches_but_cannot_publish_index(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    doc = await extracted(api, indexing, space=2)
    assert (await api.post(path(indexing, doc, 2), headers=await headers(api))).status_code == 201
    indexing.sql(
        "UPDATE evidoc.memberships SET role='member' WHERE workspace_id=:w AND user_id=:u",
        {"w": indexing.spaces[2], "u": indexing.actors[0].user_id},
    )
    assert len((await find(api, indexing, "inspection", space=2)).json()["items"]) == 1
    assert (await api.post(path(indexing, doc, 2), headers=await headers(api))).status_code == 403


async def test_delete_denies_index_and_lexemes_then_cleanup_preserves_other_source(
    indexing: TenantFixture, api: AsyncClient
) -> None:
    target = await extracted(api, indexing)
    other = await extracted(api, indexing, b"Unrelated remaining policy.")
    for doc in (target, other):
        assert (await api.post(path(indexing, doc), headers=await headers(api))).status_code == 201
    hit = (await find(api, indexing, "pump")).json()["items"][0]
    citation = {"X-Evidoc-Chunk": hit["chunk_id"]}
    preview = "/extraction/preview"
    other_url = path(indexing, other).removesuffix("/index") + preview
    assert (await api.get(other_url, headers=citation)).status_code == 404
    assert (
        await api.delete(route(indexing) + "/" + str(target["id"]), headers=await headers(api))
    ).status_code == 202
    deleted = path(indexing, target).removesuffix("/index") + preview
    assert (await api.get(deleted, headers=citation)).status_code == 404
    assert (await api.get(path(indexing, target))).status_code == 404
    assert (await find(api, indexing, "pump")).json()["items"] == []
    with tenant_transaction(indexing.runtime, indexing.actors[0], indexing.spaces[0]) as c:
        assert (
            c.execute(
                text("SELECT body,terms FROM evidoc.chunks WHERE document_id=:d"),
                {"d": target["id"]},
            ).all()
            == []
        )
    with closing(store(indexing)) as storage:
        assert reconcile(indexing.admin, storage).indexes_purged == 1
        assert reconcile(indexing.admin, storage).indexes_purged == 0
    with indexing.admin.connect() as c:
        assert c.execute(
            text(
                "SELECT status,body,terms,sha256,start_offset,end_offset "
                "FROM evidoc.chunks WHERE document_id=:d"
            ),
            {"d": target["id"]},
        ).one() == ("purged", None, None, None, None, None)
    assert len((await find(api, indexing, "remaining")).json()["items"]) == 1


@pytest.mark.parametrize("selector", ["workspace", "document", "version"])
async def test_foreign_index_selectors_deny(
    indexing: TenantFixture, api: AsyncClient, selector: str
) -> None:
    doc = await extracted(api, indexing)
    url = path(indexing, doc)
    selected = {
        "workspace": str(indexing.spaces[0]),
        "document": str(doc["id"]),
        "version": str(doc["version_id"]),
    }[selector]
    replacement = str(indexing.spaces[1]) if selector == "workspace" else str(uuid4())
    wrong = url.replace(selected, replacement)
    assert (await api.get(wrong)).status_code == 404
    assert (await api.post(wrong, headers=await headers(api))).status_code == 404
