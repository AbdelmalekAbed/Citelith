"""Real database gate: opt in explicitly; never silently replace it with SQLite/mocks."""

import json
import os
import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from evidoc.core.config import get_settings
from evidoc.persistence.database import create_database_engine, database_ready
from sqlalchemy import Engine, text
from sqlalchemy.exc import DBAPIError

pytestmark = pytest.mark.integration


@pytest.fixture
def database() -> Iterator[Engine]:
    if os.getenv("EVIDOC_RUN_DB_TESTS") != "1":
        pytest.skip("real Postgres required: set EVIDOC_RUN_DB_TESTS=1 after Compose/migrations")
    settings = get_settings()
    if os.getenv("EVIDOC_FOUNDATION_USE_FIXTURE") == "1":
        name = json.loads(Path(".cache/p1.2a/test-database.json").read_text())["database"]
        assert isinstance(name, str) and re.fullmatch(r"evidoc_test_[0-9a-f]{12}", name)
        assert settings.db_host in {"127.0.0.1", "localhost"}
        settings = settings.model_copy(update={"db_name": name, "environment": "test"})
    engine = create_database_engine(settings)
    try:
        yield engine
    finally:
        engine.dispose()


def test_runtime_identity_and_baseline(database: Engine) -> None:
    assert database_ready(database), "runtime-role or migrated-database readiness failed"
    with database.connect() as connection:
        role = (
            connection.execute(
                text(
                    "SELECT current_user AS identity, rolsuper, rolbypassrls, rolcreatedb, "
                    "rolcreaterole, rolreplication FROM pg_roles WHERE rolname = current_user"
                )
            )
            .mappings()
            .one()
        )
        assert role["identity"] == "evidoc_runtime"
        assert all(
            role[name] is False
            for name in (
                "rolsuper",
                "rolbypassrls",
                "rolcreatedb",
                "rolcreaterole",
                "rolreplication",
            )
        )
        assert (
            connection.execute(
                text("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
            ).scalar_one()
            == "0.8.7"
        )
        assert (
            connection.execute(
                text(
                    "SELECT tableowner FROM pg_tables WHERE schemaname = 'evidoc' "
                    "AND tablename = 'alembic_version'"
                )
            ).scalar_one()
            == "evidoc_owner"
        )


@pytest.mark.parametrize(
    "statement",
    [
        "SET ROLE evidoc_owner",
        "SET ROLE evidoc_migrator",
        "CREATE TABLE evidoc.forbidden_table (id integer)",
        "CREATE TABLE public.forbidden_table (id integer)",
        "CREATE TEMP TABLE forbidden_temp (id integer)",
        "TRUNCATE evidoc.alembic_version",
        "UPDATE evidoc.alembic_version SET version_num = 'forbidden'",
    ],
)
def test_runtime_cannot_escalate_or_write_schema(database: Engine, statement: str) -> None:
    with database.connect() as connection:
        transaction = connection.begin()
        try:
            with pytest.raises(DBAPIError) as error:
                connection.execute(text(statement))
            assert getattr(error.value.orig, "sqlstate", None) == "42501"
        finally:
            transaction.rollback()


def test_runtime_does_not_own_database_or_application_schema(database: Engine) -> None:
    with database.connect() as connection:
        assert (
            connection.execute(
                text(
                    "SELECT pg_get_userbyid(datdba) FROM pg_database "
                    "WHERE datname = current_database()"
                )
            ).scalar_one()
            == "evidoc_owner"
        )
        assert (
            connection.execute(
                text("SELECT pg_get_userbyid(nspowner) FROM pg_namespace WHERE nspname = 'evidoc'")
            ).scalar_one()
            == "evidoc_owner"
        )
        assert (
            connection.execute(
                text("SELECT has_database_privilege(current_user, current_database(), 'CREATE')")
            ).scalar_one()
            is False
        )
        for schema in ("evidoc", "public", "extensions"):
            assert (
                connection.execute(
                    text("SELECT has_schema_privilege(current_user, :schema, 'CREATE')"),
                    {"schema": schema},
                ).scalar_one()
                is False
            )
