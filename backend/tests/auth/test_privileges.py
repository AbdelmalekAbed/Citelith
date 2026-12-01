from pathlib import Path

import pytest
from sqlalchemy import URL, create_engine, text
from sqlalchemy.exc import DBAPIError

from .support import Harness

pytestmark = [pytest.mark.integration, pytest.mark.auth_integration]


@pytest.mark.parametrize("identity", [True, False])
def test_integrated_runtime_role_restrictions(harness: Harness, identity: bool) -> None:
    engine = harness.identity if identity else harness.business
    statements = [
        "SET ROLE evidoc_owner",
        "SET ROLE evidoc_migrator",
        "SET ROLE evidoc_session_fn",
        "CREATE TABLE identity.forbidden(id int)",
        "CREATE TEMP TABLE forbidden(id int)",
        "TRUNCATE identity.users",
    ]
    statements += (
        ["SELECT * FROM evidoc.alembic_version"]
        if identity
        else [
            "SELECT * FROM identity.users",
            "SELECT * FROM identity.auth_sessions",
            "SELECT * FROM identity.preauth_sessions",
        ]
    )
    with engine.connect() as c:
        flags = c.execute(
            text(
                "SELECT "
                "current_user,rolsuper,rolcreatedb,rolcreaterole,"
                "rolbypassrls,rolreplication,rolinherit "
                "FROM pg_roles WHERE rolname=current_user"
            )
        ).one()
        assert flags[0] == ("evidoc_identity" if identity else "evidoc_runtime")
        assert all(flag is False for flag in flags[1:])
        c.rollback()
        for statement in statements:
            with pytest.raises(DBAPIError) as error:
                c.execute(text(statement))
            assert getattr(error.value.orig, "sqlstate", None) == "42501"
            c.rollback()


def test_integrated_helper_owner_and_column_grants(harness: Harness) -> None:
    with harness.business.connect() as c:
        function = c.execute(
            text(
                "SELECT pg_get_userbyid(p.proowner),p.prosecdef,p.proconfig,p.oid "
                "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
                "WHERE n.nspname='evidoc' AND p.proname='session_valid'"
            )
        ).one()
        assert function[0] == "evidoc_session_fn" and function[1] is True
        assert function[2] == ["search_path=pg_catalog, pg_temp"]
        # Name-to-regclass resolution itself needs schema USAGE; audit by catalog OID
        # so the business role retains its intended lack of identity schema access.
        relation_rows = c.execute(
            text(
                "SELECT c.relname,c.oid FROM pg_class c JOIN pg_namespace n ON "
                "n.oid=c.relnamespace "
                "WHERE n.nspname='identity' AND c.relname IN ('users','auth_sessions')"
            )
        ).all()
        relations = {str(row[0]): int(row[1]) for row in relation_rows}
        for column in ("hashed_password",):
            assert (
                c.execute(
                    text(
                        "SELECT has_column_privilege('evidoc_session_fn',CAST(:relation AS "
                        "oid),:column,'SELECT')"
                    ),
                    {"column": column, "relation": relations["users"]},
                ).scalar_one()
                is False
            )
        for column in ("token_hash", "csrf_hash"):
            assert (
                c.execute(
                    text(
                        "SELECT has_column_privilege('evidoc_session_fn',CAST(:relation AS "
                        "oid),:column,'SELECT')"
                    ),
                    {"column": column, "relation": relations["auth_sessions"]},
                ).scalar_one()
                is False
            )
        assert (
            c.execute(
                text("SELECT has_schema_privilege('evidoc_session_fn','evidoc','CREATE')")
            ).scalar_one()
            is False
        )
        assert (
            c.execute(
                text("SELECT rolcanlogin FROM pg_roles WHERE rolname='evidoc_session_fn'")
            ).scalar_one()
            is False
        )
        assert (
            c.execute(
                text(
                    "SELECT has_function_privilege('evidoc_identity',CAST(:function AS "
                    "oid),'EXECUTE')"
                ),
                {"function": function[3]},
            ).scalar_one()
            is False
        )
        assert (
            c.execute(
                text("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname='identity'")
            ).scalar_one()
            == "evidoc_owner"
        )


def test_integrated_helper_cannot_read_hash_columns_or_create(harness: Harness) -> None:
    settings = harness.settings
    engine = create_engine(
        URL.create(
            "postgresql+psycopg",
            username="evidoc_migrator",
            password=Path(".secrets/migrator_password").read_text().strip(),
            host=settings.db_host,
            port=settings.db_port,
            database=settings.db_name,
        ),
        hide_parameters=True,
    )
    try:
        with engine.connect() as c:
            for statement in (
                "SELECT hashed_password FROM identity.users",
                "SELECT token_hash FROM identity.auth_sessions",
                "CREATE TABLE evidoc.forbidden(id int)",
            ):
                c.execute(text("SET LOCAL ROLE evidoc_owner"))
                c.execute(text("SET LOCAL ROLE evidoc_session_fn"))
                with pytest.raises(DBAPIError) as error:
                    c.execute(text(statement))
                assert getattr(error.value.orig, "sqlstate", None) == "42501"
                c.rollback()
    finally:
        engine.dispose()
