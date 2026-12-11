from pathlib import Path
from uuid import UUID, uuid4

from evidoc.storage.local import PrivateStorage
from httpx2 import AsyncClient, Response
from sqlalchemy import text
from tenant.conftest import ORIGIN, TenantFixture


def route(f: TenantFixture, space: int = 0) -> str:
    return f"/api/v1/workspaces/{f.spaces[space]}/documents"


async def headers(
    api: AsyncClient, *, name: str = "source.txt", mime: str = "text/plain", key: UUID | None = None
) -> dict[str, str]:
    csrf = (await api.get("/api/v1/auth/csrf")).json()["csrf_token"]
    return {
        "Origin": ORIGIN,
        "X-CSRF-Token": csrf,
        "Upload-Filename": name,
        "Content-Type": mime,
        "Idempotency-Key": str(key or uuid4()),
    }


async def upload(
    api: AsyncClient,
    f: TenantFixture,
    *,
    body: bytes = b"Original text\n",
    name: str = "source.txt",
    mime: str = "text/plain",
    space: int = 0,
    key: UUID | None = None,
) -> Response:
    return await api.post(
        route(f, space), content=body, headers=await headers(api, name=name, mime=mime, key=key)
    )


def original(base: str, data: dict[str, object]) -> str:
    return f"{base}/{data['id']}/versions/{data['version_id']}/source"


def blob(f: TenantFixture, did: str) -> UUID:
    with f.admin.connect() as c:
        return UUID(
            str(
                c.execute(
                    text("SELECT storage_key FROM evidoc.document_versions WHERE document_id=:d"),
                    {"d": did},
                ).scalar_one()
            )
        )


def root(f: TenantFixture) -> Path:
    return f.settings.document_storage_root


def store(f: TenantFixture) -> PrivateStorage:
    return PrivateStorage(
        root(f),
        f.settings.document_max_bytes,
        f.settings.document_storage_budget,
        f.settings.db_name,
    )
