"""Offline non-owner cleanup identity; no new LOGIN or API credential."""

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
        flags = c.execute(
            "SELECT rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolreplication,"
            "rolbypassrls,rolinherit FROM pg_roles WHERE rolname='evidoc_cleanup_fn'"
        ).fetchone()
        if flags is None:
            c.execute(
                "CREATE ROLE evidoc_cleanup_fn NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB "
                "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
            )
        elif any(flags):
            raise RuntimeError("Unexpected cleanup role; no automatic repair")
        c.execute("GRANT evidoc_cleanup_fn TO evidoc_owner WITH INHERIT FALSE, SET TRUE")
    print("PASS: offline restricted NOLOGIN cleanup role; no runtime membership or credential")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("FAIL: document role provisioning; type=" + type(error).__name__)
        raise SystemExit(1) from None
