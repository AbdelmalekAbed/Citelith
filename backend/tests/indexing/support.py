from documents.support import headers, route, upload
from httpx2 import AsyncClient, Response
from sqlalchemy import text
from tenant.conftest import TenantFixture


def path(fixture: TenantFixture, doc: dict[str, object], space: int = 0) -> str:
    return f"{route(fixture, space)}/{doc['id']}/versions/{doc['version_id']}/index"


async def extracted(
    api: AsyncClient,
    fixture: TenantFixture,
    raw: bytes = b"Harbor pump inspection policy.\n",
    *,
    space: int = 0,
) -> dict[str, object]:
    result = await upload(api, fixture, body=raw, space=space)
    assert result.status_code == 201, result.text
    doc: dict[str, object] = result.json()
    response = await api.post(
        path(fixture, doc, space).removesuffix("/index") + "/extraction", headers=await headers(api)
    )
    assert response.status_code == 201, response.text
    return doc


async def find(
    api: AsyncClient, fixture: TenantFixture, query: str, *, space: int = 0, limit: int = 5
) -> Response:
    return await api.post(
        f"/api/v1/workspaces/{fixture.spaces[space]}/search",
        json={"query": query, "limit": limit},
        headers=await headers(api, mime="application/json"),
    )


FIXED_WINDOWS = ("1.0.0", "715c629254447ff246c656a013ee027c8b0f8507d20264291754466e0fe16fd9")
FIRST_PASSAGES = ("2.0.0", "b7c70d21974dd2308f1c56223634ff9d437ae656ab5d953254a8d29f478ca72c")


def age(
    fixture: TenantFixture, doc: dict[str, object], profile: tuple[str, str] = FIXED_WINDOWS
) -> str:
    """Relabel the index of one document as made by an earlier profile.

    The application never can: provenance is immutable. The fixture admin skips the triggers.
    """
    with fixture.admin.begin() as connection:
        connection.execute(text("SET LOCAL session_replication_role=replica"))
        return str(
            connection.execute(
                text(
                    "UPDATE evidoc.index_runs SET profile_version=:version,config_sha=:sha "
                    "WHERE document_id=:d RETURNING id"
                ),
                {"version": profile[0], "sha": profile[1], "d": doc["id"]},
            ).scalar_one()
        )
