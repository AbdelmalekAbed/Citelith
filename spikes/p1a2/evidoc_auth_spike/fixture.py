"""Offline fixture provisioning only. Never import this module in the HTTP app."""

import argparse
import json
import os
import secrets
from pathlib import Path
from typing import cast

import psycopg
from evidoc.core.config import get_settings
from psycopg import sql
from sqlalchemy import URL, Table, create_engine, text

from evidoc_auth_spike.config import STATE, Fixture, load_fixture


def admin_url() -> URL:
    settings = get_settings()
    return URL.create(
        "postgresql+psycopg",
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
        username="postgres",
        password=Path(".secrets/postgres_password").read_text().strip(),
    )


def provision() -> None:
    if STATE.exists():
        raise SystemExit("Pending fixture exists; finish or clean it before provisioning")
    settings = get_settings()
    payload = {
        "host": settings.db_host,
        "port": settings.db_port,
        "database": settings.db_name,
        "schema": "evidoc_p1a2_" + secrets.token_hex(6),
        "identity_password": secrets.token_urlsafe(48),
        "business_password": secrets.token_urlsafe(48),
    }
    fixture = Fixture.model_validate(payload)
    os.umask(0o077)
    STATE.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with STATE.open("x") as handle:
        json.dump(payload, handle)
    url = admin_url()
    with psycopg.connect(
        host=url.host,
        port=url.port,
        dbname=url.database,
        user=url.username,
        password=url.password,
    ) as connection:
        connection.execute("SET log_statement = 'none'")
        connection.execute("SET log_min_error_statement = 'panic'")
        connection.execute("SET password_encryption = 'scram-sha-256'")
        flags = " NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT"
        connection.execute(
            sql.SQL("CREATE ROLE {} NOLOGIN" + flags).format(sql.Identifier(fixture.owner))
        )
        for role, password in (
            (fixture.identity, fixture.identity_password),
            (fixture.business, fixture.business_password),
        ):
            connection.execute(
                sql.SQL("CREATE ROLE {} LOGIN" + flags + " PASSWORD {}").format(
                    sql.Identifier(role), sql.Literal(password.get_secret_value())
                )
            )
            connection.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    sql.Identifier(fixture.database), sql.Identifier(role)
                )
            )
        connection.execute(
            sql.SQL("CREATE SCHEMA {} AUTHORIZATION {}").format(
                sql.Identifier(fixture.schema_name), sql.Identifier(fixture.owner)
            )
        )
    from evidoc_auth_spike.models import Base, User

    engine = create_engine(url, hide_parameters=True)
    try:
        with engine.begin() as c:
            c.execute(text(f"SET LOCAL ROLE {fixture.owner}"))
            c.execute(text(f"REVOKE ALL ON SCHEMA {fixture.schema_name} FROM PUBLIC"))
            c.execute(
                text(
                    f"ALTER DEFAULT PRIVILEGES IN SCHEMA {fixture.schema_name} "
                    "REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC"
                )
            )
            c.execute(
                text(
                    f"GRANT USAGE ON SCHEMA {fixture.schema_name} "
                    f"TO {fixture.identity}, {fixture.business}"
                )
            )
            Base.metadata.create_all(c, tables=[cast(Table, User.__table__)])
            c.execute(
                text(
                    f"GRANT SELECT, INSERT, UPDATE, DELETE ON {fixture.schema_name}.users "
                    f"TO {fixture.identity}"
                )
            )
        print("PASS: unique Stage A fixture provisioned; restricted roles; no app changes")
    finally:
        engine.dispose()


