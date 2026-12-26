"""Read-only indexing catalog/privilege audit using the actual runtime identity."""

from evidoc.core.config import get_settings
from evidoc.persistence.database import SCHEMA_REVISION, create_database_engine, database_ready
from sqlalchemy import text


def main() -> None:
    engine = create_database_engine(get_settings())
    try:
        assert database_ready(engine)
        with engine.connect() as c:
            for table in ("index_runs", "chunks"):
                relation = "evidoc." + table
                assert c.execute(
                    text(
                        "SELECT relrowsecurity,relforcerowsecurity,pg_get_userbyid(relowner) "
                        "FROM pg_class WHERE oid=CAST(:t AS regclass)"
                    ),
                    {"t": relation},
                ).one() == (True, True, "evidoc_owner")
                assert c.execute(text("SELECT count(*) FROM " + relation)).scalar_one() == 0
                for privilege in ("DELETE", "TRUNCATE"):
                    assert not c.execute(
                        text("SELECT has_table_privilege(current_user,:t,:p)"),
                        {"t": relation, "p": privilege},
                    ).scalar_one()
            for function, owner, security_definer, runtime in (
                ("index_source_live", "evidoc_owner", False, True),
                ("index_capacity", "evidoc_cleanup_fn", True, False),
                ("index_replace", "evidoc_cleanup_fn", True, False),
                ("index_transition", "evidoc_owner", False, False),
                ("index_complete", "evidoc_owner", False, False),
            ):
                assert c.execute(
                    text(
                        "SELECT pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,"
                        "has_function_privilege(current_user,p.oid,'EXECUTE'),NOT EXISTS("
                        "SELECT 1 FROM aclexplode(COALESCE(p.proacl,acldefault('f',p.proowner))) a "
                        "WHERE a.grantee=0 AND a.privilege_type='EXECUTE') "
                        "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
                        "WHERE n.nspname='evidoc' AND p.proname=:fn"
                    ),
                    {"fn": function},
                ).one() == (
                    owner,
                    security_definer,
                    ["search_path=pg_catalog, pg_temp"],
                    runtime,
                    True,
                )
            for table, columns in (
                ("chunks", ("body", "terms", "sha256", "start_offset", "end_offset")),
                ("index_runs", ("input_sha", "output_sha")),
            ):
                for column in columns:
                    assert not c.execute(
                        text("SELECT has_column_privilege('evidoc_cleanup_fn',:t,:c,'SELECT')"),
                        {"t": "evidoc." + table, "c": column},
                    ).scalar_one()
            assert (
                c.execute(
                    text(
                        "SELECT count(*) FROM pg_indexes WHERE schemaname='evidoc' "
                        "AND tablename='chunks' AND indexname='ix_chunks_terms' "
                        "AND indexdef LIKE '%USING gin (terms)%'"
                    )
                ).scalar_one()
                == 1
            )
            assert (
                c.execute(
                    text(
                        "SELECT count(*) FROM information_schema.columns "
                        "WHERE table_schema='evidoc' "
                        "AND table_name='chunks' AND column_name IN ('terms','payload_bytes') "
                        "AND is_generated='ALWAYS'"
                    )
                ).scalar_one()
                == 2
            )
            assert not c.execute(
                text("SELECT pg_has_role(current_user,'evidoc_cleanup_fn','MEMBER')")
            ).scalar_one()
        print(
            f"PASS: indexing {SCHEMA_REVISION}; actual runtime, FORCE RLS, fixed-path "
            "helper ACLs, GIN and generated terms/accounting, no cleanup payload SELECT "
            "or role membership, no-context denial"
        )
    finally:
        engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("FAIL: indexing database audit; type=" + type(error).__name__)
        raise SystemExit(1) from None
