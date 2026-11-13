"""Local Compose restart/persistence probe in its own transactionally cleaned schema."""

import secrets
import subprocess
from pathlib import Path

from evidoc.core.config import get_settings
from evidoc.persistence.database import create_database_engine, database_ready
from sqlalchemy import URL, create_engine, text
from sqlalchemy.pool import NullPool

settings = get_settings()
url = URL.create(
    "postgresql+psycopg",
    username="evidoc_migrator",
    password=Path(".secrets/migrator_password").read_text().strip(),
    host=settings.db_host,
    port=settings.db_port,
    database=settings.db_name,
)
engine = create_engine(url, poolclass=NullPool, hide_parameters=True)
marker = secrets.token_hex(16)
schema = "evidoc_p11_probe_" + secrets.token_hex(6)
created = False
try:
    with engine.begin() as connection:
        connection.execute(text("SET LOCAL ROLE evidoc_owner"))
        # Schema is generated locally from a fixed prefix + hex, never client input.
        connection.execute(text(f"CREATE SCHEMA {schema} AUTHORIZATION evidoc_owner"))
        connection.execute(text(f"CREATE TABLE {schema}.marker (value text NOT NULL)"))
        connection.execute(text(f"INSERT INTO {schema}.marker VALUES (:value)"), {"value": marker})
    created = True
    subprocess.run(["docker", "compose", "restart", "postgres"], check=True, timeout=45)
    subprocess.run(["docker", "compose", "up", "-d", "--wait"], check=True, timeout=60)
    with engine.connect() as connection:
        connection.execute(text("SET LOCAL ROLE evidoc_owner"))
        assert connection.execute(text(f"SELECT value FROM {schema}.marker")).scalar_one() == marker
    runtime = create_database_engine(settings)
    try:
        assert database_ready(runtime)
    finally:
        runtime.dispose()
    print("PASS: persisted marker survived restart; runtime readiness recovered")
finally:
    try:
        if created:
            with engine.begin() as connection:
                connection.execute(text("SET LOCAL ROLE evidoc_owner"))
                connection.execute(text(f"DROP TABLE {schema}.marker"))
                connection.execute(text(f"DROP SCHEMA {schema}"))
    finally:
        engine.dispose()
