from uuid import uuid4

import pytest
from evidoc.auth.context import Actor
from evidoc.workspaces.context import WorkspaceFailure, set_context, tenant_transaction
from evidoc.workspaces.service import (
    PageQuery,
    WorkspaceCreate,
    create_workspace,
    get_workspace,
    list_workspaces,
)
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from .conftest import TenantFixture

pytestmark = [pytest.mark.integration, pytest.mark.tenant_integration]


def test_create_atomic_idempotent_and_discovery(tenant: TenantFixture) -> None:
    actor = tenant.actors[0]
    key = uuid4()
    created, new = create_workspace(
        tenant.runtime, actor, WorkspaceCreate(name="New workspace"), key
    )
    replay, new_again = create_workspace(
        tenant.runtime, actor, WorkspaceCreate(name="New workspace"), key
    )
    assert new and not new_again and replay == created and created.role == "owner"
    with tenant_transaction(tenant.runtime, actor, created.id) as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.memberships")).scalar_one() == 1
    with pytest.raises(WorkspaceFailure) as error:
        create_workspace(tenant.runtime, actor, WorkspaceCreate(name="Different"), key)
    assert error.value.status == 409
    spaces = list_workspaces(tenant.runtime, actor, PageQuery())
    assert {s.id for s in spaces.items} == {tenant.spaces[0], tenant.spaces[2], created.id}
    assert get_workspace(tenant.runtime, actor, created.id).name == "New workspace"


@pytest.mark.parametrize("target", [1, 3])
def test_unknown_and_revoked_membership_denied(tenant: TenantFixture, target: int) -> None:
    with pytest.raises(WorkspaceFailure) as e:
        get_workspace(
            tenant.runtime, tenant.actors[0], tenant.spaces[target] if target < 3 else uuid4()
        )
    assert e.value.status == 404


@pytest.mark.parametrize(
    "field", ["app.actor_id", "app.session_id", "app.workspace_id", "app.access_mode"]
)
@pytest.mark.parametrize("bad", ["", "invalid", "unknown"])
def test_missing_malformed_unknown_context_denies(
    tenant: TenantFixture, field: str, bad: str
) -> None:
    with tenant.runtime.begin() as c:
        set_context(c, tenant.actors[0], "workspace", tenant.spaces[0])
        value = str(uuid4()) if bad == "unknown" else bad
        c.execute(text("SELECT set_config(:k,:v,true)"), {"k": field, "v": value})
        assert c.execute(text("SELECT count(*) FROM evidoc.workspaces")).scalar_one() == 0
        assert c.execute(text("SELECT count(*) FROM evidoc.memberships")).scalar_one() == 0


def test_no_context_default_deny(tenant: TenantFixture) -> None:
    with tenant.runtime.connect() as c:
        assert c.execute(text("SELECT count(*) FROM evidoc.workspaces")).scalar_one() == 0
        assert c.execute(text("SELECT count(*) FROM evidoc.memberships")).scalar_one() == 0


def test_cross_workspace_select_and_own_membership_scope(tenant: TenantFixture) -> None:
    with tenant_transaction(tenant.runtime, tenant.actors[0], tenant.spaces[0]) as c:
        assert c.execute(text("SELECT id FROM evidoc.workspaces")).scalars().all() == [
            tenant.spaces[0]
        ]
        assert (
            c.execute(
                text("SELECT id FROM evidoc.workspaces WHERE id=:w"), {"w": tenant.spaces[1]}
            ).all()
            == []
        )
        assert c.execute(text("SELECT user_id FROM evidoc.memberships")).scalars().all() == [
            tenant.actors[0].user_id
        ]
    with tenant_transaction(tenant.runtime, tenant.actors[0]) as c:
        assert set(c.execute(text("SELECT workspace_id FROM evidoc.memberships")).scalars()) == {
            tenant.spaces[0],
            tenant.spaces[2],
        }


