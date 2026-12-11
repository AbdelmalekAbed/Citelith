"""Exercise the real guarded development CLI through a private PTY in the recorded test DB."""

import json
import os
import pty
import secrets
import select
import subprocess
import sys
import time
from pathlib import Path

from evidoc.core.config import Settings
from sqlalchemy import URL, create_engine, text

STATE = Path(".cache/p1.2a/test-database.json")
OUTPUT = Path(".cache/p1.2b/browser-identity.json")


def main() -> None:
    data: object = json.loads(STATE.read_text())
    if not isinstance(data, dict) or not isinstance(data.get("database"), str):
        raise ValueError("Invalid recorded fixture")
    settings = Settings(environment="test", db_name=data["database"])
    if not settings.db_name.startswith("evidoc_test_"):
        raise ValueError("Refusing main database")
    email, password = "browser-" + secrets.token_hex(6) + "@example.com", secrets.token_urlsafe(32)
    os.umask(0o077)
    OUTPUT.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if OUTPUT.exists():
        raise ValueError("Pending browser fixture retained; no overwrite")
    master, slave = pty.openpty()
    env = {
        **os.environ,
        "EVIDOC_ENVIRONMENT": "test",
        "EVIDOC_DB_NAME": settings.db_name,
        "EVIDOC_AUTH_ORIGIN": "http://127.0.0.1:15173",
        "EVIDOC_AUTH_ALLOW_HTTP_LOOPBACK": "true",
    }
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "evidoc.auth.manage",
            "create-development-user",
            "--email",
            email,
            "--confirm-local",
        ],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        env=env,
        start_new_session=True,
    )
    os.close(slave)
    buffer = b""
    try:
        for prompt in (b"Development password (not displayed): ", b"Confirm password: "):
            deadline = time.monotonic() + 15
            while prompt not in buffer:
                if time.monotonic() > deadline:
                    raise TimeoutError("Interactive CLI prompt unavailable")
                if select.select([master], [], [], 0.1)[0]:
                    buffer += os.read(master, 4096)
            buffer = buffer.split(prompt, 1)[1]
            os.write(master, (password + "\n").encode())
        if process.wait(timeout=20) != 0:
            raise RuntimeError("Interactive CLI failed; captured output withheld")
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)
        os.close(master)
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
        with engine.connect() as connection:
            row = connection.execute(
                text(
                    "SELECT id,is_active,is_superuser,hashed_password FROM identity.users "
                    "WHERE email=:email"
                ),
                {"email": email},
            ).one()
            assert row[1] is True and row[2] is False and row[3].startswith("$argon2id$")
            user_id = str(row[0])
    finally:
        engine.dispose()
    with OUTPUT.open("x") as handle:
        json.dump(
            {
                "database": settings.db_name,
                "email": email,
                "password": password,
                "user_id": user_id,
            },
            handle,
        )
    print(
        "PASS: real interactive CLI created a non-admin in the recorded test database; "
        "private browser fixture ready"
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("FAIL: private browser identity preparation; type=" + type(error).__name__)
        raise SystemExit(1) from None
