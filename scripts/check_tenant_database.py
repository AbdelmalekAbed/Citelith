"""Read-only actual main-database tenant ownership, forced RLS and runtime/helper audit."""

import json

from evidoc.core.config import get_settings
from evidoc.persistence.database import SCHEMA_REVISION, create_database_engine, database_ready
from sqlalchemy import text


def main() -> None:
    engine = create_database_engine(get_settings())
    try:
        assert database_ready(engine)
        with engine.connect() as c:
            tables = c.execute(
                text(
                    "SELECT c.relname,c.relrowsecurity,c.relforcerowsecurity,"
                    "pg_get_userbyid(c.relowner) FROM pg_class c JOIN "
                    "pg_namespace n ON n.oid=c.relnamespace WHERE "
                    "n.nspname='evidoc' AND c.relname IN ('workspaces',"
                    "'memberships')"
                )
            ).all()
            assert len(tables) == 2 and all(
                r[1] and r[2] and r[3] == "evidoc_owner" for r in tables
            )
            flags = c.execute(
                text(
                    "SELECT rolcanlogin,rolsuper,rolbypassrls,rolcreatedb,"
                    "rolcreaterole,rolinherit,rolreplication FROM pg_roles WHERE "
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
                    text("SELECT pg_has_role('evidoc_runtime','evidoc_policy_fn','MEMBER')")
                ).scalar_one()
                is False
            )
            fns = c.execute(
                text(
                    "SELECT pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,"
                    "NOT EXISTS(SELECT 1 FROM aclexplode(COALESCE(p.proacl,"
                    "acldefault('f',p.proowner))) a WHERE a.grantee=0 AND "
                    "a.privilege_type='EXECUTE') FROM pg_proc p JOIN "
                    "pg_namespace n ON n.oid=p.pronamespace WHERE "
                    "n.nspname='evidoc' AND p.proname IN ('membership_ok',"
                    "'initial_owner_allowed','require_workspace_owner')"
                )
            ).all()
            assert len(fns) == 3 and all(
                r[0] == "evidoc_policy_fn"
                and r[1]
                and r[2] == ["search_path=pg_catalog, pg_temp"]
                and r[3]
                for r in fns
            )
            for table in ("workspaces", "memberships"):
                assert c.execute(text("SELECT count(*) FROM evidoc." + table)).scalar_one() == 0
                for privilege in ("UPDATE", "DELETE", "TRUNCATE"):
                    assert (
                        c.execute(
                            text("SELECT has_table_privilege('evidoc_runtime',:table,:privilege)"),
                            {"table": "evidoc." + table, "privilege": privilege},
                        ).scalar_one()
                        is False
                    )
        print(
            json.dumps(
                {
                    "revision": SCHEMA_REVISION,
                    "forced_rls_owner": "PASS",
                    "no_context_denial": "PASS",
                    "runtime_dml_restrictions": "PASS",
                    "policy_helper_flags_acl_path": "PASS",
                },
                sort_keys=True,
            )
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("FAIL: read-only tenant audit; type=" + type(error).__name__)
        raise SystemExit(1) from None
