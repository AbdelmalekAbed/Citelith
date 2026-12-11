"""Read-only main-schema document role/RLS/ACL audit using restricted credentials."""

from evidoc.core.config import get_settings
from evidoc.persistence.database import SCHEMA_REVISION, create_database_engine, database_ready
from sqlalchemy import text


def main() -> None:
    engine = create_database_engine(get_settings())
    try:
        assert database_ready(engine)
        with engine.connect() as c:
            for table in ("documents", "document_versions", "document_operations"):
                row = c.execute(
                    text(
                        "SELECT relrowsecurity,relforcerowsecurity,pg_get_userbyid(relowner) "
                        "FROM pg_class WHERE oid=CAST(:t AS regclass)"
                    ),
                    {"t": "evidoc." + table},
                ).one()
                assert row == (True, True, "evidoc_owner")
                assert c.execute(text("SELECT count(*) FROM evidoc." + table)).scalar_one() == 0
                for privilege in ("DELETE", "TRUNCATE"):
                    assert (
                        c.execute(
                            text("SELECT has_table_privilege('evidoc_runtime',:t,:p)"),
                            {"t": "evidoc." + table, "p": privilege},
                        ).scalar_one()
                        is False
                    )
            assert not any(
                c.execute(
                    text(
                        "SELECT rolcanlogin,rolsuper,rolbypassrls,rolcreatedb,rolcreaterole,"
                        "rolinherit,rolreplication FROM pg_roles WHERE rolname='evidoc_cleanup_fn'"
                    )
                ).one()
            )
            assert (
                c.execute(
                    text("SELECT pg_has_role(current_user,'evidoc_cleanup_fn','MEMBER')")
                ).scalar_one()
                is False
            )
            assert (
                c.execute(
                    text("SELECT has_schema_privilege('evidoc_cleanup_fn','evidoc','CREATE')")
                ).scalar_one()
                is False
            )
            for function, owner in (
                ("document_write_ok", "evidoc_policy_fn"),
                ("logical_delete_document", "evidoc_cleanup_fn"),
            ):
                row = c.execute(
                    text(
                        "SELECT pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,NOT EXISTS("
                        "SELECT 1 FROM aclexplode(COALESCE(p.proacl,acldefault('f',p.proowner))) a "
                        "WHERE a.grantee=0 AND a.privilege_type='EXECUTE') FROM pg_proc p "
                        "JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname='evidoc' "
                        "AND p.proname=:fn"
                    ),
                    {"fn": function},
                ).one()
                assert row == (owner, True, ["search_path=pg_catalog, pg_temp"], True)
        print(
            f"PASS: main document schema{SCHEMA_REVISION}, restricted role, FORCE RLS, "
            "helper ACLs, no-context denial"
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("FAIL: document database audit; type=" + type(error).__name__)
        raise SystemExit(1) from None
