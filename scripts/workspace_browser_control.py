"""Guarded fixture-only workspace lifecycle changes; never a production API."""

import argparse
import json
from pathlib import Path
from uuid import UUID

from evidoc.core.config import Settings
from sqlalchemy import URL, create_engine, text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=["reset", "grant-secondary", "revoke-secondary", "archive"]
    )
    parser.add_argument("--workspace", type=UUID)
    args = parser.parse_args()
    state = json.loads(Path(".cache/p1.2a/test-database.json").read_text())
    fixture = json.loads(Path(".cache/p1.2b/browser-identity.json").read_text())
    settings = Settings(environment="test", db_name=state["database"])
    if not settings.db_name.startswith("evidoc_test_") or fixture["database"] != settings.db_name:
        raise ValueError("Refusing non-fixture database")
    primary, secondary = UUID(fixture["user_id"]), UUID(fixture["secondary"]["user_id"])
    engine = create_engine(
        URL.create(
            "postgresql+psycopg",
            username="postgres",
            password=Path(".secrets/postgres_password").read_text().strip(),
            host=settings.db_host,
            port=settings.db_port,
            database=settings.db_name,
        ),
        hide_parameters=True,
    )
    try:
        with engine.begin() as c:
            if args.action == "reset":
                for table in ("document_operations", "document_versions", "documents"):
                    c.execute(
                        text(
                            "DELETE FROM evidoc." + table + " WHERE workspace_id IN "
                            "(SELECT id FROM evidoc.workspaces WHERE created_by IN (:a,:b))"
                        ),
                        {"a": primary, "b": secondary},
                    )
                c.execute(
                    text("DELETE FROM evidoc.workspaces WHERE created_by IN (:a,:b)"),
                    {"a": primary, "b": secondary},
                )
            else:
                if args.workspace is None:
                    raise ValueError("Workspace selector required")
                owner = c.execute(
                    text("SELECT created_by FROM evidoc.workspaces WHERE id=:w"),
                    {"w": args.workspace},
                ).scalar_one()
                if owner != primary:
                    raise ValueError("Refusing workspace outside primary browser fixture")
                if args.action == "grant-secondary":
                    c.execute(
                        text(
                            "INSERT INTO evidoc.memberships(workspace_id,user_id,role,"
                            "is_active) VALUES (:w,:u,'member',true)"
                        ),
                        {"w": args.workspace, "u": secondary},
                    )
                elif args.action == "revoke-secondary":
                    c.execute(
                        text(
                            "UPDATE evidoc.memberships SET is_active=false,"
                            "revoked_at=statement_timestamp() WHERE workspace_id=:w AND "
                            "user_id=:u"
                        ),
                        {"w": args.workspace, "u": secondary},
                    )
                else:
                    c.execute(
                        text(
                            "UPDATE evidoc.workspaces SET status='archived',"
                            "archived_at=statement_timestamp() WHERE id=:w"
                        ),
                        {"w": args.workspace},
                    )
    finally:
        engine.dispose()
    print("PASS: only recorded isolated browser workspace fixture changed")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("FAIL: guarded browser workspace control; type=" + type(error).__name__)
        raise SystemExit(1) from None
