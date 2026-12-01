"""Private local fixture state; never serialize secrets through public responses."""

from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import URL

STATE = Path(".cache/p1a2/fixture.json")


class Fixture(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", hide_input_in_errors=True)

    host: str
    port: int
    database: str
    schema_name: str = Field(alias="schema", pattern=r"^evidoc_p1a2_[0-9a-f]{12}$")
    identity_password: SecretStr
    business_password: SecretStr

    @property
    def owner(self) -> str:
        return self.schema_name + "_owner"

    @property
    def identity(self) -> str:
        return self.schema_name + "_identity"

    @property
    def business(self) -> str:
        return self.schema_name + "_business"

    def url(self, *, asynchronous: bool = False, business: bool = False) -> URL:
        return URL.create(
            "postgresql+asyncpg" if asynchronous else "postgresql+psycopg",
            host=self.host,
            port=self.port,
            database=self.database,
            username=self.business if business else self.identity,
            password=(
                self.business_password if business else self.identity_password
            ).get_secret_value(),
        )


def load_fixture() -> Fixture:
    return Fixture.model_validate_json(STATE.read_text())
