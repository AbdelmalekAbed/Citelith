"""Read-only integrated authentication/role audit against the configured database."""

import json

import anyio
from evidoc.auth.service import AuthResources
from evidoc.core.config import get_settings
from evidoc.persistence.database import SCHEMA_REVISION, create_database_engine, database_ready
from sqlalchemy import text


async def main() -> None:
    settings = get_settings()
    business = create_database_engine(settings)
    auth = await AuthResources.create(settings, business)
    try:
        assert database_ready(business) and await auth.ready()
        with business.connect() as c:
            postgres = c.execute(text("SHOW server_version")).scalar_one()
            vector = c.execute(
                text("SELECT extversion FROM pg_extension WHERE extname='vector'")
            ).scalar_one()
            owner = c.execute(
                text(
                    "SELECT pg_get_userbyid(datdba) FROM pg_database "
                    "WHERE datname=current_database()"
                )
            ).scalar_one()
            assert owner == "evidoc_owner"
            schemas = c.execute(
                text(
                    "SELECT nspname,pg_get_userbyid(nspowner) FROM pg_namespace "
                    "WHERE nspname IN ('evidoc','identity') ORDER BY nspname"
                )
            ).all()
            assert [tuple(row) for row in schemas] == [
                ("evidoc", "evidoc_owner"),
                ("identity", "evidoc_owner"),
            ]
            roles = c.execute(
                text(
                    "SELECT rolname,rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,"
                    "rolbypassrls,rolreplication,rolinherit FROM pg_roles "
                    "WHERE rolname IN ('evidoc_identity','evidoc_runtime','evidoc_session_fn')"
                )
            ).all()
            assert len(roles) == 3
            for role in roles:
                assert role[1] is (role[0] != "evidoc_session_fn")
                assert all(flag is False for flag in role[2:])
                for privilege in ("CREATE", "TEMP"):
                    assert (
                        c.execute(
                            text(
                                "SELECT has_database_privilege(:role,current_database(),:privilege)"
                            ),
                            {"role": role[0], "privilege": privilege},
                        ).scalar_one()
                        is False
                    )
                for schema in ("evidoc", "identity"):
                    assert (
                        c.execute(
                            text("SELECT has_schema_privilege(:role,:schema,'CREATE')"),
                            {"role": role[0], "schema": schema},
                        ).scalar_one()
                        is False
                    )
                for target in ("evidoc_owner", "evidoc_migrator", "evidoc_session_fn"):
                    if role[0] != target:
                        assert (
                            c.execute(
                                text("SELECT pg_has_role(:role,:target,'MEMBER')"),
                                {"role": role[0], "target": target},
                            ).scalar_one()
                            is False
                        )
            function = c.execute(
                text(
                    "SELECT pg_get_userbyid(proowner),prosecdef,proconfig,oid "
                    "FROM pg_proc WHERE oid='evidoc.session_valid(uuid,uuid)'::regprocedure"
                )
            ).one()
            assert function[0:3] == ("evidoc_session_fn", True, ["search_path=pg_catalog, pg_temp"])
            assert (
                c.execute(
                    text(
                        "SELECT NOT EXISTS(SELECT 1 FROM pg_proc p,"
                        "aclexplode(COALESCE(p.proacl,acldefault('f',p.proowner))) a "
                        "WHERE p.oid=:oid AND a.grantee=0 AND a.privilege_type='EXECUTE')"
                    ),
                    {"oid": function[3]},
                ).scalar_one()
                is True
            )
            for table, column in (
                ("users", "hashed_password"),
                ("auth_sessions", "token_hash"),
                ("auth_sessions", "csrf_hash"),
            ):
                relation = c.execute(
                    text(
                        "SELECT c.oid FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                        "WHERE n.nspname='identity' AND c.relname=:table"
                    ),
                    {"table": table},
                ).scalar_one()
                for reader_role in ("evidoc_runtime", "evidoc_session_fn"):
                    assert (
                        c.execute(
                            text(
                                "SELECT has_column_privilege(:role,CAST(:oid AS oid),"
                                ":column,'SELECT')"
                            ),
                            {"role": reader_role, "oid": relation, "column": column},
                        ).scalar_one()
                        is False
                    )
        print(
            json.dumps(
                {
                    "postgresql": postgres,
                    "pgvector": vector,
                    "revision": SCHEMA_REVISION,
                    "business_runtime": "PASS",
                    "identity_runtime": "PASS",
                    "schema_database_owner": owner,
                    "helper_owner_acl_search_path": "PASS",
                    "sensitive_column_restrictions": "PASS",
                },
                sort_keys=True,
            )
        )
    finally:
        await auth.close()
        business.dispose()


if __name__ == "__main__":
    try:
        anyio.run(main)
    except Exception as error:
        print("FAIL: read-only auth database audit; type=" + type(error).__name__)
        raise SystemExit(1) from None
