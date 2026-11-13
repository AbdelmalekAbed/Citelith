"""Probe restart persistence; manual phases need no Docker access from Python."""

import argparse
import json
import os
import re
import secrets
import subprocess
from pathlib import Path

from evidoc.core.config import get_settings
from evidoc.persistence.database import create_database_engine, database_ready
from sqlalchemy import URL, create_engine, text
from sqlalchemy.pool import NullPool

STATE = Path(".cache/p11-persistence-probe.json")


def read_probe() -> tuple[str, str, str]:
    payload: object = json.loads(STATE.read_text())
    if isinstance(payload, dict):
        schema = payload.get("schema")
        marker = payload.get("marker")
        started = payload.get("started")
        if (
            isinstance(schema, str)
            and re.fullmatch(r"evidoc_p11_probe_[0-9a-f]{12}", schema)
            and isinstance(marker, str)
            and re.fullmatch(r"[0-9a-f]{32}", marker)
            and isinstance(started, str)
            and started
        ):
            return schema, marker, started
    raise SystemExit("FAIL: invalid persistence probe state; no database objects changed")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    phases = parser.add_mutually_exclusive_group()
    phases.add_argument("--prepare", action="store_true", help="save a probe for manual restart")
    phases.add_argument("--verify", action="store_true", help="verify/clean the saved probe")
    args = parser.parse_args()
    if args.prepare and STATE.exists():
        raise SystemExit("FAIL: pending probe exists; verify it before preparing another")
    if args.verify:
        schema, marker, started = read_probe()
    else:
        schema = "evidoc_p11_probe_" + secrets.token_hex(6)
        marker = secrets.token_hex(16)
        started = ""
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
    cleanup = False
    try:
        if not args.verify:
            with engine.begin() as connection:
                connection.execute(text("SET LOCAL ROLE evidoc_owner"))
                # Fixed prefix + local hex only; never interpolate arbitrary input.
                connection.execute(text(f"CREATE SCHEMA {schema} AUTHORIZATION evidoc_owner"))
                connection.execute(text(f"CREATE TABLE {schema}.marker (value text NOT NULL)"))
                connection.execute(
                    text(f"INSERT INTO {schema}.marker VALUES (:value)"), {"value": marker}
                )
                started = str(
                    connection.execute(text("SELECT pg_postmaster_start_time()")).scalar_one()
                )
            cleanup = True
            if args.prepare:
                os.umask(0o077)
                STATE.parent.mkdir(mode=0o700, exist_ok=True)
                with STATE.open("x") as handle:
                    json.dump({"schema": schema, "marker": marker, "started": started}, handle)
                cleanup = False
                print("PASS: isolated marker committed; awaiting manual PostgreSQL restart")
                return
            subprocess.run(["docker", "compose", "restart", "postgres"], check=True, timeout=45)
            subprocess.run(["docker", "compose", "up", "-d", "--wait"], check=True, timeout=60)
        with engine.connect() as connection:
            connection.execute(text("SET LOCAL ROLE evidoc_owner"))
            actual: object = connection.execute(
                text(f"SELECT value FROM {schema}.marker")
            ).scalar_one()
            current_start = str(
                connection.execute(text("SELECT pg_postmaster_start_time()")).scalar_one()
            )
            if actual != marker or current_start == started:
                raise SystemExit("FAIL: marker mismatch or no PostgreSQL restart observed")
        runtime = create_database_engine(settings)
        try:
            if not database_ready(runtime):
                raise SystemExit("FAIL: runtime readiness did not recover")
        finally:
            runtime.dispose()
        cleanup = True
        print("PASS: PostgreSQL restart observed; marker persisted; runtime readiness recovered")
    finally:
        try:
            if cleanup:
                with engine.begin() as connection:
                    connection.execute(text("SET LOCAL ROLE evidoc_owner"))
                    connection.execute(text(f"DROP TABLE {schema}.marker"))
                    connection.execute(text(f"DROP SCHEMA {schema}"))
                if args.verify:
                    STATE.unlink()
        finally:
            engine.dispose()


if __name__ == "__main__":
    main()
