"""Real disposable worker connections and document requests."""

import os
import sys
from pathlib import Path

from documents.support import headers
from evidoc.embeddings.worker import WorkerConnection, WorkerSettings
from httpx2 import AsyncClient
from indexing.support import extracted, path
from tenant.conftest import TenantFixture


async def indexed(
    api: AsyncClient,
    fixture: TenantFixture,
    raw: bytes = b"Harbor pump inspection policy.\n",
    *,
    space: int = 0,
) -> tuple[dict[str, object], str]:
    doc = await extracted(api, fixture, raw, space=space)
    url = path(fixture, doc, space)
    response = await api.post(url, headers=await headers(api))
    assert response.status_code == 201, response.status_code
    return doc, url.removesuffix("index") + "embeddings"


def connect(fixture: TenantFixture) -> WorkerConnection:
    assert fixture.settings.db_name.startswith("evidoc_test_")
    return WorkerSettings(
        db_name=fixture.settings.db_name,
        db_host=fixture.settings.db_host,
        db_port=fixture.settings.db_port,
        environment="test",
    ).connect()


def worker_command(*, threads: int = 8) -> list[str]:
    base = Path(".cache/p2.3b")
    return [
        sys.executable,
        "-m",
        "evidoc.embeddings.worker",
        "--python",
        os.getenv("EVIDOC_MODEL_PYTHON", str(base / "runtime/bin/python")),
        "--model-dir",
        os.getenv("EVIDOC_MODEL_DIR", str(base / "models/e5-small")),
        "--threads",
        str(threads),
    ]


def worker_env(fixture: TenantFixture) -> dict[str, str]:
    assert fixture.settings.db_name.startswith("evidoc_test_")
    return {
        **os.environ,
        "EVIDOC_ENVIRONMENT": "test",
        "EVIDOC_DB_NAME": fixture.settings.db_name,
        "EVIDOC_DB_HOST": fixture.settings.db_host,
        "EVIDOC_DB_PORT": str(fixture.settings.db_port),
    }
