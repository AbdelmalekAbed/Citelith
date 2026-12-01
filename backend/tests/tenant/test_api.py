from uuid import uuid4

import pytest
from httpx2 import AsyncClient

from .conftest import ORIGIN, TenantFixture

pytestmark = [pytest.mark.anyio, pytest.mark.integration, pytest.mark.tenant_integration]


async def csrf(client: AsyncClient) -> dict[str, str]:
    result = await client.get("/api/v1/auth/csrf")
    return {
        "Origin": ORIGIN,
        "X-CSRF-Token": result.json()["csrf_token"],
        "Idempotency-Key": str(uuid4()),
    }


async def test_workspace_api_create_replay_and_pagination(
    tenant: TenantFixture, client: AsyncClient
) -> None:
    headers = await csrf(client)
    result = await client.post(
        "/api/v1/workspaces", json={"name": "API workspace"}, headers=headers
    )
    assert result.status_code == 201 and result.json()["role"] == "owner"
    wid = result.json()["id"]
    repeat = await client.post(
        "/api/v1/workspaces", json={"name": "API workspace"}, headers=headers
    )
    assert repeat.status_code == 200 and repeat.json() == result.json()
    changed = await client.post("/api/v1/workspaces", json={"name": "Different"}, headers=headers)
    assert changed.status_code == 409
    detail = await client.get("/api/v1/workspaces/" + wid)
    assert detail.status_code == 200 and detail.json() == result.json()
    seen = []
    after = ""
    for _ in range(4):
        response = await client.get("/api/v1/workspaces?limit=1" + after)
        assert response.status_code == 200
        data = response.json()
        seen += [row["id"] for row in data["items"]]
        if data["next_cursor"] is None:
            break
        after = "&after=" + data["next_cursor"]
    assert set(seen) == {str(tenant.spaces[0]), str(tenant.spaces[2]), wid} and len(seen) == 3
    assert detail.headers["cache-control"] == "no-store"


async def test_unknown_foreign_revoked_and_fake_actor_headers(
    tenant: TenantFixture, client: AsyncClient
) -> None:
    foreign = await client.get(
        "/api/v1/workspaces/" + str(tenant.spaces[1]),
        headers={"X-User-ID": str(tenant.actors[1].user_id), "X-Role": "owner"},
    )
    missing = await client.get("/api/v1/workspaces/" + str(uuid4()))
    assert foreign.status_code == missing.status_code == 404
    a, b = foreign.json(), missing.json()
    a.pop("request_id")
    b.pop("request_id")
    assert a == b
    assert "Private 1" not in foreign.text and str(tenant.spaces[1]) not in foreign.text
    invalid = await client.get("/api/v1/workspaces/not-a-uuid")
    assert invalid.status_code == 422 and "not-a-uuid" not in invalid.text
    client.cookies.clear()
    assert (await client.get("/api/v1/workspaces")).status_code == 401
    assert (await client.post("/api/v1/workspaces", json={"name": "Denied"})).status_code == 401


@pytest.mark.parametrize(
    "kind",
    [
        "missing-csrf",
        "foreign-origin",
        "missing-key",
        "bad-key",
        "extra-owner",
        "empty-name",
        "unknown-query",
    ],
)
async def test_api_rejects_unsafe_workspace_requests(
    tenant: TenantFixture, client: AsyncClient, kind: str
) -> None:
    headers = await csrf(client)
    body: dict[str, object] = {"name": "Denied"}
    if kind == "missing-csrf":
        headers.pop("X-CSRF-Token")
    if kind == "foreign-origin":
        headers["Origin"] = "https://untrusted.example"
    if kind == "missing-key":
        headers.pop("Idempotency-Key")
    if kind == "bad-key":
        headers["Idempotency-Key"] = "malformed"
    if kind == "extra-owner":
        body["user_id"] = str(tenant.actors[1].user_id)
    if kind == "empty-name":
        body["name"] = "   "
    if kind == "unknown-query":
        response = await client.get("/api/v1/workspaces?actor_id=" + str(tenant.actors[1].user_id))
    else:
        response = await client.post("/api/v1/workspaces", json=body, headers=headers)
    assert response.status_code == (403 if kind in ("missing-csrf", "foreign-origin") else 422)
    assert "Denied" not in response.text and "malformed" not in response.text


async def test_idempotency_replay_reauthorizes_archived_workspace(
    tenant: TenantFixture, client: AsyncClient
) -> None:
    headers = await csrf(client)
    result = await client.post("/api/v1/workspaces", json={"name": "Archive me"}, headers=headers)
    assert result.status_code == 201
    wid = result.json()["id"]
    tenant.sql(
        "UPDATE evidoc.workspaces SET status='archived',"
        "archived_at=statement_timestamp() WHERE id=:w",
        {"w": wid},
    )
    replay = await client.post("/api/v1/workspaces", json={"name": "Archive me"}, headers=headers)
    assert replay.status_code == 409 and wid not in replay.text and "Archive me" not in replay.text
    assert (await client.get("/api/v1/workspaces/" + wid)).status_code == 404


async def test_actual_database_failure_is_generic_and_secret_free(
    tenant: TenantFixture,
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    from evidoc.workspaces import service
    from sqlalchemy import Connection, text

    def fail(connection: Connection, *_args: object) -> None:
        connection.execute(text("SELECT 1/0"))

    monkeypatch.setattr(service, "_existing", fail)
    headers = await csrf(client)
    result = await client.post(
        "/api/v1/workspaces", json={"name": "Private label"}, headers=headers
    )
    assert result.status_code == 500
    assert all(
        value not in result.text + caplog.text
        for value in (tenant.password, headers["X-CSRF-Token"], "division by zero", "Private label")
    )
