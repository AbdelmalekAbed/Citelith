"""Real disposable rows; generated passwords stay in test memory only."""

import secrets
from dataclasses import dataclass, field
from uuid import UUID, uuid4

from evidoc_auth_spike.app import Profile
from evidoc_auth_spike.config import Fixture
from evidoc_auth_spike.security import PASSWORD_HELPER
from httpx2 import AsyncClient
from sqlalchemy import Engine, create_engine, text


@dataclass
class Harness:
    fixture: Fixture
    identity: Engine
    user_id: UUID = field(default_factory=uuid4)
    password: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)

    def seed(self) -> None:
        schema = self.fixture.schema_name
        with self.identity.begin() as c:
            for table in ("sessions", "preauth", "users"):
                c.execute(text(f"DELETE FROM {schema}.{table}"))
            c.execute(
                text(
                    f"INSERT INTO {schema}.users "
                    "(id,email,hashed_password,is_active,is_superuser,is_verified) "
                    "VALUES (:id,'seed@example.com',:hash,true,false,true)"
                ),
                {"id": self.user_id, "hash": PASSWORD_HELPER.hash(self.password)},
            )
        business = create_engine(self.fixture.url(business=True), hide_parameters=True)
        try:
            with business.begin() as c:
                c.execute(text(f"UPDATE {schema}.probe SET counter=0 WHERE id=1"))
        finally:
            business.dispose()

    def sql(self, statement: str) -> None:
        with self.identity.begin() as c:
            c.execute(text(statement.replace("{schema}", self.fixture.schema_name)))


async def bootstrap(client: AsyncClient) -> str:
    response = await client.get("/spike/auth/csrf")
    assert response.status_code == 200
    token: object = response.json()["csrf_token"]
    assert isinstance(token, str)
    return token


async def login(client: AsyncClient, harness: Harness, profile: Profile | None = None) -> str:
    profile = profile or Profile()
    csrf = await bootstrap(client)
    response = await client.post(
        "/spike/auth/login",
        data={"username": "seed@example.com", "password": harness.password},
        headers={"Origin": profile.origin, "X-CSRF-Token": csrf},
    )
    assert response.status_code == 204
    return await bootstrap(client)
