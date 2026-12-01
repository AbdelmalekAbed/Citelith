"""Explicit scoped business transactions; GUCs are trusted app context, not credentials."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Literal
from uuid import UUID

from sqlalchemy import Connection, Engine, text

from evidoc.auth.context import Actor, revalidate_actor


class WorkspaceFailure(Exception):
    def __init__(self, status: int = 404) -> None:
        self.status = status
        super().__init__("Workspace request rejected")


def set_context(
    connection: Connection,
    actor: Actor,
    mode: Literal["discovery", "workspace", "bootstrap"],
    workspace_id: UUID | None = None,
    creation_key: UUID | None = None,
) -> None:
    for name, value in {
        "app.actor_id": str(actor.user_id),
        "app.session_id": str(actor.session_id),
        "app.access_mode": mode,
        "app.workspace_id": str(workspace_id) if workspace_id else "",
        "app.creation_key": str(creation_key) if creation_key else "",
    }.items():
        connection.execute(
            text("SELECT set_config(:key,:value,true)"), {"key": name, "value": value}
        )


def require_membership(connection: Connection, workspace_id: UUID) -> None:
    if (
        connection.execute(
            text("SELECT evidoc.membership_ok(:wid)"), {"wid": workspace_id}
        ).scalar_one()
        is not True
    ):
        raise WorkspaceFailure()


@contextmanager
def tenant_transaction(
    engine: Engine, actor: Actor, workspace_id: UUID | None = None
) -> Iterator[Connection]:
    with engine.begin() as connection:
        revalidate_actor(connection, actor)
        set_context(connection, actor, "workspace" if workspace_id else "discovery", workspace_id)
        if workspace_id:
            require_membership(connection, workspace_id)
        yield connection
        revalidate_actor(connection, actor)
        if workspace_id:
            require_membership(connection, workspace_id)
