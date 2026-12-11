import hashlib
from uuid import uuid4

import pytest
from httpx2 import AsyncClient
from sqlalchemy import text
from tenant.conftest import TenantFixture

from .support import blob, headers, original, root, route, upload

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.document_integration]


async def test_authorized_upload_list_detail_original_checksum_and_private_metadata(
    documents: TenantFixture, api: AsyncClient
) -> None:
    body = b"\xef\xbb\xbfEnglish and Fran\xc3\xa7ais\r\n<script>alert(1)</script>\n"
    response = await upload(api, documents, body=body)
    assert response.status_code == 201, response.text
    data = response.json()
    assert data["sha256"] == hashlib.sha256(body).hexdigest() and data["byte_size"] == len(body)
    assert data["ordinal"] == 1 and data["status"] == "stored"
    assert data["uploaded_by"] == str(documents.actors[0].user_id)
    assert (await api.get(route(documents))).json()["items"] == [data]
    assert (await api.get(route(documents) + "/" + data["id"])).json() == data
    result = await api.get(original(route(documents), data))
    assert result.status_code == 200 and result.content == body
    assert result.headers["content-type"] == "text/plain; charset=utf-8"
    assert result.headers["content-disposition"].startswith("attachment;")
    assert result.headers["x-content-type-options"] == "nosniff"
    assert result.headers["cache-control"] == "no-store"
    assert "sandbox" in result.headers["content-security-policy"]
    assert "storage_key" not in response.text and str(root(documents)) not in response.text
    key = blob(documents, data["id"])
    assert (root(documents) / "objects" / key.hex).read_bytes() == body
    assert (root(documents).stat().st_mode & 0o777) == 0o700
    assert ((root(documents) / "objects" / key.hex).stat().st_mode & 0o777) == 0o600


async def test_upload_replay_payload_conflict_and_workspace_local_dedup(
    documents: TenantFixture, api: AsyncClient
) -> None:
    key = uuid4()
    first = await upload(api, documents, key=key)
    same = await upload(api, documents, key=key)
    assert first.status_code == 201 and same.status_code == 200
    assert same.json() == first.json()
    assert (await upload(api, documents, body=b"Different", key=key)).status_code == 409
    assert (await upload(api, documents, name="other.txt", key=key)).status_code == 409
    duplicate = await upload(api, documents, name="duplicate.txt")
    assert duplicate.status_code == 200 and duplicate.json()["id"] == first.json()["id"]
    elsewhere = await upload(api, documents, space=2)
    assert elsewhere.status_code == 201 and elsewhere.json()["id"] != first.json()["id"]
    assert len(list((root(documents) / "objects").iterdir())) == 2


async def test_cross_workspace_all_routes_and_version_substitution(
    documents: TenantFixture, api: AsyncClient
) -> None:
    own = (await upload(api, documents)).json()
    other = (await upload(api, documents, body=b"Other private", space=2)).json()
    base = route(documents)
    assert (await api.get(base + "/" + other["id"])).status_code == 404
    assert (await api.get(original(base, other))).status_code == 404
    assert (
        await api.get(f"{base}/{own['id']}/versions/{other['version_id']}/source")
    ).status_code == 404
    bad = await api.get(route(documents, 1))
    assert bad.status_code == 404 and "Private" not in bad.text
    assert (await upload(api, documents, space=1)).status_code == 404
    assert (
        await api.delete(base + "/" + other["id"], headers=await headers(api))
    ).status_code == 404
    assert "Other private" not in str((await api.get(base)).json())


async def test_member_can_read_but_cannot_upload_or_delete(
    documents: TenantFixture, api: AsyncClient
) -> None:
    data = (await upload(api, documents)).json()
    # Actor0 becomes member of workspace2; its original owner Actor2 remains.
    documents.sql(
        "UPDATE evidoc.memberships SET role='member' WHERE workspace_id=:w AND user_id=:u",
        {"w": documents.spaces[2], "u": documents.actors[0].user_id},
    )
    assert (await upload(api, documents, space=2)).status_code == 403
    documents.sql(
        (
            "INSERT INTO evidoc.memberships(workspace_id,user_id,role,is_activ"
            "e) VALUES (:w,:u,'owner',true)"
        ),
        {"w": documents.spaces[0], "u": documents.actors[2].user_id},
    )
    documents.sql(
        "UPDATE evidoc.memberships SET role='member' WHERE workspace_id=:w AND user_id=:u",
        {"w": documents.spaces[0], "u": documents.actors[0].user_id},
    )
    assert (await api.get(original(route(documents), data))).status_code == 200
    assert (await api.get(route(documents))).json()["items"][0]["id"] == data["id"]
    assert (
        await api.delete(route(documents) + "/" + data["id"], headers=await headers(api))
    ).status_code == 403


