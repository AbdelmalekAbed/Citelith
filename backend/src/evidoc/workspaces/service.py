"""Scoped SQL repositories/use cases; all writes use the ordinary restricted runtime."""

from datetime import datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import Connection, Engine, text
from sqlalchemy.engine import RowMapping

from evidoc.auth.context import Actor
from evidoc.workspaces.context import (
    WorkspaceFailure,
    require_membership,
    set_context,
    tenant_transaction,
)


class WorkspaceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=160)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value: str) -> str:
        result = value.strip()
        if not result or any(ord(char) < 32 for char in result):
            raise ValueError("Invalid workspace name")
        return result


class Workspace(BaseModel):
    id: UUID
    name: str
    status: Literal["active"]
    role: Literal["owner", "admin", "member"]
    created_at: datetime


class WorkspacePage(BaseModel):
    items: list[Workspace]
    next_cursor: UUID | None


class PageQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    after: UUID | None = None
    limit: int = Field(default=20, ge=1, le=100)


PROJECTION = """SELECT w.id,w.name,w.status,w.created_at,m.role FROM evidoc.workspaces w
 JOIN evidoc.memberships m ON m.workspace_id=w.id AND m.user_id=:actor"""


def decode(row: RowMapping) -> Workspace:
    return Workspace.model_validate(dict(row))


def _existing(connection: Connection, actor: Actor, key: UUID, name: str) -> Workspace | None:
    row = (
        connection.execute(
            text(PROJECTION + " WHERE w.created_by=:actor AND w.creation_key=:key"),
            {"actor": actor.user_id, "key": key},
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        return None
    if row["name"] != name:
        raise WorkspaceFailure(409)
    return decode(row)


def create_workspace(
    engine: Engine, actor: Actor, payload: WorkspaceCreate, key: UUID
) -> tuple[Workspace, bool]:
    with tenant_transaction(engine, actor) as connection:
        previous = _existing(connection, actor, key, payload.name)
        if previous is not None:
            require_membership(connection, previous.id)
            return previous, False
        wid = uuid4()
        set_context(connection, actor, "bootstrap", wid, key)
        result = connection.execute(
            text(
                "INSERT INTO evidoc.workspaces(id,name,created_by,creation_key) "
                "VALUES (:id,:name,:actor,:key) ON CONFLICT (created_by,creation_key) DO NOTHING"
            ),
            {"id": wid, "name": payload.name, "actor": actor.user_id, "key": key},
        )
        if result.rowcount == 0:
            set_context(connection, actor, "discovery")
            previous = _existing(connection, actor, key, payload.name)
            if previous is None:
                raise WorkspaceFailure(409)
            require_membership(connection, previous.id)
            return previous, False
        connection.execute(
            text(
                "INSERT INTO evidoc.memberships(workspace_id,user_id,role,is_active) "
                "VALUES (:wid,:actor,'owner',true)"
            ),
            {"wid": wid, "actor": actor.user_id},
        )
        set_context(connection, actor, "workspace", wid)
        require_membership(connection, wid)
        row = (
            connection.execute(
                text(PROJECTION + " WHERE w.id=:wid"), {"actor": actor.user_id, "wid": wid}
            )
            .mappings()
            .one()
        )
        created = decode(row)
        require_membership(connection, wid)
        return created, True


def list_workspaces(engine: Engine, actor: Actor, page: PageQuery) -> WorkspacePage:
    with tenant_transaction(engine, actor) as connection:
        rows = (
            connection.execute(
                text(PROJECTION + " WHERE w.id>:after ORDER BY w.id LIMIT :limit"),
                {
                    "actor": actor.user_id,
                    "after": page.after or UUID(int=0),
                    "limit": page.limit + 1,
                },
            )
            .mappings()
            .all()
        )
        items = [decode(row) for row in rows[: page.limit]]
        # Discovery also rechecks each delivered membership immediately before completion.
        for item in items:
            require_membership(connection, item.id)
        return WorkspacePage(
            items=items, next_cursor=items[-1].id if len(rows) > page.limit else None
        )


def get_workspace(engine: Engine, actor: Actor, wid: UUID) -> Workspace:
    with tenant_transaction(engine, actor, wid) as connection:
        row = (
            connection.execute(
                text(PROJECTION + " WHERE w.id=:wid"), {"actor": actor.user_id, "wid": wid}
            )
            .mappings()
            .one_or_none()
        )
        if row is None:
            raise WorkspaceFailure()
        return decode(row)
