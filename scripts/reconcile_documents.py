"""Local offline document maintenance using the existing migrator, never API credentials."""

import argparse
from dataclasses import asdict
from pathlib import Path
from uuid import UUID

from evidoc.core.config import get_settings
from evidoc.documents.recovery import reconcile
from evidoc.storage.local import PrivateStorage
from sqlalchemy import URL, create_engine


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--after", type=UUID)
    args = parser.parse_args()
    settings = get_settings()
    url = URL.create(
        "postgresql+psycopg",
        username="evidoc_migrator",
        password=Path(".secrets/migrator_password").read_text().strip(),
        host=settings.db_host,
        port=settings.db_port,
        database=settings.db_name,
    )
    engine = create_engine(url, hide_parameters=True)
    storage = PrivateStorage(
        settings.document_storage_root,
        settings.document_max_bytes,
        settings.document_storage_budget,
        settings.db_name,
    )
    try:
        result = reconcile(engine, storage, limit=args.limit, after=args.after)
        # Only counts and an opaque pagination UUID; never keys/names/content/credentials.
        print(asdict(result))
        return 1 if result.missing or result.overdue else 0
    finally:
        storage.close()
        engine.dispose()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print("FAIL: document recovery; type=" + type(error).__name__)
        raise SystemExit(1) from None