def provision_security() -> None:
    """Explicit second fixture migration; allowed only after the Stage A gate passes."""
    from evidoc_auth_spike.models import Base, Preauth, Probe, Session

    fixture = load_fixture()
    schema = fixture.schema_name
    engine = create_engine(admin_url(), hide_parameters=True)
    try:
        with engine.begin() as c:
            c.execute(text(f"SET LOCAL ROLE {fixture.owner}"))
            Base.metadata.create_all(
                c,
                tables=[
                    cast(Table, Session.__table__),
                    cast(Table, Preauth.__table__),
                    cast(Table, Probe.__table__),
                ],
            )
            c.execute(text(f"INSERT INTO {schema}.probe (id,counter) VALUES (1,0)"))
            c.execute(
                text(
                    f"GRANT SELECT,INSERT,UPDATE,DELETE ON {schema}.sessions,{schema}.preauth "
                    f"TO {fixture.identity}"
                )
            )
            c.execute(text(f"GRANT SELECT,UPDATE ON {schema}.probe TO {fixture.business}"))
            c.execute(
                text(
                    f"CREATE FUNCTION {schema}.session_valid(sid uuid, uid uuid) RETURNS boolean "
                    "LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$ "
                    f"SELECT EXISTS(SELECT 1 FROM {schema}.sessions s "
                    f"JOIN {schema}.users u ON u.id=s.user_id WHERE s.id=sid AND u.id=uid "
                    "AND NOT s.revoked AND s.expires_at>statement_timestamp() AND u.is_active) $$"
                )
            )
            c.execute(text(f"REVOKE ALL ON FUNCTION {schema}.session_valid(uuid,uuid) FROM PUBLIC"))
            c.execute(
                text(
                    f"GRANT EXECUTE ON FUNCTION {schema}.session_valid(uuid,uuid) "
                    f"TO {fixture.business}"
                )
            )
        print("PASS: explicit Stage B tables/validity predicate provisioned in test schema only")
    finally:
        engine.dispose()
    provision_lifecycle()


def provision_lifecycle() -> None:
    fixture = load_fixture()
    schema = fixture.schema_name
    engine = create_engine(admin_url(), hide_parameters=True)
    try:
        with engine.begin() as c:
            c.execute(text(f"SET LOCAL ROLE {fixture.owner}"))
            c.execute(
                text(
                    f"CREATE OR REPLACE FUNCTION {schema}.revoke_credentials() RETURNS trigger "
                    "LANGUAGE plpgsql SECURITY INVOKER SET search_path=pg_catalog,pg_temp AS $$ "
                    "BEGIN IF (OLD.is_active AND NOT NEW.is_active) OR "
                    "OLD.hashed_password IS DISTINCT FROM NEW.hashed_password THEN "
                    f"UPDATE {schema}.sessions SET revoked=true WHERE user_id=NEW.id; "
                    "END IF; RETURN NEW; END $$"
                )
            )
            c.execute(
                text(
                    f"GRANT EXECUTE ON FUNCTION {schema}.revoke_credentials() TO {fixture.identity}"
                )
            )
            c.execute(text(f"DROP TRIGGER IF EXISTS credential_change ON {schema}.users"))
            c.execute(
                text(
                    f"CREATE TRIGGER credential_change AFTER UPDATE OF is_active,hashed_password "
                    f"ON {schema}.users FOR EACH ROW EXECUTE FUNCTION {schema}.revoke_credentials()"
                )
            )
        print("PASS: disposable credential-change invalidation trigger installed")
    finally:
        engine.dispose()


def cleanup() -> None:
    fixture = load_fixture()
    engine = create_engine(admin_url(), hide_parameters=True)
    try:
        with engine.begin() as c:
            c.execute(
                text(f"DROP FUNCTION IF EXISTS {fixture.schema_name}.session_valid(uuid, uuid)")
            )
            for table in ("probe", "preauth", "sessions", "users"):
                c.execute(text(f"DROP TABLE IF EXISTS {fixture.schema_name}.{table}"))
            c.execute(text(f"DROP FUNCTION IF EXISTS {fixture.schema_name}.revoke_credentials()"))
            c.execute(text(f"DROP SCHEMA IF EXISTS {fixture.schema_name}"))
            for role in (fixture.identity, fixture.business):
                if c.execute(
                    text("SELECT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=:role)"),
                    {"role": role},
                ).scalar_one():
                    c.execute(text(f"REVOKE CONNECT ON DATABASE {fixture.database} FROM {role}"))
            for role in (fixture.identity, fixture.business, fixture.owner):
                c.execute(text(f"DROP ROLE IF EXISTS {role}"))
        STATE.unlink()
        print("PASS: only experiment objects/roles/private state removed; application preserved")
    finally:
        engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["provision", "security", "lifecycle", "cleanup"])
    args = parser.parse_args()
    try:
        {
            "provision": provision,
            "security": provision_security,
            "lifecycle": provision_lifecycle,
            "cleanup": cleanup,
        }[args.action]()
    except Exception as error:
        print("FAIL: fixture operation; type=" + type(error).__name__ + "; private state retained")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
