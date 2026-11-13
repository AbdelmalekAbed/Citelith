from pathlib import Path

from alembic import context
from evidoc.core.config import get_settings
from sqlalchemy import URL, create_engine, pool, text


def run_migrations() -> None:
    if context.is_offline_mode():
        raise RuntimeError("Offline migration is not supported; use the configured local database")
    settings = get_settings()
    password = Path(".secrets/migrator_password").read_text().strip()
    if len(password) < 32:
        raise RuntimeError("Initialize local migration credentials first")
    url = URL.create(
        "postgresql+psycopg",
        username="evidoc_migrator",
        password=password,
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
    )
    engine = create_engine(url, poolclass=pool.NullPool, hide_parameters=True)
    try:
        with engine.connect() as connection:
            connection.execute(text("SET ROLE evidoc_owner"))
            connection.commit()
            context.configure(connection=connection, version_table_schema="evidoc")
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


run_migrations()
