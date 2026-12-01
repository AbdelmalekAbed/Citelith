"""No opt-in skips: running this suite requires the provisioned real PostgreSQL fixture."""

from collections.abc import AsyncIterator, Iterator

import pytest
from evidoc_auth_spike.app import Profile, create_app
from evidoc_auth_spike.config import load_fixture
from evidoc_auth_spike.security import Resources
from httpx2 import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from support import Harness


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def harness() -> Iterator[Harness]:
    fixture = load_fixture()
    engine = create_engine(fixture.url(), hide_parameters=True)
    harness = Harness(fixture, engine)
    harness.seed()
    try:
        yield harness
    finally:
        engine.dispose()


@pytest.fixture
async def live(harness: Harness) -> AsyncIterator[tuple[AsyncClient, Resources]]:
    resources = Resources(harness.fixture)
    app = create_app(resources)
    async with app.router.lifespan_context(app):
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url=Profile().origin
        ) as client:
            yield client, resources
        assert resources.checked_out() == (0, 0)
