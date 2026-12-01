from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from evidoc.core.config import Settings

SCHEMA_REVISION = "0002_identity"


def create_database_engine(settings: Settings) -> Engine:
    return create_engine(
        settings.database_url,
        pool_size=2,
        max_overflow=0,
        pool_timeout=3,
        pool_pre_ping=True,
        hide_parameters=True,
        isolation_level="READ COMMITTED",
        connect_args={"connect_timeout": 3, "options": "-c statement_timeout=3000"},
    )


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
