import json
import os
import secrets
from collections.abc import AsyncIterator, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from evidoc.auth.context import Actor
from evidoc.auth.credentials import PASSWORD_HELPER
from evidoc.core.config import Settings
from evidoc.main import create_app
from evidoc.persistence.database import create_database_engine
from evidoc.workspaces.service import WorkspaceCreate, create_workspace
from httpx2 import ASGITransport, AsyncClient
from sqlalchemy import URL, Engine, create_engine, text

ORIGIN = "https://testserver"


@dataclass
class TenantFixture:
    settings: Settings
    admin: Engine
    runtime: Engine
    identity: Engine
    actors: list[Actor] = field(default_factory=list)
    password: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)
    spaces: list[UUID] = field(default_factory=list)

    def sql(self, query: str, params: Mapping[str, object] | None = None) -> None:
        with self.admin.begin() as connection:
            connection.execute(text(query), params or {})

    def cleanup(self) -> None:
        assert self.settings.db_name.startswith("evidoc_test_")
        with self.admin.begin() as c:
            assert (
                c.execute(text("SELECT current_database()")).scalar_one() == self.settings.db_name
            )
            c.execute(text("DELETE FROM evidoc.workspaces"))
            c.execute(text("DELETE FROM identity.auth_sessions"))
            c.execute(text("DELETE FROM identity.preauth_sessions"))
            c.execute(text("DELETE FROM identity.users"))


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def tenant() -> Iterator[TenantFixture]:
    if os.getenv("EVIDOC_RUN_TENANT_TESTS") != "1":
        pytest.skip("tenant tests require explicit real PostgreSQL fixture opt-in")
    name = json.loads(Path(".cache/p1.2a/test-database.json").read_text())["database"]
    settings = Settings(environment="test", db_name=name, auth_origin=ORIGIN)
    assert name.startswith("evidoc_test_")

    def engine(user: str, file: str) -> Engine:
        return create_engine(
            URL.create(
                "postgresql+psycopg",
                username=user,
                password=Path(".secrets/" + file).read_text().strip(),
                host=settings.db_host,
                port=settings.db_port,
                database=settings.db_name,
            ),
            hide_parameters=True,
        )

    admin = engine("postgres", "postgres_password")
    runtime = create_database_engine(settings, pool_size=1)
    identity = engine("evidoc_identity", "identity_password")
    fixture = TenantFixture(settings, admin, runtime, identity)
    try:
        fixture.cleanup()
        hashed = PASSWORD_HELPER.hash(fixture.password)
        with identity.begin() as c:
            for i in range(3):
                uid, sid = uuid4(), uuid4()
                c.execute(
                    text(
                        "INSERT INTO identity.users(id,email,hashed_password,is_active,"
                        "is_superuser,is_verified) VALUES (:id,:email,:hash,true,false,true)"
                    ),
                    {"id": uid, "email": f"tenant{i}@example.com", "hash": hashed},
                )
                c.execute(
                    text(
                        "INSERT INTO identity.auth_sessions(id,user_id,token_hash,csrf_hash,"
                        "expires_at) VALUES (:id,:uid,:token,:csrf,"
                        "statement_timestamp()+interval '1 hour')"
                    ),
                    {
                        "id": sid,
                        "uid": uid,
                        "token": secrets.token_hex(32),
                        "csrf": secrets.token_hex(32),
                    },
                )
                fixture.actors.append(Actor(uid, sid))
        for i in range(3):
            space, _ = create_workspace(
                runtime, fixture.actors[i], WorkspaceCreate(name=f"Private {i}"), uuid4()
            )
            fixture.spaces.append(space.id)
        fixture.sql(
            "INSERT INTO evidoc.memberships(workspace_id,user_id,role,"
            "is_active) VALUES (:w,:u,'admin',true)",
            {"w": fixture.spaces[2], "u": fixture.actors[0].user_id},
        )
        fixture.sql(
            "INSERT INTO evidoc.memberships(workspace_id,user_id,role,"
            "is_active,revoked_at) VALUES (:w,:u,'member',false,"
            "statement_timestamp())",
            {"w": fixture.spaces[1], "u": fixture.actors[0].user_id},
        )
        fixture.sql(
            "INSERT INTO evidoc.memberships(workspace_id,user_id,role,is_active) "
            "VALUES (:w,:u,'member',true)",
            {"w": fixture.spaces[0], "u": fixture.actors[1].user_id},
        )
        yield fixture
    finally:
        fixture.cleanup()
        for pool in (admin, runtime, identity):
            pool.dispose()


@pytest.fixture
async def client(tenant: TenantFixture) -> AsyncIterator[AsyncClient]:
    app = create_app(tenant.settings)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client,
    ):
        csrf = (await client.get("/api/v1/auth/csrf")).json()["csrf_token"]
        result = await client.post(
            "/api/v1/auth/login",
            data={"username": "tenant0@example.com", "password": tenant.password},
            headers={"Origin": ORIGIN, "X-CSRF-Token": csrf},
        )
        assert result.status_code == 204
        yield client
