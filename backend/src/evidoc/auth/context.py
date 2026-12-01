"""Immutable identity and revalidation inside synchronous business transactions."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import Connection, Engine, text

from evidoc.auth.errors import AuthFailure


@dataclass(frozen=True)
class Actor:
    user_id: UUID
    session_id: UUID


def revalidate_actor(connection: Connection, actor: Actor) -> None:
    valid: object = connection.execute(
        text("SELECT evidoc.session_valid(:session_id,:user_id)"),
        {"session_id": actor.session_id, "user_id": actor.user_id},
    ).scalar_one()
    if valid is not True:
        raise AuthFailure()


@contextmanager
def authenticated_transaction(engine: Engine, actor: Actor) -> Iterator[Connection]:
    """READ COMMITTED: check on entry and before commit, not across independent pools."""
    with engine.begin() as connection:
        revalidate_actor(connection, actor)
        yield connection
        revalidate_actor(connection, actor)
