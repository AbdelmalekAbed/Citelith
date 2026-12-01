"""Expire/revoke only the private browser fixture's sessions in its recorded test database."""

import argparse
import json
from pathlib import Path
from uuid import UUID

from evidoc.core.config import Settings
from sqlalchemy import URL, create_engine, text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["expire", "revoke"])
    args = parser.parse_args()
    state = json.loads(Path(".cache/p1.2a/test-database.json").read_text())
    fixture = json.loads(Path(".cache/p1.2b/browser-identity.json").read_text())
    settings = Settings(environment="test", db_name=state["database"])
    if not settings.db_name.startswith("evidoc_test_") or fixture["database"] != settings.db_name:
        raise ValueError("Refusing non-fixture browser control")
    engine = create_engine(
        URL.create(
            "postgresql+psycopg",
            username="evidoc_identity",
            password=Path(".secrets/identity_password").read_text().strip(),
            host=settings.db_host,
            port=settings.db_port,
            database=settings.db_name,
        ),
        hide_parameters=True,
    )
    try:
        with engine.begin() as connection:
            assignment = (
                "expires_at=statement_timestamp()-interval '1 second'"
                if args.action == "expire"
                else "revoked_at=statement_timestamp()"
            )
            connection.execute(
                text("UPDATE identity.auth_sessions SET " + assignment + " WHERE user_id=:user"),
                {"user": UUID(fixture["user_id"])},
            )
    finally:
        engine.dispose()
    print("PASS: only recorded isolated browser identity sessions changed")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("FAIL: isolated browser fixture control; type=" + type(error).__name__)
        raise SystemExit(1) from None
