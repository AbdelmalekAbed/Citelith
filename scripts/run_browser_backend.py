"""Loopback browser-test backend; refuses a database outside the recorded fixture."""

import json
from pathlib import Path

import uvicorn
from evidoc.core.config import Settings
from evidoc.main import create_app

if __name__ == "__main__":
    state = json.loads(Path(".cache/p1.2a/test-database.json").read_text())
    identity = json.loads(Path(".cache/p1.2b/browser-identity.json").read_text())
    settings = Settings(
        document_storage_root=Path(".cache/p2.1/browser-storage"),
        environment="test",
        db_name=state["database"],
        auth_origin="http://127.0.0.1:15173",
        auth_allow_http_loopback=True,
    )
    if not settings.db_name.startswith("evidoc_test_") or identity["database"] != settings.db_name:
        raise SystemExit("Refusing non-fixture browser backend")
    uvicorn.run(
        create_app(settings), host="127.0.0.1", port=18000, access_log=False, log_level="error"
    )
