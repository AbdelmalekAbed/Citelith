"""Explicit local-only development identity and bounded expired-state maintenance."""

import argparse
import getpass
import json
import sys
from pathlib import Path
from uuid import UUID, uuid4

import anyio
from fastapi_users_db_sqlalchemy import SQLAlchemyUserDatabase
from sqlalchemy import select

from evidoc.auth.config import AuthPolicy
from evidoc.auth.credentials import PASSWORD_HELPER
from evidoc.auth.models import User
from evidoc.auth.service import AuthResources
from evidoc.core.config import Settings, get_settings
from evidoc.persistence.database import create_database_engine

AUTH_TEST_STATE = Path(".cache/p1.2a/test-database.json")


def recorded_test_database(settings: Settings) -> bool:
    if settings.environment != "test" or not settings.db_name.startswith("evidoc_test_"):
        return False
    try:
        state: object = json.loads(AUTH_TEST_STATE.read_text())
        return isinstance(state, dict) and state.get("database") == settings.db_name
    except (OSError, ValueError):
        return False


def require_local_identity_creation(settings: Settings, confirmed: bool) -> None:
    policy = AuthPolicy.from_settings(settings)
    if (
        not confirmed
        or not (
            (settings.environment == "local" and settings.db_name == "evidoc")
            or recorded_test_database(settings)
        )
        or (
            settings.db_host not in {"127.0.0.1", "localhost"}
            or policy.secure
            or not settings.auth_allow_http_loopback
        )
    ):
        raise ValueError(
            "Development identity creation requires explicit local-loopback confirmation"
        )


async def create_identity(
    settings: Settings, email: str, password: str, confirmed: bool = False
) -> None:
    require_local_identity_creation(settings, confirmed)
    business = create_database_engine(settings)
    auth = await AuthResources.create(settings, business)
    try:
        hashed = await anyio.to_thread.run_sync(
            PASSWORD_HELPER.hash, password, limiter=auth.limiter
        )
        async with auth.sessions() as db:
            existing = await db.scalar(select(User).where(User.__table__.c.email == email.lower()))
            if existing is not None:
                raise ValueError("Existing identity was not modified")
            adapter = SQLAlchemyUserDatabase[User, UUID](db, User)
            user = await adapter.create(
                {
                    "id": uuid4(),
                    "email": email.lower(),
                    "hashed_password": hashed,
                    "is_active": True,
                    "is_superuser": False,
                    "is_verified": True,
                }
            )
            print("PASS: development identity created; id=" + str(user.id))
    finally:
        await auth.close()
        business.dispose()


async def cleanup(settings: Settings) -> None:
    business = create_database_engine(settings)
    auth = await AuthResources.create(settings, business)
    try:
        await auth.cleanup_expired()
        print("PASS: bounded expired-state cleanup complete; active sessions preserved")
    finally:
        await auth.close()
        business.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["create-development-user", "cleanup-expired"])
    parser.add_argument("--email")
    parser.add_argument("--confirm-local", action="store_true")
    args = parser.parse_args()
    settings = get_settings()
    try:
        if args.action == "create-development-user":
            require_local_identity_creation(settings, args.confirm_local)
            if not args.email:
                raise ValueError("An email is required")
            from pydantic import EmailStr, TypeAdapter

            email = str(TypeAdapter(EmailStr).validate_python(args.email))
            if not sys.stdin.isatty():
                raise ValueError("Development identity creation requires an interactive terminal")
            password = getpass.getpass("Development password (not displayed): ")
            if not 12 <= len(password) <= 1024 or password != getpass.getpass("Confirm password: "):
                raise ValueError("Password confirmation/length invalid")
            anyio.run(create_identity, settings, email, password, args.confirm_local)
        else:
            anyio.run(cleanup, settings)
    except Exception as error:
        print("FAIL: local auth operation; type=" + type(error).__name__ + "; details withheld")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
