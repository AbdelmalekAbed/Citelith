import secrets
from collections.abc import Callable
from dataclasses import dataclass, field
from uuid import UUID, uuid4

from evidoc.auth.context import Actor, authenticated_transaction
from evidoc.auth.credentials import PASSWORD_HELPER
from evidoc.core.config import Settings
from httpx2 import AsyncClient
from sqlalchemy import Engine, text

ORIGIN = "https://testserver"


@dataclass
class Harness:
    settings: Settings
    identity: Engine
    business: Engine
    user_id: UUID = field(default_factory=uuid4)
    password: str = field(default_factory=lambda: secrets.token_urlsafe(32), repr=False)

    def seed(self) -> None:
        if self.settings.environment != "test" or not self.settings.db_name.startswith(
            "evidoc_test_"
        ):
            raise RuntimeError("Refusing non-test seeding")
        with self.identity.begin() as c:
            assert (
                c.execute(text("SELECT current_database()")).scalar_one() == self.settings.db_name
            )
            for table in ("auth_sessions", "preauth_sessions", "users"):
                c.execute(text(f"DELETE FROM identity.{table}"))
            c.execute(
                text(
                    "INSERT INTO "
                    "identity.users(id,email,hashed_password,is_active,is_superuser,is_verified) "
                    "VALUES (:id,'seed@example.com',:hash,true,false,true)"
                ),
                {"id": self.user_id, "hash": PASSWORD_HELPER.hash(self.password)},
            )
        with self.business.begin() as c:
            c.execute(text("UPDATE evidoc.auth_test_probe SET counter=0"))

    def sql(self, statement: str) -> None:
        with self.identity.begin() as c:
            c.execute(text(statement))

    def protected(
        self,
        engine: Engine,
        actor: Actor,
        *,
        mutation: bool = False,
        before_completion: Callable[[], None] | None = None,
    ) -> int:
        with authenticated_transaction(engine, actor) as c:
            query = (
                "UPDATE evidoc.auth_test_probe SET counter=counter+1 RETURNING counter"
                if mutation
                else "SELECT counter FROM evidoc.auth_test_probe"
            )
            result: object = c.execute(text(query)).scalar_one()
            assert isinstance(result, int)
            if before_completion is not None:
                before_completion()
        return result


async def bootstrap(client: AsyncClient) -> str:
    response = await client.get("/api/v1/auth/csrf")
    assert response.status_code == 200
    value: object = response.json()["csrf_token"]
    assert isinstance(value, str)
    return value


async def login(client: AsyncClient, harness: Harness, origin: str = ORIGIN) -> str:
    csrf = await bootstrap(client)
    response = await client.post(
        "/api/v1/auth/login",
        data={
            "username": "seed@example.com",
            "password": harness.password,
        },
        headers={"Origin": origin, "X-CSRF-Token": csrf},
    )
    assert response.status_code == 204
    return await bootstrap(client)