async def test_logical_delete_immediate_denial_replay_and_no_republication(
    documents: TenantFixture, api: AsyncClient
) -> None:
    key = uuid4()
    data = (await upload(api, documents, key=key)).json()
    delete_headers = await headers(api)
    path = route(documents) + "/" + data["id"]
    deleted = await api.delete(path, headers=delete_headers)
    assert deleted.status_code == 202, deleted.text
    assert deleted.json()["cleanup_status"] == "pending"
    assert (await api.delete(path, headers=delete_headers)).json() == deleted.json()
    assert (await api.get(path)).status_code == 404
    assert (await api.get(original(route(documents), data))).status_code == 404
    assert (
        await api.get(original(route(documents), data), headers={"Range": "bytes=0-2"})
    ).status_code == 404
    assert (await api.get(route(documents))).json()["items"] == []
    assert (await upload(api, documents, key=key)).status_code == 404
    assert (root(documents) / "objects" / blob(documents, data["id"]).hex).exists()
    with documents.admin.connect() as c:
        assert (
            c.execute(
                text("SELECT generation FROM evidoc.documents WHERE id=:d"), {"d": data["id"]}
            ).scalar_one()
            == 2
        )


@pytest.mark.parametrize("change", ["archive", "membership", "session"])
async def test_archive_membership_session_revocation_all_new_access_denied(
    documents: TenantFixture, api: AsyncClient, change: str
) -> None:
    data = (await upload(api, documents, space=2)).json()
    if change == "archive":
        documents.sql(
            (
                "UPDATE evidoc.workspaces SET status='archived',archived_at=statem"
                "ent_timestamp() WHERE id=:w"
            ),
            {"w": documents.spaces[2]},
        )
    elif change == "membership":
        documents.sql(
            (
                "UPDATE evidoc.memberships SET is_active=false,revoked_at=statemen"
                "t_timestamp() WHERE workspace_id=:w AND user_id=:u"
            ),
            {"w": documents.spaces[2], "u": documents.actors[0].user_id},
        )
    else:
        documents.sql(
            "UPDATE identity.auth_sessions SET revoked_at=statement_timestamp() WHERE user_id=:u",
            {"u": documents.actors[0].user_id},
        )
    for path in (
        route(documents, 2),
        route(documents, 2) + "/" + data["id"],
        original(route(documents, 2), data),
    ):
        assert (await api.get(path)).status_code == (401 if change == "session" else 404)


async def test_csrf_origin_missing_key_and_anonymous_mutations_fail(
    documents: TenantFixture, api: AsyncClient
) -> None:
    good = await headers(api)
    for override in ({"X-CSRF-Token": "bad"}, {"Origin": "https://foreign.invalid"}):
        assert (
            await api.post(route(documents), content=b"Original", headers={**good, **override})
        ).status_code == 403
    del good["Idempotency-Key"]
    assert (await api.post(route(documents), content=b"Original", headers=good)).status_code == 422
    api.cookies.clear()
    assert (await api.get(route(documents))).status_code == 401
    assert (await api.post(route(documents), content=b"Original", headers=good)).status_code == 401


async def test_cursor_pagination_and_range_rejection(
    documents: TenantFixture, api: AsyncClient
) -> None:
    for body in (b"First", b"Second", b"Third"):
        assert (await upload(api, documents, body=body)).status_code == 201
    first = (await api.get(route(documents) + "?limit=2")).json()
    assert len(first["items"]) == 2 and first["next_cursor"]
    second = (await api.get(route(documents) + "?limit=2&after=" + first["next_cursor"])).json()
    assert len(second["items"]) == 1 and second["next_cursor"] is None
    assert (
        await api.get(original(route(documents), first["items"][0]), headers={"Range": "bytes=0-1"})
    ).status_code == 416
    assert (await api.get(route(documents) + "?limit=101")).status_code == 422
    assert (await api.get(route(documents) + "?storage_key=private")).status_code == 400
