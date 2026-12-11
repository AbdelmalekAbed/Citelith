from documents.support import headers, route, upload
from httpx2 import AsyncClient, Response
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
