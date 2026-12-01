"""Offline NOLOGIN policy helper provisioning; never loaded by the API."""

from pathlib import Path

import psycopg
from evidoc.core.config import get_settings


def main() -> None:
    settings = get_settings()
    with psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user="postgres",
        password=Path(".secrets/postgres_password").read_text().strip(),
    ) as c:
        row = c.execute(
            "SELECT rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolreplication,"
            "rolbypassrls,rolinherit FROM pg_roles WHERE rolname='evidoc_policy_fn'"
        ).fetchone()
        if row is None:
            c.execute(
                "CREATE ROLE evidoc_policy_fn NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
        elif any(row):
            raise RuntimeError("Unexpected existing policy role; no repair attempted")
        c.execute("GRANT evidoc_policy_fn TO evidoc_owner WITH INHERIT FALSE, SET TRUE")
    print("PASS: restricted NOLOGIN policy helper provisioned; no credentials created")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("FAIL: offline tenant provisioning; type=" + type(error).__name__)
        raise SystemExit(1) from None