@pytest.mark.parametrize(
    "kind", ["workspace", "member-other-workspace", "other-user", "admin-role", "extra-owner"]
)
def test_cross_workspace_or_privileged_insert_rls_denied(tenant: TenantFixture, kind: str) -> None:
    with pytest.raises(DBAPIError) as e, tenant.runtime.begin() as c:
        set_context(c, tenant.actors[0], "workspace", tenant.spaces[0])
        if kind == "workspace":
            c.execute(
                text(
                    "INSERT INTO evidoc.workspaces(id,name,created_by,creation_key) VALUES "
                    "(:id,'Forbidden',:u,:k)"
                ),
                {"id": uuid4(), "u": tenant.actors[0].user_id, "k": uuid4()},
            )
        else:
            # Bootstrap flags cannot append membership to an existing populated workspace.
            set_context(c, tenant.actors[0], "bootstrap", tenant.spaces[0], uuid4())
            c.execute(
                text(
                    "INSERT INTO evidoc.memberships(workspace_id,user_id,role,is_active) "
                    "VALUES (:w,:u,:r,true)"
                ),
                {
                    "w": tenant.spaces[1] if kind == "member-other-workspace" else tenant.spaces[0],
                    "u": tenant.actors[1].user_id
                    if kind == "other-user"
                    else tenant.actors[0].user_id,
                    "r": "admin" if kind == "admin-role" else "owner",
                },
            )
    assert getattr(e.value.orig, "sqlstate", None) == "42501"


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE evidoc.workspaces SET name='Forbidden'",
        "DELETE FROM evidoc.workspaces",
        "UPDATE evidoc.memberships SET role='owner'",
        "DELETE FROM evidoc.memberships",
        "TRUNCATE evidoc.workspaces",
        "SET ROLE evidoc_owner",
        "SET ROLE evidoc_policy_fn",
        "ALTER TABLE evidoc.workspaces DISABLE ROW LEVEL SECURITY",
    ],
)
def test_actual_runtime_update_delete_ddl_escalation_denied(
    tenant: TenantFixture, sql: str
) -> None:
    with pytest.raises(DBAPIError) as e, tenant.runtime.begin() as c:
        set_context(c, tenant.actors[0], "workspace", tenant.spaces[0])
        c.execute(text(sql))
    assert getattr(e.value.orig, "sqlstate", None) == "42501"


def test_orphan_workspace_cannot_commit(tenant: TenantFixture) -> None:
    wid, key = uuid4(), uuid4()
    with pytest.raises(DBAPIError) as e, tenant.runtime.begin() as c:
        set_context(c, tenant.actors[0], "bootstrap", wid, key)
        c.execute(
            text(
                "INSERT INTO evidoc.workspaces(id,name,created_by,creation_key) VALUES "
                "(:w,'Orphan',:u,:k)"
            ),
            {"w": wid, "u": tenant.actors[0].user_id, "k": key},
        )
    assert getattr(e.value.orig, "sqlstate", None) == "23514"
    with tenant.admin.connect() as c:
        assert (
            c.execute(
                text("SELECT count(*) FROM evidoc.workspaces WHERE id=:w"), {"w": wid}
            ).scalar_one()
            == 0
        )


def test_runtime_guc_forgery_trust_limit_is_explicit(tenant: TenantFixture) -> None:
    # Controlled arbitrary SQL can impersonate a known internal actor/session pair.
    # RLS protects against missing filters, not a fully compromised trusted runtime.
    with tenant.runtime.begin() as c:
        set_context(c, tenant.actors[1], "workspace", tenant.spaces[1])
        assert c.execute(text("SELECT id FROM evidoc.workspaces")).scalars().all() == [
            tenant.spaces[1]
        ]
    with tenant.runtime.begin() as c:
        set_context(
            c,
            Actor(tenant.actors[1].user_id, tenant.actors[0].session_id),
            "workspace",
            tenant.spaces[1],
        )
        assert c.execute(text("SELECT count(*) FROM evidoc.workspaces")).scalar_one() == 0


def test_archived_workspace_membership_is_hidden_even_in_discovery(tenant: TenantFixture) -> None:
    tenant.sql(
        "UPDATE evidoc.workspaces SET status='archived',"
        "archived_at=statement_timestamp() WHERE id=:w",
        {"w": tenant.spaces[2]},
    )
    with tenant_transaction(tenant.runtime, tenant.actors[0]) as c:
        assert c.execute(text("SELECT workspace_id FROM evidoc.memberships")).scalars().all() == [
            tenant.spaces[0]
        ]
