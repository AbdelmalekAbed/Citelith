"""Provision local worker LOGIN and narrow NOLOGIN function owner."""

import os
import secrets
import stat
from pathlib import Path

import psycopg
from evidoc.core.config import get_settings
from psycopg import sql


def provision() -> None:
    settings = get_settings()
    path = Path(".secrets/embedding_worker_password")
    try:
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
            f.write(secrets.token_urlsafe(48))
    except FileExistsError:
        pass
    if (
        not stat.S_ISREG(path.lstat().st_mode)
        or path.stat().st_uid != os.getuid()
        or (stat.S_IMODE(path.stat().st_mode) & 0o077)
    ):
        raise RuntimeError("Worker password file must be owner-private")
    password = path.read_text().strip()
    if len(password) < 32:
        raise RuntimeError("Worker password is too short")
    with psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        dbname=settings.db_name,
        user="postgres",
        password=Path(".secrets/postgres_password").read_text().strip(),
    ) as admin:
        for role, login in (("evidoc_worker", True), ("evidoc_embedding_fn", False)):
            flags = admin.execute(
                "SELECT rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolreplication,"
                "rolbypassrls,rolinherit FROM pg_roles WHERE rolname=%s",
                (role,),
            ).fetchone()
            if flags is None:
                admin.execute(
                    sql.SQL(
                        "CREATE ROLE {} {} NOINHERIT NOSUPERUSER NOCREATEDB "
                        "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                    ).format(sql.Identifier(role), sql.SQL("LOGIN" if login else "NOLOGIN"))
                )
                if login:
                    admin.execute(
                        sql.SQL("ALTER ROLE evidoc_worker PASSWORD {}").format(
                            sql.Literal(password)
                        )
                    )
            elif flags != (login, False, False, False, False, False, False):
                raise RuntimeError("Unexpected existing role; no automatic repair")
            if admin.execute(
                "SELECT count(*) FROM pg_auth_members WHERE member=%s::regrole", (role,)
            ).fetchone() != (0,):
                raise RuntimeError("Unexpected worker or helper role membership")
        admin.execute("GRANT evidoc_embedding_fn TO evidoc_owner WITH INHERIT FALSE, SET TRUE")
        admin.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO evidoc_worker").format(
                sql.Identifier(settings.db_name)
            )
        )
    print("PASS: restricted worker and function owner provisioned")


if __name__ == "__main__":
    try:
        provision()
    except Exception as error:
        print("FAIL: embedding role provisioning; type=" + type(error).__name__)
        raise SystemExit(1) from None
