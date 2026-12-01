from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from evidoc.workspaces.context import set_context
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from .conftest import TenantFixture

pytestmark = [pytest.mark.integration, pytest.mark.tenant_integration]


def test_forced_rls_catalog_and_non_owner_helper_acls(tenant: TenantFixture) -> None:
    with tenant.runtime.connect() as c:
        tables = c.execute(
            text(
                "SELECT relname,relrowsecurity,relforcerowsecurity,"
                "pg_get_userbyid(relowner) FROM pg_class WHERE oid IN "
                "('evidoc.workspaces'::regclass,'evidoc.memberships'::regclass)"
            )
        ).all()
        assert len(tables) == 2 and all(
            row[1] and row[2] and row[3] == "evidoc_owner" for row in tables
        )
        policies = c.execute(
            text(
                "SELECT tablename,cmd,permissive,qual,with_check FROM pg_policies "
                "WHERE schemaname='evidoc' AND tablename IN ('workspaces',"
                "'memberships')"
            )
        ).all()
        for table in ("workspaces", "memberships"):
            assert {"SELECT", "INSERT", "UPDATE", "DELETE", "ALL"} <= {
                r[1] for r in policies if r[0] == table
            }
            assert any(
                r[0] == table and r[1] == "ALL" and r[2] == "RESTRICTIVE" and r[3] and r[4]
                for r in policies
            )
        functions = c.execute(
            text(
                "SELECT p.proname,pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,"
                "NOT EXISTS(SELECT 1 FROM aclexplode(COALESCE(p.proacl,acldefault('f',"
                "p.proowner))) a WHERE a.grantee=0 AND a.privilege_type='EXECUTE') "
                "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace WHERE "
                "n.nspname='evidoc' AND p.proname IN ('membership_ok',"
                "'initial_owner_allowed','require_workspace_owner')"
            )
        ).all()
        assert len(functions) == 3
        assert all(
            r[1] == "evidoc_policy_fn"
            and r[2]
            and r[3] == ["search_path=pg_catalog, pg_temp"]
            and r[4]
            for r in functions
        )
        flags = c.execute(
            text(
                "SELECT rolcanlogin,rolsuper,rolbypassrls,rolcreatedb,rolcreaterole,"
                "rolreplication,rolinherit FROM pg_roles WHERE "
                "rolname='evidoc_policy_fn'"
            )
        ).one()
        assert all(value is False for value in flags)
        assert (
            c.execute(
                text("SELECT has_schema_privilege('evidoc_policy_fn','evidoc','CREATE')")
            ).scalar_one()
            is False
        )
        assert (
            c.execute(
                text(
                    "SELECT has_function_privilege('evidoc_runtime',"
                    "'evidoc.require_workspace_owner()','EXECUTE')"
                )
            ).scalar_one()
            is False
        )


def test_force_rls_applies_to_table_owner_but_not_privileged_ddl_trust(
    tenant: TenantFixture,
) -> None:
    with tenant.admin.begin() as c:
        c.execute(text("SET LOCAL ROLE evidoc_owner"))
        set_context(c, tenant.actors[0], "workspace", tenant.spaces[0])
        assert c.execute(text("SELECT count(*) FROM evidoc.workspaces")).scalar_one() == 0
        assert c.execute(text("SELECT count(*) FROM evidoc.memberships")).scalar_one() == 0


@pytest.mark.parametrize(
    "query",
    [
        "SELECT * FROM evidoc.workspaces",
        "SELECT * FROM evidoc.memberships",
    ],
)
def test_identity_role_has_no_tenant_table_access(tenant: TenantFixture, query: str) -> None:
    with pytest.raises(DBAPIError) as e, tenant.identity.begin() as c:
        c.execute(text(query))
    assert getattr(e.value.orig, "sqlstate", None) == "42501"


