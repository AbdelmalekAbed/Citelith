import json
import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import cast

import pytest
from evidoc.auth.service import AuthResources
from evidoc.core.config import Settings
from evidoc.main import create_app
from evidoc.persistence.database import create_database_engine
from httpx2 import ASGITransport, AsyncClient
from sqlalchemy import URL, create_engine

from .support import ORIGIN, Harness


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture(scope="session")
def auth_settings() -> Settings:
    if os.getenv("EVIDOC_RUN_AUTH_TESTS") != "1":
        pytest.skip("real integrated auth tests require explicit dedicated database opt-in")
    data = json.loads(Path(".cache/p1.2a/test-database.json").read_text())
    return Settings(
        environment="test",
        db_name=data["database"],
        auth_origin=ORIGIN,
        auth_allow_http_loopback=False,
    )


@pytest.fixture
def harness(auth_settings: Settings) -> Iterator[Harness]:
    url = URL.create(
        "postgresql+psycopg",
        username="evidoc_identity",
        password=Path(".secrets/identity_password").read_text().strip(),
        host=auth_settings.db_host,
        port=auth_settings.db_port,
        database=auth_settings.db_name,
    )
    identity = create_engine(url, hide_parameters=True)
    business = create_database_engine(auth_settings)
    harness = Harness(auth_settings, identity, business)
    harness.seed()
    try:
        yield harness
    finally:
        identity.dispose()
        business.dispose()


@pytest.fixture
async def live(harness: Harness) -> AsyncIterator[tuple[AsyncClient, AuthResources]]:
    app = create_app(harness.settings)
    async with app.router.lifespan_context(app):
        auth = cast(AuthResources, app.state.auth)
        async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
            yield client, auth
        assert auth.checked_out() == (0, 0)
