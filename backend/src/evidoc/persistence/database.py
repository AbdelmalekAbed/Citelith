from typing import cast

import psycopg
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.pool import ConnectionPoolEntry, PoolResetState

from evidoc.core.config import Settings

SCHEMA_REVISION = "0010_semantic_visibility"


def create_database_engine(settings: Settings, *, pool_size: int = 2) -> Engine:
    engine = create_engine(
        settings.database_url,
        pool_size=pool_size,
        max_overflow=0,
        pool_timeout=3,
        pool_pre_ping=True,
        hide_parameters=True,
        isolation_level="READ COMMITTED",
        connect_args={"connect_timeout": 3, "options": "-c statement_timeout=3000"},
    )

    event.listen(engine, "reset", reset_business_connection)
    return engine


def clear_session_context(connection: psycopg.Connection[tuple[object, ...]]) -> None:
    connection.rollback()
    previous = connection.autocommit
    connection.autocommit = True
    try:
        with connection.cursor() as cursor:
            cursor.execute("RESET ROLE")
            cursor.execute("RESET ALL")
            cursor.execute("SET statement_timeout='3000'")
            cursor.execute("SET default_transaction_isolation='read committed'")
    finally:
        connection.autocommit = previous


def reset_business_connection(
    raw: object, record: ConnectionPoolEntry, state: PoolResetState
) -> None:
    if state.terminate_only:
        return
    try:
        clear_session_context(cast(psycopg.Connection[tuple[object, ...]], raw))
    except Exception:
        record.invalidate()
        raise RuntimeError("Business connection context reset failed") from None


def database_ready(engine: Engine) -> bool:
    try:
        with engine.connect() as connection:
            identity: object = connection.execute(
                text(
                    "SELECT current_user = 'evidoc_runtime' AND NOT rolsuper "
                    "AND NOT rolbypassrls AND NOT rolcreatedb AND NOT rolcreaterole "
                    "AND NOT pg_has_role(current_user, 'evidoc_owner', 'MEMBER') "
                    "FROM pg_roles WHERE rolname = current_user"
                )
            ).scalar_one()
            revision: object = connection.execute(
                text("SELECT version_num FROM evidoc.alembic_version")
            ).scalar_one()
            return identity is True and revision == SCHEMA_REVISION
    except SQLAlchemyError:
        return False