@pytest.mark.parametrize(
    "query",
    [
        "SELECT name FROM evidoc.workspaces",
        "SELECT hashed_password FROM identity.users",
        "CREATE TABLE evidoc.forbidden(id int)",
    ],
)
def test_helper_has_no_metadata_password_or_ddl_access(tenant: TenantFixture, query: str) -> None:
    with pytest.raises(DBAPIError) as e, tenant.admin.begin() as c:
        c.execute(text("SET LOCAL ROLE evidoc_policy_fn"))
        c.execute(text(query))
    assert getattr(e.value.orig, "sqlstate", None) == "42501"


def test_explicit_update_delete_policies_still_deny_accidental_dml_grant(
    tenant: TenantFixture,
) -> None:
    # Controlled grant only in the isolated DB to prove the deny policies themselves.
    tenant.sql("GRANT UPDATE,DELETE ON evidoc.workspaces,evidoc.memberships TO evidoc_runtime")
    try:
        with tenant.runtime.begin() as c:
            set_context(c, tenant.actors[0], "workspace", tenant.spaces[0])
            for query in (
                "UPDATE evidoc.workspaces SET name='Blocked'",
                "DELETE FROM evidoc.workspaces",
                "UPDATE evidoc.memberships SET role='owner'",
                "DELETE FROM evidoc.memberships",
            ):
                assert c.execute(text(query)).rowcount == 0
    finally:
        tenant.sql(
            "REVOKE UPDATE,DELETE ON evidoc.workspaces,evidoc.memberships FROM evidoc_runtime"
        )


@pytest.mark.parametrize(
    "change", ["is_active=false,revoked_at=statement_timestamp()", "role='member'"]
)
def test_last_owner_cannot_be_removed_even_by_privileged_fixture_mutation(
    tenant: TenantFixture, change: str
) -> None:
    with pytest.raises(DBAPIError) as e:
        tenant.sql(
            "UPDATE evidoc.memberships SET " + change + " WHERE workspace_id=:w",
            {"w": tenant.spaces[1]},
        )
    assert getattr(e.value.orig, "sqlstate", None) == "23514"


def test_concurrent_last_owner_changes_serialize(tenant: TenantFixture) -> None:
    wid = tenant.spaces[0]
    tenant.sql(
        "INSERT INTO evidoc.memberships(workspace_id,user_id,role) VALUES (:w,:u,'owner')",
        {"w": wid, "u": tenant.actors[2].user_id},
    )
    import threading

    barrier = threading.Barrier(2)

    def revoke(uid: object) -> str:
        try:
            with tenant.admin.begin() as c:
                c.execute(
                    text(
                        "UPDATE evidoc.memberships SET is_active=false,"
                        "revoked_at=statement_timestamp() WHERE workspace_id=:w AND user_id=:u"
                    ),
                    {"w": wid, "u": uid},
                )
                barrier.wait(timeout=5)
            return "ok"
        except DBAPIError as e:
            return str(getattr(e.orig, "sqlstate", None))

    with ThreadPoolExecutor(2) as pool:
        a = pool.submit(revoke, tenant.actors[0].user_id)
        b = pool.submit(revoke, tenant.actors[2].user_id)
        assert sorted([a.result(timeout=10), b.result(timeout=10)]) == ["23514", "ok"]


def test_membership_reparent_and_workspace_provenance_are_immutable(tenant: TenantFixture) -> None:
    for query, params in [
        (
            "UPDATE evidoc.memberships SET workspace_id=:other WHERE "
            "workspace_id=:w AND user_id=:u",
            {"other": tenant.spaces[2], "w": tenant.spaces[0], "u": tenant.actors[1].user_id},
        ),
        (
            "UPDATE evidoc.workspaces SET creation_key=:key WHERE id=:w",
            {"key": uuid4(), "w": tenant.spaces[0]},
        ),
    ]:
        with pytest.raises(DBAPIError) as e:
            tenant.sql(query, params)
        assert getattr(e.value.orig, "sqlstate", None) == "23514"
