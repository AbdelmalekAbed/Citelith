"""Add only a generated secondary identity to the existing recorded private browser fixture."""

import json
import secrets
from pathlib import Path
from uuid import uuid4

from evidoc.auth.credentials import PASSWORD_HELPER
from evidoc.core.config import Settings
from sqlalchemy import URL, create_engine, text


def main() -> None:
    state = json.loads(Path(".cache/p1.2a/test-database.json").read_text())
    file = Path(".cache/p1.2b/browser-identity.json")
    fixture = json.loads(file.read_text())
    settings = Settings(environment="test", db_name=state["database"])
    if (
        not settings.db_name.startswith("evidoc_test_")
        or fixture["database"] != settings.db_name
        or "secondary" in fixture
    ):
        raise ValueError("Refusing non-fixture or existing secondary identity")
    uid = uuid4()
    password = secrets.token_urlsafe(32)
    email = "workspace-" + secrets.token_hex(6) + "@example.com"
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
        with engine.begin() as c:
            c.execute(
                text(
                    "INSERT INTO identity.users(id,email,hashed_password,"
                    "is_active,is_superuser,is_verified) VALUES (:id,:email,"
                    ":hash,true,false,true)"
                ),
                {"id": uid, "email": email, "hash": PASSWORD_HELPER.hash(password)},
            )
    finally:
        engine.dispose()
    fixture["secondary"] = {"user_id": str(uid), "email": email, "password": password}
    file.write_text(json.dumps(fixture))
    print("PASS: generated secondary non-admin created only in the recorded browser test database")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("FAIL: private workspace browser preparation; type=" + type(error).__name__)
        raise SystemExit(1) from None
