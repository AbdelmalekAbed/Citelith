"""Guarded disposable database fixture: never reset or delete the application database."""

import argparse
import json
import os
import re
import secrets
import subprocess
import sys
from pathlib import Path

import psycopg
from evidoc.core.config import get_settings
from psycopg import sql

STATE = Path(".cache/p1.2a/test-database.json")


def recorded_database() -> str:
    if STATE.is_symlink() or not STATE.is_file():
        raise ValueError("Missing regular fixture record")
    data = json.loads(STATE.read_text())
    if not isinstance(data, dict) or set(data) != {"database"}:
        raise ValueError("Invalid fixture record")
    name = data["database"]
    if not isinstance(name, str) or not re.fullmatch(r"evidoc_test_[0-9a-f]{12}", name):
        raise ValueError("Refusing a non-fixture database name")
    if (
        os.environ.get("EVIDOC_DB_NAME", name) != name
        or os.environ.get("EVIDOC_ENVIRONMENT", "test") != "test"
    ):
        raise ValueError("Conflicting fixture overrides")
    return name


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create", "drop"])
    args = parser.parse_args()
    settings = get_settings()
    if (
        settings.db_name != "evidoc"
        or settings.environment != "local"
        or settings.db_host not in {"127.0.0.1", "localhost"}
        or settings.db_port != 55432
        or any(
            k.lower() in {"evidoc_db_name", "evidoc_environment", "pgdatabase", "pgservice"}
            for k in os.environ
        )
    ):
        raise RuntimeError("Test provisioning requires the unchanged local application connection")
    if args.action == "create":
        name = "evidoc_test_" + secrets.token_hex(6)
        os.umask(0o077)
        STATE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with STATE.open("x") as handle:
            json.dump({"database": name}, handle)
    else:
        name = recorded_database()

    def connect(
        database: str, *, autocommit: bool = False
    ) -> psycopg.Connection[tuple[object, ...]]:
        return psycopg.connect(
            host=settings.db_host,
            port=settings.db_port,
            user="postgres",
            password=Path(".secrets/postgres_password").read_text().strip(),
            dbname=database,
            autocommit=autocommit,
        )

    with connect("postgres", autocommit=True) as connection:
        if args.action == "drop":
            browser_state = Path(".cache/p1.2b/browser-identity.json")
            if browser_state.exists():
                browser: object = json.loads(browser_state.read_text())
                if not isinstance(browser, dict) or browser.get("database") != name:
                    raise RuntimeError("Browser fixture mismatch; no database/state removal")
            owner = connection.execute(
                "SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname=%s", (name,)
            ).fetchone()
            if owner != ("evidoc_owner",):
                raise RuntimeError("Fixture database ownership mismatch; no drop performed")
            connection.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))
            browser_state.unlink(missing_ok=True)
            STATE.unlink()
            print("PASS: only recorded disposable auth test database removed")
            return
        connection.execute(
            sql.SQL("CREATE DATABASE {} OWNER evidoc_owner").format(sql.Identifier(name))
        )
    with connect(name) as connection:
        connection.execute(
            sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(name))
        )
        connection.execute(
            sql.SQL(
                "GRANT CONNECT ON DATABASE {} TO "
                "evidoc_migrator,evidoc_runtime,evidoc_identity,evidoc_worker"
            ).format(sql.Identifier(name))
        )
        connection.execute("REVOKE ALL ON SCHEMA public FROM PUBLIC")
        connection.execute("CREATE SCHEMA evidoc AUTHORIZATION evidoc_owner")
        connection.execute("CREATE SCHEMA extensions AUTHORIZATION evidoc_owner")
        connection.execute("CREATE EXTENSION vector WITH SCHEMA extensions")
        connection.execute("GRANT USAGE ON SCHEMA evidoc,extensions TO evidoc_runtime")
        connection.execute(
            "ALTER DEFAULT PRIVILEGES FOR ROLE evidoc_owner IN SCHEMA evidoc "
            "REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC"
        )
    env = {**os.environ, "EVIDOC_ENVIRONMENT": "test", "EVIDOC_DB_NAME": name}
    for arguments in (["upgrade", "head"], ["downgrade", "0001_foundation"], ["upgrade", "head"]):
        subprocess.run(
            [sys.executable, "-m", "alembic", *arguments], env=env, check=True, timeout=60
        )
    with connect(name) as connection:
        connection.execute("SET LOCAL ROLE evidoc_owner")
        connection.execute(
            "CREATE TABLE evidoc.auth_test_probe(id integer PRIMARY KEY,counter integer NOT NULL)"
        )
        connection.execute("INSERT INTO evidoc.auth_test_probe VALUES (1,0)")
        connection.execute("GRANT SELECT,UPDATE ON evidoc.auth_test_probe TO evidoc_runtime")
    print(
        "PASS: disposable database migrated; empty downgrade/re-upgrade verified; "
        "no app rows changed"
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(
            "FAIL: auth test database operation; type=" + type(error).__name__ + "; state retained"
        )
        raise SystemExit(1) from None
