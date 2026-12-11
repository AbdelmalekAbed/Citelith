import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from evidoc.main import create_app
from httpx2 import ASGITransport, AsyncClient
from sqlalchemy import text
from tenant.conftest import ORIGIN, TenantFixture
from tenant.conftest import anyio_backend as anyio_backend
from tenant.conftest import tenant as tenant


@pytest.fixture
def documents(tenant: TenantFixture, tmp_path: Path) -> Iterator[TenantFixture]:
    if os.getenv("EVIDOC_RUN_DOCUMENT_TESTS") != "1":
        pytest.skip("document security requires explicit real PostgreSQL/filesystem opt-in")
    tenant.settings = tenant.settings.model_copy(
        update={"document_storage_root": tmp_path / "private"}
    )
    try:
        yield tenant
    finally:
        # Only the recorded disposable DB. Remove children before tenant fixture teardown.
        assert tenant.settings.db_name.startswith("evidoc_test_")
        with tenant.admin.begin() as c:
            c.execute(text("DELETE FROM evidoc.document_operations"))
            c.execute(text("DELETE FROM evidoc.document_versions"))
            c.execute(text("DELETE FROM evidoc.documents"))


@pytest.fixture
async def api(documents: TenantFixture) -> AsyncIterator[AsyncClient]:
    app = create_app(documents.settings)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(
            transport=ASGITransport(app=app),
            base_url=ORIGIN,
        ) as client,
    ):
        csrf = (await client.get("/api/v1/auth/csrf")).json()["csrf_token"]
        assert (
            await client.post(
                "/api/v1/auth/login",
                data={"username": "tenant0@example.com", "password": documents.password},
                headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
            )
        ).status_code == 204
        yield client
