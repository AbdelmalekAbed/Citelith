"""Offline role provisioning only. Bootstrap/migrator credentials never enter API code."""

from pathlib import Path

import psycopg
from evidoc.core.config import get_settings
from psycopg import sql


def main() -> None:
    settings = get_settings()
    identity_password = Path(".secrets/identity_password").read_text().strip()
    if len(identity_password) < 32:
        raise SystemExit("Initialize identity credentials first")
    with psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user="postgres",
        password=Path(".secrets/postgres_password").read_text().strip(),
    ) as connection:
        connection.execute("SET log_statement='none'")
        connection.execute("SET log_min_error_statement='panic'")
        connection.execute("SET password_encryption='scram-sha-256'")
        for role, login in (("evidoc_identity", True), ("evidoc_session_fn", False)):
            row = connection.execute(
                "SELECT rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolreplication,"
                "rolbypassrls,rolinherit FROM pg_roles WHERE rolname=%s",
                (role,),
            ).fetchone()
            if row is None:
                command = sql.SQL(
                    "CREATE ROLE {} "
                    + ("LOGIN" if login else "NOLOGIN")
                    + " NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                ).format(sql.Identifier(role))
                if login:
                    command += sql.SQL(" PASSWORD {}").format(sql.Literal(identity_password))
                connection.execute(command)
            elif row[0] != login or any(row[1:]):
                raise RuntimeError(
                    "Existing auth role has unexpected privileges; no repair attempted"
                )
        connection.execute("GRANT evidoc_session_fn TO evidoc_owner WITH INHERIT FALSE, SET TRUE")
        connection.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO evidoc_identity").format(
                sql.Identifier(settings.db_name)
            )
        )
    # Detect credential mismatch without rotating an existing role's password.
    with psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user="evidoc_identity",
        password=identity_password,
    ) as connection:
        assert connection.execute("SELECT current_user").fetchone() == ("evidoc_identity",)
    print("PASS: restricted identity/NOLOGIN helper roles provisioned; no password rotation")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("FAIL: offline auth-role provisioning; type=" + type(error).__name__)
        raise SystemExit(1) from None
